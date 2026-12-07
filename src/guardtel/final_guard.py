"""The only code path that may load the final suite (contract §13).

It refuses unless a release manifest exists and every hash it lists matches the
current files, including the final suite itself and the frozen contract.
"""
import json
from pathlib import Path

from .contract import ROOT, load_contract, sha256_file


class ReleaseError(ValueError):
    pass


def verify_release(manifest_path, root=ROOT):
    manifest_path = Path(manifest_path)
    if not manifest_path.is_file():
        raise ReleaseError('Release manifest not found: ' + str(manifest_path))
    manifest = json.loads(manifest_path.read_text())
    if manifest.get('frozen') is not True:
        raise ReleaseError('Release manifest is not frozen.')
    files = manifest.get('files') or {}
    mismatched = [p for p, digest in files.items()
                  if not (Path(root) / p).is_file() or sha256_file(Path(root) / p) != digest]
    if mismatched:
        raise ReleaseError('Files changed since the release freeze: ' + ', '.join(sorted(mismatched)))
    return manifest


def load_final_suite(manifest_path, root=ROOT, contract=None):
    manifest = verify_release(manifest_path, root)
    contract = contract or load_contract(require_frozen=True)
    final = contract['suites']['final']
    if manifest['files'].get(final['path']) != final['sha256']:
        raise ReleaseError('The release manifest does not pin the contract final suite.')
    for required in ('configs/evaluation/contract_v1.json', 'configs/release/gate_v1.json'):
        if required not in manifest['files']:
            raise ReleaseError('The release manifest does not pin ' + required)
    return manifest, json.loads((Path(root) / final['path']).read_text())['queries']
