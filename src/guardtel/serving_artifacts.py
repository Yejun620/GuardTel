"""Explicit serving file inventory and integrity checks. No oracle dependency."""
import hashlib
import json
from pathlib import Path

from .gate_features import SAMPLE_ROWS, SEEDS
from .saved_zero_consensus import RULE
from .zero_support_gate import BASE_POLICY

UPSTREAM_COMMIT = '87750339670b63a9568036fdc607df623b47bf71'
MODEL_MANIFEST_SHA = 'ce2e80e573b2a82a26a0bdb5e404fd31e560db9fe5ba843ec46356b827fb76ef'
WORKLOAD_MANIFEST_SHA = '91354255e814c8fb389b30b727a9d027ac9d23e6b988af92329f10d2cf856377'
RUNTIME_MODULES = ('__init__.py', 'generator.py', 'query_spec.py', 'gate_features.py',
                   'gating.py', 'saved_zero_consensus.py', 'zero_support_gate.py',
                   'gate_policy.py', 'calibration_workload.py', 'serving_artifacts.py', 'query_api.py')
UPSTREAM_FILES = ('prvtel/__init__.py', 'prvtel/config.py', 'prvtel/data/big_data_transforms.py',
                  'prvtel/data/dataloaders.py', 'prvtel/data/preprocessing.py', 'prvtel/ml/__init__.py',
                  'prvtel/ml/adjacency_matrix.py', 'prvtel/ml/bayesian_network.py',
                  'prvtel/ml/distributed.py', 'prvtel/ml/inference.py', 'prvtel/ml/training.py',
                  'prvtel/ml/visualization.py', 'prvtel/models/VAE.py', 'prvtel/models/VAE_corr.py',
                  'prvtel/models/graph_VAE.py', 'prvtel/models/regularizers.py', 'prvtel/utils.py')
MODEL_FILES = ('manifest.json', 'model.pth', 'model_init_params.pkl', 'preprocessors.pkl',
               'resolved_config.json', 'PORT_dim10_trees100_ann.ann', 'PORT_dim10_trees100_idx_map.json',
               'PROTOCOL_dim10_trees100_ann.ann', 'PROTOCOL_dim10_trees100_idx_map.json')
AUXILIARY = (
    ('native_nonprivate_seed43.csv', 'f6fa3813673a6d0c6e10bf54c1f0a699368a8493542221715f63fab5048a7529'),
    ('native_nonprivate_seed44.csv', 'e87e71dde695f1a2ff7784ad19b28b70d19331ddf77c4d6b2fff262cc6721d06'),
)
CONFIG_FILES = ('configs/inference/team_model.json', 'configs/serving/consensus_development_v1.json',
                'configs/evaluation/saved_zero_consensus_v1.json',
                'configs/evaluation/calibration_v1/manifest.json',
                'configs/evaluation/calibration_v1/calibration.json',
                'configs/evaluation/calibration_v1/validation.json')
FIXED_FILES = ('README.md', 'requirements.txt', 'scripts/serve_guardtel.py')


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def expected_files():
    return (set(FIXED_FILES) | set(CONFIG_FILES)
            | {'src/guardtel/' + name for name in RUNTIME_MODULES}
            | {'external/PrvTel/' + name for name in UPSTREAM_FILES}
            | {'artifacts/model/' + name for name in MODEL_FILES}
            | {'artifacts/auxiliary/' + name for name, _ in AUXILIARY})


def inventory(root):
    root = Path(root)
    files = {}
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise ValueError('Symlinks are not admitted in serving bundles')
        if path.is_file() and path != root / 'manifest.json':
            files[str(path.relative_to(root))] = dict(sha256=sha256(path), bytes=path.stat().st_size)
    return files


def artifact_version(files):
    payload = json.dumps(files, sort_keys=True, separators=(',', ':')).encode()
    return 'guardtel-dev-consensus-' + hashlib.sha256(payload).hexdigest()[:20]


def validate_policy(policy):
    expected = {'version', 'scope', 'rule', 'base_policy', 'reference_rows', 'rows_per_seed',
                'seeds_by_role', 'model_artifact_version', 'model_manifest_sha256', 'upstream_commit',
                'auxiliary_outputs', 'workload_manifest_sha256', 'source_parameters_sha256',
                'source_validation_seal_sha256'}
    if (set(policy) != expected or type(policy['version']) is not int or policy['version'] != 1
            or policy['scope'] != 'development_only' or policy['rule'] != RULE
            or policy['base_policy'] != BASE_POLICY or policy['reference_rows'] != 20000
            or policy['rows_per_seed'] != SAMPLE_ROWS
            or policy['model_artifact_version'] != 'native_nonprivate_seed42_v1'
            or policy['model_manifest_sha256'] != MODEL_MANIFEST_SHA
            or policy['workload_manifest_sha256'] != WORKLOAD_MANIFEST_SHA
            or policy['upstream_commit'] != UPSTREAM_COMMIT):
        raise ValueError('Serving policy differs from the frozen development candidate')
    seeds = {role: [s + (1000000 if role == 'validation' else 0) for s in SEEDS]
             for role in ('calibration', 'validation')}
    outputs = [dict(training_seed=seed, epochs=200, rows=20000, file=name, sha256=sha)
               for seed, (name, sha) in zip((43, 44), AUXILIARY)]
    if policy['seeds_by_role'] != seeds or policy['auxiliary_outputs'] != outputs:
        raise ValueError('Serving feature/auxiliary source budget changed')
    for key in ('workload_manifest_sha256', 'source_parameters_sha256', 'source_validation_seal_sha256'):
        value = policy[key]
        if not isinstance(value, str) or len(value) != 64 or any(c not in '0123456789abcdef' for c in value):
            raise ValueError('Invalid serving provenance digest')
    return policy


def verify_bundle(root):
    root = Path(root)
    if root.is_symlink() or (root / 'manifest.json').is_symlink():
        raise ValueError('Unsafe serving manifest')
    root = root.resolve()
    manifest = json.loads((root / 'manifest.json').read_text())
    if (set(manifest) != {'format_version', 'artifact_version', 'scope', 'files'}
            or manifest['format_version'] != 1 or manifest['scope'] != 'development_only'
            or set(manifest['files']) != expected_files()):
        raise ValueError('Unexpected serving inventory; offline/raw artifacts are forbidden')
    actual = inventory(root)
    if actual != manifest['files'] or manifest['artifact_version'] != artifact_version(actual):
        raise ValueError('Serving files changed or extra files are present')
    policy = validate_policy(json.loads((root / 'configs/serving/consensus_development_v1.json').read_text()))
    if sha256(root / 'artifacts/model/manifest.json') != MODEL_MANIFEST_SHA:
        raise ValueError('Unrecognized retained model; do not deserialize it')
    model = json.loads((root / 'artifacts/model/manifest.json').read_text())
    if set(model['files']) != set(MODEL_FILES) - {'manifest.json'}:
        raise ValueError('Unexpected retained model files')
    for name, info in model['files'].items():
        if actual['artifacts/model/' + name] != info:
            raise ValueError('Retained model integrity mismatch')
    release = json.loads((root / 'configs/inference/team_model.json').read_text())
    if release['manifest_sha256'] != MODEL_MANIFEST_SHA or release['artifact_version'] != policy['model_artifact_version']:
        raise ValueError('Wrong model release contract')
    for name, sha in AUXILIARY:
        if actual['artifacts/auxiliary/' + name]['sha256'] != sha:
            raise ValueError('Wrong saved auxiliary model output')
    if sha256(root / 'configs/evaluation/calibration_v1/manifest.json') != policy['workload_manifest_sha256']:
        raise ValueError('Wrong public development catalogue')
    source = json.loads((root / 'configs/evaluation/saved_zero_consensus_v1.json').read_text())
    if source['outputs'] != policy['auxiliary_outputs']:
        raise ValueError('Wrong auxiliary allowlist')
    return dict(root=root, manifest=manifest, policy=policy)
