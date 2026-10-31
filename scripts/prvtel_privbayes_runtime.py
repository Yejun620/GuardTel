"""Load PrvTel's bundled DataSynthesizer plus its explicitly audited missing lib.

This adapter changes package resolution and worker count, not privacy algorithms.
Call it before importing any DataSynthesizer module, in a fresh process.
"""
from __future__ import annotations

import difflib
from functools import partial
import hashlib
import importlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'configs/prvtel_privbayes_compat.json'
PACKAGE = 'DataSynthesizer'


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def audit_dependencies(manifest_path=MANIFEST):
    """Fail closed on package version, source drift, or an unexpected fork delta."""
    approved = json.loads(Path(manifest_path).read_text())
    dist = importlib.metadata.distribution(PACKAGE)
    if dist.version != approved['dependency_version']:
        raise RuntimeError(f'DataSynthesizer {dist.version} is not the audited version '
                           f"{approved['dependency_version']}")
    installed = Path(dist.locate_file(PACKAGE)).resolve()
    bundled = ROOT / 'external/PrvTel/scripts/privbayes/DataSynthesizer'
    entry_path = bundled.parent / 'privbayes_noise.py'
    if sha256(entry_path) != approved['entry_point_sha256']:
        raise RuntimeError('PrvTel PrivBayes entry point changed; re-audit before loading.')
    records = []
    for provider, directory, key in [('prvtel', bundled, 'bundled_files'),
                                     ('installed_0_1_13', installed, 'installed_files')]:
        for relative, expected in approved[key].items():
            path = directory / relative
            actual = sha256(path)
            if actual != expected:
                raise RuntimeError(f'Unaudited source change in {path}: expected {expected}, got {actual}')
            records.append(dict(provider=provider, file=relative, path=str(path), sha256=actual))
    actual_bundle = {str(p.relative_to(bundled)) for p in bundled.rglob('*.py')}
    if actual_bundle != set(approved['bundled_files']):
        raise RuntimeError('Bundled DataSynthesizer file inventory changed; re-audit before loading.')
    deltas = {}
    for relative in approved['bundled_files']:
        original = (installed / relative).read_text()
        fork = (bundled / relative).read_text()
        if original != fork:
            if relative != 'DataDescriber.py' or fork.replace(
                    'histogram_bins: Union[int, str] = 100,',
                    'histogram_bins: Union[int, str] = 20,', 1) != original:
                raise RuntimeError(f'Unexpected PrvTel customization in {relative}')
            deltas[relative] = ''.join(difflib.unified_diff(
                original.splitlines(True), fork.splitlines(True),
                fromfile='DataSynthesizer-0.1.13/' + relative, tofile='PrvTel/' + relative))
    return dict(upstream_commit=approved['upstream_commit'], dependency_version=dist.version,
                bundled_root=str(bundled), missing_lib_provider=str(installed / 'lib'),
                source_files=records, intentional_differences=deltas,
                histogram_bins=100, privacy_guarantee_validated=False)


def _load_package(name, initializer, search_path):
    spec = importlib.util.spec_from_file_location(name, initializer,
                                                submodule_search_locations=[str(search_path)])
    if spec is None or spec.loader is None:
        raise RuntimeError(f'Cannot load {name} from {initializer}')
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load_runtime(workers=1):
    """Return the unchanged upstream entry module and an explicit source audit."""
    if not isinstance(workers, int) or not 1 <= workers <= 4:
        raise ValueError('Use between 1 and 4 CPU workers for this compatibility launcher.')
    if any(name == PACKAGE or name.startswith(PACKAGE + '.') for name in sys.modules):
        raise RuntimeError('DataSynthesizer is already imported. Start a fresh Python process '
                           'and load the PrvTel adapter before importing it.')
    provenance = audit_dependencies()
    bundled = Path(provenance['bundled_root'])
    library = Path(provenance['missing_lib_provider'])
    sys.dont_write_bytecode = True
    try:
        package = _load_package(PACKAGE, bundled / '__init__.py', bundled)
        # Only the missing lib subpackage comes from site-packages. Do not put
        # the entire installed package on __path__, which could hide fork files.
        package.lib = _load_package(PACKAGE + '.lib', library / '__init__.py', library)
        describer = importlib.import_module(PACKAGE + '.DataDescriber')
        importlib.import_module(PACKAGE + '.DataGenerator')
        privbayes = importlib.import_module(PACKAGE + '.lib.PrivBayes')
        # Pool.map order and the worker algorithm are unchanged. A bounded pool
        # prevents the default Pool() from spawning a worker for every lab CPU.
        privbayes.Pool = partial(privbayes.Pool, processes=workers)
        if describer.DataDescriber().histogram_bins != 100:
            raise RuntimeError('PrvTel histogram-bin customization was not preserved.')
        entry_path = bundled.parent / 'privbayes_noise.py'
        spec = importlib.util.spec_from_file_location('_guardtel_prvtel_privbayes_noise', entry_path)
        if spec is None or spec.loader is None:
            raise RuntimeError('Cannot load the pinned PrvTel entry point.')
        entry = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(entry)
        loaded = {}
        for name, module in list(sys.modules.items()):
            if name == PACKAGE or name.startswith(PACKAGE + '.'):
                path = Path(module.__file__).resolve()
                expected_root = library if name == PACKAGE + '.lib' or name.startswith(PACKAGE + '.lib.') else bundled
                if not path.is_relative_to(expected_root):
                    raise RuntimeError(f'Mixed DataSynthesizer providers: {name} came from {path}')
                loaded[name] = str(path)
        provenance.update(loaded_modules=loaded, cpu_workers=workers,
                          entry_point=str(entry_path), entry_point_sha256=sha256(entry_path))
        return entry, provenance
    except Exception:
        for name in list(sys.modules):
            if name == PACKAGE or name.startswith(PACKAGE + '.'):
                del sys.modules[name]
        raise
