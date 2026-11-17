"""Read-only macOS runtime/file accounting; never imports OpenDP or project code.

Use the existing review interpreter with -B -S and --review-venv. This reads
installed metadata, file sizes and Mach-O load commands, not records, draws,
predictions or query labels. No sampler/backend/worker is constructed or run.
"""

import argparse
import hashlib
import importlib.metadata as metadata
import json
from pathlib import Path
import re
import subprocess
import sys
import sysconfig


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def inventory(review_venv):
    if not sys.flags.no_site:
        raise ValueError("Use -S: metadata review must not load site packages")
    if any(name == "opendp" or name.startswith("opendp.") for name in sys.modules):
        raise ValueError("OpenDP must not be imported")
    if sys.platform != "darwin":
        raise ValueError("This is the pinned macOS accounting tool, not a portable image builder")
    site = review_venv / "lib/python3.12/site-packages"
    executable = Path(sys.executable).resolve()
    stdlib = Path(sysconfig.get_path("stdlib")).resolve()
    base = Path(sys.base_prefix).resolve()
    distributions = {d.metadata["Name"].lower(): d for d in metadata.distributions(path=[str(site)])}
    expected = {"opendp": "0.16.0", "deprecated": "3.0.1", "wrapt": "2.5.2"}
    packages = {}
    payload = set()
    for name, version in expected.items():
        dist = distributions[name]
        if dist.version != version:
            raise ValueError("Pinned review package differs: " + name)
        paths = [Path(dist.locate_file(f)) for f in dist.files if Path(dist.locate_file(f)).is_file()]
        packages[name] = {"version": version, "record_files": len(paths), "record_file_bytes": sum(p.stat().st_size for p in paths)}
        payload.update(p.resolve() for p in paths)
    stdlib_paths = {p.resolve() for p in stdlib.rglob("*") if p.is_file()
                    and not {"site-packages", "__pycache__"}.intersection(p.relative_to(stdlib).parts)}
    staged = {executable, *stdlib_paths, *payload}
    roots = {executable, *(p for p in staged if p.suffix in {".so", ".dylib"})}

    def label(path):
        path = path.resolve()
        for prefix, name in [(review_venv.resolve(), "review_venv"), (base, "python_base")]:
            if path.is_relative_to(prefix):
                return name + "/" + str(path.relative_to(prefix))
        return str(path)

    def rpaths(path):
        text = subprocess.check_output(["/usr/bin/otool", "-l", str(path)], text=True)
        return [m.group(1) for m in re.finditer(r"cmd LC_RPATH\n\s+cmdsize \d+\n\s+path (.*?) \(offset", text)]

    def expand(value, origin):
        return Path(value.replace("@loader_path", str(origin.parent)).replace("@executable_path", str(executable.parent)))

    queue = list(roots)
    visited = set()
    edges = []
    systems = set()
    unresolved = []
    extra = set()
    while queue:
        origin = queue.pop()
        if origin in visited:
            continue
        visited.add(origin)
        lines = subprocess.check_output(["/usr/bin/otool", "-L", str(origin)], text=True).splitlines()[1:]
        search = [expand(x, origin) for x in rpaths(origin)]
        search += [origin.parent, base / "lib", executable.parent / "../lib"]
        for line in lines:
            dep = line.strip().split(" (compatibility version", 1)[0]
            if dep.startswith(("/usr/lib/", "/System/Library/")):
                systems.add(dep)
                edges.append({"from": label(origin), "to": dep, "kind": "OS_shared_library_not_sized"})
                continue
            candidates = ([p / dep[len("@rpath/"):] for p in search] if dep.startswith("@rpath/") else [expand(dep, origin)])
            destination = next((p.resolve() for p in candidates if p.is_file()), None)
            if destination is None:
                unresolved.append({"from": label(origin), "load_name": dep})
                continue
            if destination == origin:
                continue  # LC_ID_DYLIB is not another dependency copy.
            edges.append({"from": label(origin), "to": label(destination), "kind": "resolved_file"})
            if destination not in staged:
                extra.add(destination)
            queue.append(destination)

    native = [{"path": label(p), "bytes": p.stat().st_size, "sha256": sha(p), "additional_to_old_file_scope": p in extra} for p in sorted(visited)]
    binary = site / "opendp/lib/opendp.abi3.so"
    all_venv = [p for p in review_venv.rglob("*") if p.is_file() and not p.is_symlink()]
    return {
        "scope": "Read-only installed file inventory and declared Mach-O load-command closure, not a deployable image or reproducible-build attestation",
        "python": sys.version, "platform": sys.platform, "no_site": bool(sys.flags.no_site),
        "python_executable_bytes": executable.stat().st_size,
        "python_executable_sha256": sha(executable),
        "stdlib_no_site_no_bytecode_files": len(stdlib_paths),
        "stdlib_no_site_no_bytecode_bytes": sum(p.stat().st_size for p in stdlib_paths),
        "constructor_packages": packages,
        "opendp_binary_sha256": sha(binary),
        "old_scope_unique_resolved_files": len(staged),
        "old_scope_unique_resolved_file_bytes": sum(p.stat().st_size for p in staged),
        "additional_non_OS_native_files": len(extra),
        "additional_non_OS_native_bytes": sum(p.stat().st_size for p in extra),
        "expanded_known_runtime_file_bytes": sum(p.stat().st_size for p in staged | extra),
        "native_load_command_roots": len(roots), "native_files_inspected": native,
        "native_dependency_edges": sorted(edges, key=lambda e: (e["from"], e["to"])),
        "OS_shared_load_names_not_sized": sorted(systems),
        "unresolved_non_OS_load_names": unresolved,
        "complete_OS_image_closure": False,
        "whole_review_venv_regular_files": len(all_venv),
        "whole_review_venv_symlink_files": sum(p.is_symlink() for p in review_venv.rglob("*")),
        "whole_review_venv_symlink_bytes": sum(p.lstat().st_size for p in review_venv.rglob("*") if p.is_symlink()),
        "whole_review_venv_regular_file_bytes": sum(p.stat().st_size for p in all_venv),
        "whole_venv_scope": "Includes pip/metadata/bytecode, excludes symlink targets and the separate base interpreter/runtime; do not add to package subtotals",
        "file_bytes_scope": "Logical sizes of unique resolved file paths, not compressed image size, allocated APFS blocks, RAM or unique physical pages",
        "constructor_peak_memory_bytes": None, "controller_peak_memory_bytes": None,
        "actual_mechanism_invocations": 0, "query_scores_computed": 0, "real_records_parsed": 0,
        "private_release_approved": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-venv", type=Path, required=True)
    print(json.dumps(inventory(parser.parse_args().review_venv), indent=2))
