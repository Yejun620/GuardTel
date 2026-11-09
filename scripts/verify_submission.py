"""Standalone checksum/path verifier for an immutable GuardTel submission directory."""
import argparse
import hashlib
import json
from pathlib import Path,PurePosixPath


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def admitted_path(name):
    p=PurePosixPath(name)
    if p.is_absolute() or '..' in p.parts or '\\' in name or str(p)!=name:raise ValueError('Unsafe submission path')
    if name in ('README.md','verify_submission.py'):return
    if not p.parts or p.parts[0] not in ('source','serving'):raise ValueError('Unexpected top-level payload')
    if any(part in ('.git','.env','.aws','.codex','.agents') for part in p.parts):raise ValueError('Private metadata is forbidden')
    if p.parts[0]=='source':
        if len(p.parts)>1 and p.parts[1] in ('data','runs','research') and name not in ('source/data/.gitkeep','source/runs/.gitkeep'):
            raise ValueError('Private raw/run/research payload is forbidden')
        if p.name.endswith('_truth.json') and name!='source/examples/development_evaluation/development_truth.json':
            raise ValueError('New offline oracle labels are forbidden')
    serving_data_modules={
        'serving/external/PrvTel/prvtel/data/'+module
        for module in ('preprocessing.py','dataloaders.py','big_data_transforms.py')}
    if p.parts[0]=='serving' and (p.name.endswith('_truth.json') or
            any(part in ('data','runs','research') for part in p.parts[1:]) and name not in serving_data_modules):
        raise ValueError('Serving raw/offline payload is forbidden')
    if p.name in ('id_rsa','id_ed25519','credentials') or p.suffix in ('.pem','.key'):raise ValueError('Credential payload is forbidden')


def inventory(root):
    root=Path(root);files={}
    for p in sorted(root.rglob('*')):
        if p.is_symlink():raise ValueError('Submission symlinks are forbidden')
        if p.is_file() and p!=root/'MANIFEST.json':
            name=p.relative_to(root).as_posix();admitted_path(name)
            files[name]=dict(sha256=digest(p),bytes=p.stat().st_size)
    return files


def verify(root):
    root=Path(root)
    if root.is_symlink() or (root/'MANIFEST.json').is_symlink():raise ValueError('Unsafe manifest root')
    manifest=json.loads((root/'MANIFEST.json').read_text())
    if manifest['format_version']!=1 or manifest['scope']!='guardtel_branch_submission_v1':raise ValueError('Unknown package format')
    for name in manifest['files']:admitted_path(name)
    if inventory(root)!=manifest['files']:raise ValueError('Missing, changed or extra submission files')
    completion=json.loads((root/'source/docs/results/guardtel_final_v1/completion.json').read_text())
    if completion['status']!='completed_final_do_not_rerun':raise ValueError('Final completion guard missing')
    serving=json.loads((root/'serving/manifest.json').read_text())
    if serving['artifact_version']!=manifest['serving_artifact_version']:raise ValueError('Wrong serving artifact')
    actual={p.relative_to(root/'serving').as_posix():dict(sha256=digest(p),bytes=p.stat().st_size)
            for p in (root/'serving').rglob('*') if p.is_file() and p!=root/'serving/manifest.json'}
    if actual!=serving['files']:raise ValueError('Serving sub-inventory changed')
    print(f"Verified {len(manifest['files'])+1} files; source {manifest['source_revision']}; completed final stays closed.")
    return manifest


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path(__file__).resolve().parent)
    verify(p.parse_args().root)
