"""Build a reviewed development serving directory from explicit tracked inputs only."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'scripts'))
from download_team_model import install
from guardtel import calibration_workload as workload
from guardtel.serving_artifacts import (
    AUXILIARY, CONFIG_FILES, RUNTIME_MODULES, UPSTREAM_COMMIT, UPSTREAM_FILES,
    artifact_version, expected_files, inventory, sha256, validate_policy, verify_bundle,
)


def build(out):
    out = Path(out).resolve()
    if out.exists(): raise FileExistsError('Preserve existing serving bundles')
    if out.is_relative_to(ROOT) and not out.is_relative_to(ROOT / 'runs'):
        raise ValueError('Local bundle payloads must remain under ignored runs/')
    policy = validate_policy(json.loads((ROOT / 'configs/serving/consensus_development_v1.json').read_text()))
    workload.load(enforce_reserved=True)  # Public definitions only, no labels or scoring.
    upstream = ROOT / 'external/PrvTel'
    head = subprocess.check_output(['git', '-C', str(upstream), 'rev-parse', 'HEAD'], text=True).strip()
    if head != UPSTREAM_COMMIT: raise ValueError('Wrong pinned PrvTel checkout')
    subprocess.run(['git', '-C', str(upstream), 'diff', '--quiet', 'HEAD', '--', *UPSTREAM_FILES], check=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        stage = Path(temp) / 'bundle'; stage.mkdir()
        def copy(source, target):
            source = Path(source)
            if source.is_symlink() or not source.is_file(): raise ValueError('Only regular approved files may be copied')
            target = stage / target; target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(source, target)
        for name in RUNTIME_MODULES: copy(ROOT / 'src/guardtel' / name, 'src/guardtel/' + name)
        for name in CONFIG_FILES: copy(ROOT / name, name)
        copy(ROOT / 'scripts/serve_guardtel.py', 'scripts/serve_guardtel.py')
        copy(ROOT / 'requirements.txt', 'requirements.txt')
        copy(ROOT / 'docs/SERVING_API.md', 'README.md')
        for name in UPSTREAM_FILES:
            target = stage / 'external/PrvTel' / name; target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(subprocess.check_output(['git', '-C', str(upstream), 'show', 'HEAD:' + name]))
        for name, sha in AUXILIARY:
            source = ROOT / 'examples/development_evaluation' / name
            if sha256(source) != sha: raise ValueError('Auxiliary source changed')
            copy(source, 'artifacts/auxiliary/' + name)
        release = json.loads((ROOT / 'configs/inference/team_model.json').read_text())
        install(ROOT / release['archive_relative_path'], stage / 'artifacts/model', release)
        files = inventory(stage)
        if set(files) != expected_files(): raise ValueError('Unexpected package files')
        manifest = dict(format_version=1, artifact_version=artifact_version(files), scope='development_only', files=files)
        with (stage / 'manifest.json').open('x') as stream: json.dump(manifest, stream, indent=2); stream.write('\n')
        verify_bundle(stage)
        stage.rename(out)
    result = dict(bundle=str(out), artifact_version=manifest['artifact_version'], files=len(files)+1,
                  total_bytes=sum(p.stat().st_size for p in out.rglob('*') if p.is_file()),
                  scope=policy['scope'], final_queries_evaluated=False)
    print(json.dumps(result, indent=2))
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--out', type=Path, required=True)
    build(p.parse_args().out)
