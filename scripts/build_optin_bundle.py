"""Build an explicit overlay while preserving the original base bundle bytes."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from guardtel.optin_artifacts import (BASE_VERSION,CONFIG_PREFIX,OVERLAY_MODULES,PINNED_CONFIG,
                                    artifact_version,expected_files,verify_optin_bundle)
from guardtel.serving_artifacts import inventory,sha256,verify_bundle


def build(out):
    out=Path(out).resolve()
    if out.exists():raise FileExistsError('Preserve existing opt-in bundles')
    if out.is_relative_to(ROOT) and not out.is_relative_to(ROOT/'runs'):raise ValueError('Keep payloads ignored')
    base=ROOT/'runs/serving/consensus_v1'
    if verify_bundle(base)['manifest']['artifact_version']!=BASE_VERSION:raise ValueError('Wrong original bundle')
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        stage=Path(temp)/'bundle';stage.mkdir();shutil.copytree(base,stage/'base')
        for name in OVERLAY_MODULES:
            target=stage/'src/guardtel'/name;target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/'src/guardtel'/name,target)
        for name,sha in PINNED_CONFIG.items():
            source=ROOT/CONFIG_PREFIX/name
            if sha256(source)!=sha:raise ValueError('Frozen operating rule/catalogue drift')
            target=stage/CONFIG_PREFIX/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
        (stage/'scripts').mkdir();shutil.copyfile(ROOT/'scripts/serve_guardtel_optin.py',stage/'scripts/serve_guardtel_optin.py')
        shutil.copyfile(ROOT/'docs/OPTIN_API.md',stage/'README.md')
        files=inventory(stage)
        if set(files)!=expected_files():raise ValueError('Unexpected opt-in files')
        (stage/'manifest.json').write_text(json.dumps(dict(format_version=1,
              artifact_version=artifact_version(files),scope='development_optin_reliability_v1',files=files),indent=2)+'\n')
        verified=verify_optin_bundle(stage);stage.rename(out)
    result=dict(bundle=str(out),artifact_version=verified['manifest']['artifact_version'],
                files=len(files)+1,total_bytes=sum(p.stat().st_size for p in out.rglob('*') if p.is_file()),
                base_manifest_sha256=sha256(out/'base/manifest.json'),final_queries_evaluated=False)
    print(json.dumps(result,indent=2));return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True)
    build(parser.parse_args().out)
