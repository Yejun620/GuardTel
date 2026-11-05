"""Read-only Git candidate audit; export only an explicit research allowlist.

This is a local review package, not a privacy certification or a Git commit.
The index, checkout, submodule and ignored runs are never changed.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[2]
TESTS = {
    'test_bn_expectation.py', 'test_four_field.py', 'test_representations.py',
    'test_workload.py',
}
SECRET = re.compile(
    rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|'
    rb'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|'
    rb'\bgh[pousr]_[A-Za-z0-9]{30,}\b'
)


def git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args])


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def candidate_paths():
    changed = git('diff', 'HEAD', '--name-only', '-z')
    untracked = git('ls-files', '--others', '--exclude-standard', '-z')
    return sorted(set(p.decode() for p in (changed + untracked).split(b'\0') if p))


def inspect_candidate(name):
    """Fail closed on unexpected paths, payload types, links and large files."""
    p = PurePosixPath(name)
    if not p.parts or p.is_absolute() or '..' in p.parts:
        raise ValueError(f'Unsafe path: {name}')
    allowed = name == '.gitignore'
    if p.parts[0] == 'tests' and len(p.parts) == 2:
        allowed = p.name in TESTS or (p.name.startswith('test_retention') and p.suffix == '.py')
    if p.parts[0] == 'research':
        public_json = (
            (len(p.parts) == 2 and p.name.endswith('_config.json'))
            or name == 'research/tools/pgm_feasibility_config.json'
            or (p.parent.as_posix() == 'research/workloads/v1'
                and p.name in {'queries.json', 'manifest.json', 'coverage.json'})
            or (p.parent.as_posix() == 'research/workloads/ton-count-v1'
                and p.name in {'queries.json', 'compiled.json', 'manifest.json'})
            or (p.parent.as_posix() == 'research/frozen/ton-count-real-v1'
                and p.name in {'plan.json', 'freeze.json', 'bundle.json'})
            or (p.parent.as_posix() == 'research/frozen/ton-count-final-recovery-v1'
                and p.name in {'amendment.json', 'amendment_seal.json', 'recovered_final_seal.json'})
            or (len(p.parts) == 4 and p.parts[1] == 'protocols'
                and p.name == 'plan.json')
            or name in {'research/report/figure_manifest.json',
                        'research/report/ton_count_figures/source_manifest.json',
                        'research/report/ton_count_figures/closeout_manifest.json',
                        'research/report/ton_count_recovery_figures/source_manifest.json',
                        'research/report/consistency_figures/source_manifest.json'}
        )
        allowed = (p.suffix in {'.py', '.md'}
                   or (p.suffix == '.json' and public_json)
                   or (len(p.parts) == 4 and p.parts[1] == 'protocols'
                       and p.name == 'plan.sha256')
                   or (p.parent.as_posix() == 'research/frozen/ton-count-real-v1'
                       and p.name in {'plan.sha256', 'freeze.sha256'})
                   or name in {'research/requirements-lock.txt', 'research/requirements-pgm-lock.txt',
                               'research/requirements-count-comparison-lock.txt'}
                   or (p.suffix in {'.png', '.svg'} and p.parent.as_posix() in {
                       'research/report/figures', 'research/report/consistency_figures',
                       'research/report/ton_count_figures', 'research/report/ton_count_recovery_figures'}))
        if any(part.startswith('.') or part in {'runs', '__pycache__', 'offline', 'retained'}
               for part in p.parts[1:]):
            allowed = False
    if not allowed:
        raise ValueError(f'Outside candidate allowlist: {name}')
    path = ROOT / name
    if any(parent.is_symlink() for parent in [path, *path.parents] if parent != ROOT.parent):
        raise ValueError(f'Link is not a package candidate: {name}')
    if not path.is_file() or path.stat().st_size > 2_000_000:
        raise ValueError(f'Missing, non-file or oversized candidate: {name}')
    blob = path.read_bytes()
    if SECRET.search(blob):
        raise ValueError(f'Possible credential in candidate: {name}')
    if p.suffix == '.png':
        if not blob.startswith(b'\x89PNG\r\n\x1a\n'):
            raise ValueError(f'Invalid PNG signature: {name}')
    else:
        value = blob.decode('utf-8')
        if '\0' in value:
            raise ValueError(f'Binary payload in text candidate: {name}')
        if p.suffix == '.json':
            json.loads(value)
    return blob


def verify(manifest_path):
    manifest = json.loads(manifest_path.read_text())
    archive_path = manifest_path.parent / 'candidates.tar'
    if digest(archive_path.read_bytes()) != manifest['archive_sha256']:
        raise ValueError('Review archive changed')
    if git('rev-parse', 'HEAD').decode().strip() != manifest['base_head']:
        raise ValueError('Base HEAD changed')
    if git('branch', '--show-current').decode().strip() != manifest['branch']:
        raise ValueError('Branch changed')
    if candidate_paths() != sorted(manifest['files']):
        raise ValueError('Candidate path set changed; export a new review package')
    expected_paths = b''.join(p.encode() + b'\0' for p in sorted(manifest['files']))
    if (manifest_path.parent / 'paths.nul').read_bytes() != expected_paths:
        raise ValueError('Staging path list changed')
    for name, info in manifest['files'].items():
        if digest(inspect_candidate(name)) != info['sha256']:
            raise ValueError(f'Candidate changed: {name}')
    print(f"Verified {len(manifest['files'])} candidate hashes; Git index untouched")


def export(out):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError('Place review output outside the checkout')
    # Inspect everything before creating output. No broad git add is performed.
    blobs = {p: inspect_candidate(p) for p in candidate_paths()}
    if not blobs:
        raise ValueError('No candidates')
    out.mkdir(parents=True, exist_ok=False)
    manifest = {
        'scope': 'Uncommitted research delta only; excludes tracked team base and ignored runs',
        'base_head': git('rev-parse', 'HEAD').decode().strip(),
        'branch': git('branch', '--show-current').decode().strip(),
        'upstream_commit': git('rev-parse', 'HEAD:external/PrvTel').decode().strip(),
        'limitations': 'Allowlist/signature scan is not an exhaustive secret or privacy review',
        'files': {p: {'bytes': len(b), 'sha256': digest(b)} for p, b in blobs.items()},
    }
    with tarfile.open(out / 'candidates.tar', 'w') as archive:
        for name, blob in blobs.items():
            info = tarfile.TarInfo(name)
            info.size = len(blob)
            info.mode = 0o644
            archive.addfile(info, io.BytesIO(blob))
    manifest['archive_sha256'] = digest((out / 'candidates.tar').read_bytes())
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (out / 'paths.nul').write_bytes(b''.join(p.encode() + b'\0' for p in blobs))
    print(f'Exported {len(blobs)} files / {sum(map(len, blobs.values()))} bytes to {out}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--out', type=Path, help='New directory outside the checkout')
    mode.add_argument('--verify', type=Path, help='Previously exported manifest.json')
    args = parser.parse_args()
    if args.verify:
        verify(args.verify)
    else:
        export(args.out)
