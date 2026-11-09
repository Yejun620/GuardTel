"""Package committed source, approved serving artifacts and existing public evidence."""
import argparse
import gzip
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from guardtel.serving_artifacts import UPSTREAM_COMMIT,UPSTREAM_FILES,verify_bundle
from verify_submission import digest,inventory,verify


def deterministic_archive(root,destination):
    root=Path(root);destination=Path(destination)
    if destination.resolve().is_relative_to(root.resolve()):raise ValueError('Archive must be outside its payload')
    inventory(root)
    with destination.open('xb') as raw,gzip.GzipFile(filename='',fileobj=raw,mode='wb',mtime=0,compresslevel=6) as gz:
        with tarfile.open(fileobj=gz,mode='w|',format=tarfile.PAX_FORMAT) as archive:
            for p in sorted(root.rglob('*')):
                if not p.is_file():continue
                info=tarfile.TarInfo('GuardTel-submission-v1/'+p.relative_to(root).as_posix())
                info.size=p.stat().st_size;info.mode=0o755 if p.stat().st_mode&0o111 else 0o644
                info.mtime=0;info.uid=info.gid=0;info.uname=info.gname=''
                with p.open('rb') as stream:archive.addfile(info,stream)


def build(out):
    out=Path(out).resolve();archive=Path(str(out)+'.tar.gz')
    if out.exists() or archive.exists():raise FileExistsError('Preserve existing submission artifacts')
    if out.is_relative_to(ROOT) and not out.is_relative_to(ROOT/'runs'):raise ValueError('Submission payloads must stay ignored')
    if subprocess.check_output(['git','status','--porcelain'],cwd=ROOT).strip():raise ValueError('Commit the report/source before packaging')
    revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    serving=ROOT/'runs/serving/consensus_v1';verified=verify_bundle(serving)
    if not (ROOT/'docs/GUARDTEL_RESEARCH_REPORT.md').exists():raise ValueError('Research report missing')
    if not (ROOT/'docs/SUBMISSION_GUIDE.md').exists():raise ValueError('Submission guide missing')
    compatibility=json.loads((ROOT/'configs/prvtel_privbayes_compat.json').read_text())
    vendor=set(UPSTREAM_FILES)|{'README.md','prvtel.yml','scripts/privbayes/privbayes_noise.py'}
    vendor|={'scripts/privbayes/DataSynthesizer/'+name for name in compatibility['bundled_files']}
    upstream=ROOT/'external/PrvTel'
    if subprocess.check_output(['git','-C',str(upstream),'rev-parse','HEAD'],text=True).strip()!=UPSTREAM_COMMIT:
        raise ValueError('Wrong pinned upstream revision')
    available=set(subprocess.check_output(['git','-C',str(upstream),'ls-tree','-r','--name-only',UPSTREAM_COMMIT],text=True).splitlines())
    if not vendor<=available:raise ValueError('Required pinned upstream source is missing')
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        stage=Path(temp)/'submission';stage.mkdir();source=stage/'source';source.mkdir()
        raw=subprocess.check_output(['git','archive',revision],cwd=ROOT)
        with tarfile.open(fileobj=io.BytesIO(raw)) as t:t.extractall(source,filter='data')
        for name in sorted(vendor):
            p=source/'external/PrvTel'/name;p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(subprocess.check_output(['git','-C',str(upstream),'show',UPSTREAM_COMMIT+':'+name]))
        (source/'external/PrvTel/UPSTREAM_REVISION.txt').write_text(UPSTREAM_COMMIT+'\n')
        shutil.copytree(serving,stage/'serving')
        shutil.copyfile(ROOT/'docs/SUBMISSION_GUIDE.md',stage/'README.md')
        shutil.copyfile(ROOT/'scripts/verify_submission.py',stage/'verify_submission.py')
        files=inventory(stage)
        manifest=dict(format_version=1,scope='guardtel_branch_submission_v1',source_revision=revision,
                      upstream_revision=UPSTREAM_COMMIT,serving_artifact_version=verified['manifest']['artifact_version'],
                      new_raw_oracle_run_files_included=False,
                      legacy_public_offline_fixture='source/examples/development_evaluation/development_truth.json',files=files)
        (stage/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
        verify(stage)
        staged_archive=Path(temp)/'submission.tar.gz';deterministic_archive(stage,staged_archive)
        stage.rename(out);staged_archive.rename(archive)
    result=dict(directory=str(out),archive=str(archive),source_revision=revision,
                archive_sha256=digest(archive),archive_bytes=archive.stat().st_size,
                manifest_sha256=digest(out/'MANIFEST.json'),payload_files=len(files)+1,
                uncompressed_bytes=sum(p.stat().st_size for p in out.rglob('*') if p.is_file()),
                serving_artifact_version=verified['manifest']['artifact_version'])
    print(json.dumps(result,indent=2));return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
    build(p.parse_args().out)
