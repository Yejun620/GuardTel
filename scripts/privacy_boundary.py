"""Training-time file boundary for the internal PrvTel postprocessing variant."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def check_postprocessing_input(config, input_path):
    manifest_path = (ROOT / config['privacy_manifest']).resolve()
    manifest = json.loads(manifest_path.read_text())
    if manifest.get('status') != 'completed' or manifest.get('mechanism') not in {'public_schema_privbayes_replace_one_v1','public_schema_privbayes_replace_one_v2'}:
        raise ValueError('Postprocessing requires the completed, explicit public-schema variant.')
    if manifest.get('privacy_guarantee_claimed') is not False:
        raise ValueError('This internal experiment must not silently assert a certified DP guarantee.')
    input_path = Path(input_path).resolve()
    if input_path != manifest_path.parent / 'synthetic.csv':
        raise ValueError('Trainer input must be exactly the manifest synthetic.csv.')
    if hashlib.sha256(input_path.read_bytes()).hexdigest() != manifest['synthetic_sha256']:
        raise ValueError('Privatized-input hash differs from the reviewed manifest.')
    return manifest_path, manifest


def install_boundary(manifest_path, output_path):
    """Deny raw project data and all unapproved preprocessing siblings.

    This Python audit hook checks file access in this process. It complements
    code review; it is not an OS sandbox for malicious native extensions.
    """
    manifest_path = Path(manifest_path).resolve()
    run = manifest_path.parent.parent
    denied = [(ROOT/'data').resolve(), (run/'private').resolve()]
    allowed_preprocess = {manifest_path, manifest_path.parent/'synthetic.csv'}
    attempts = []
    def audit(event, args):
        if event != 'open' or not isinstance(args[0], (str, bytes, Path)):
            return
        raw = args[0].decode() if isinstance(args[0], bytes) else args[0]
        path = Path(raw).resolve()
        if any(path.is_relative_to(base) for base in denied) or (path.is_relative_to(ROOT/'runs') and 'private' in path.relative_to(ROOT/'runs').parts) or (
                path.is_relative_to(manifest_path.parent) and path not in allowed_preprocess):
            attempts.append(str(path))
            raise PermissionError(f'Raw/preprocessing file access blocked during model postprocessing: {path}')
    sys.addaudithook(audit)
    return attempts
