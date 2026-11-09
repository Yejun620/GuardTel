"""Exact inventory for an opt-in overlay around the unchanged consensus bundle."""
import hashlib
import json
from pathlib import Path

from .serving_artifacts import expected_files as base_files,inventory,sha256,verify_bundle
from .reliability_score import FUNCTIONS,validate_model
from .query_spec import canonical

BASE_VERSION='guardtel-dev-consensus-5c10d3f5a60c77e10111'
CONFIG_PREFIX='configs/evaluation/reliability_unseen_v1/'
PINNED_CONFIG={
    'manifest.json':'e0034629b8d11f7ea1295948397012f35b7eb156d28d1576842703feb0b28830',
    'study.json':'6f7f8b8c77282e1006214bcc9ab6a48479306cfc8e29c2b5208926b795e98325',
    'operating_rule.json':'3e5f262f731dcfad12f1e59c3b812c2a8768279616f1b9aec65a1885bb594d80',
    'queries.json':'56281996357bfba1f7234482ec051c12f8bcfb4641f063f1d52239fb99f2bf9f',
}
OVERLAY_MODULES=('reliability_score.py','optin_artifacts.py','optin_api.py')
FIXED=('README.md','scripts/serve_guardtel_optin.py')


def expected_files():
    return ({'base/'+name for name in (*base_files(),'manifest.json')}
            | {CONFIG_PREFIX+name for name in PINNED_CONFIG}
            | {'src/guardtel/'+name for name in OVERLAY_MODULES} | set(FIXED))


def artifact_version(files):
    value=json.dumps(files,sort_keys=True,separators=(',',':')).encode()
    return 'guardtel-dev-optin-'+hashlib.sha256(value).hexdigest()[:20]


def verify_optin_bundle(root):
    root=Path(root)
    if root.is_symlink() or (root/'manifest.json').is_symlink():raise ValueError('Unsafe opt-in bundle')
    root=root.resolve();manifest=json.loads((root/'manifest.json').read_text())
    if (set(manifest)!={'format_version','artifact_version','scope','files'} or manifest['format_version']!=1
            or manifest['scope']!='development_optin_reliability_v1' or set(manifest['files'])!=expected_files()):
        raise ValueError('Unexpected opt-in payload; offline artifacts are forbidden')
    files=inventory(root)
    if files!=manifest['files'] or manifest['artifact_version']!=artifact_version(files):
        raise ValueError('Opt-in files changed or unlisted files present')
    base=verify_bundle(root/'base')
    if base['manifest']['artifact_version']!=BASE_VERSION:raise ValueError('Wrong original consensus bundle')
    for name,sha in PINNED_CONFIG.items():
        if sha256(root/CONFIG_PREFIX/name)!=sha:raise ValueError('Frozen reliability input changed: '+name)
    config=root/CONFIG_PREFIX
    rule=json.loads((config/'operating_rule.json').read_text());validate_model(rule['model'])
    study=json.loads((config/'study.json').read_text())
    queries=json.loads((config/'queries.json').read_text())
    if (rule['model']['mode']!='per_aggregate' or rule['fitting_performed'] or rule['threshold_refitting']
            or study['role']!='unseen_development' or study['final_queries_evaluated']
            or study['privacy_guarantee_claimed'] or queries['role']!='unseen_development'
            or len(queries['queries'])!=180 or len({canonical(q) for q in queries['queries']})!=180):
        raise ValueError('Wrong frozen reliability scope')
    return dict(root=root,manifest=manifest,base=base,rule=rule,study=study,queries=queries['queries'])
