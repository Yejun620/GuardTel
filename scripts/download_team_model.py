"""Install the verified team model included in the Git checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
import urllib.request
ROOT = Path(__file__).resolve().parents[1]

def install(archive, destination, release):
    archive, destination = Path(archive), Path(destination)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != release['archive_sha256']:
        raise ValueError('Archive checksum mismatch')
    if destination.exists():
        raise FileExistsError(f'Refusing to replace {destination}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        stage = Path(temporary)/'bundle'
        stage.mkdir()
        with tarfile.open(archive, 'r:gz') as tar:
            members = tar.getmembers()
            names = [m.name for m in members]
            if len(names) != len(set(names)) or any(not m.isfile() or Path(m.name).name != m.name for m in members):
                raise ValueError('Unsafe archive member')
            for member in members:
                with tar.extractfile(member) as src, (stage/member.name).open('wb') as dst:
                    shutil.copyfileobj(src, dst)
        raw = (stage/'manifest.json').read_bytes()
        if hashlib.sha256(raw).hexdigest() != release['manifest_sha256']:
            raise ValueError('Manifest checksum mismatch')
        manifest = json.loads(raw)
        if set(names) != set(manifest['files']) | {'manifest.json'}:
            raise ValueError('Unexpected artifact files')
        for name, info in manifest['files'].items():
            if hashlib.sha256((stage/name).read_bytes()).hexdigest() != info['sha256']:
                raise ValueError(f'Artifact checksum mismatch: {name}')
        stage.rename(destination)
    return destination

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive', type=Path, help='Override the bundled archive path')
    p.add_argument('--url', help='Override release URL (same pinned checksum required)')
    p.add_argument('--dest', type=Path, default=ROOT/'runs/artifacts/native_nonprivate_seed42_v1')
    a = p.parse_args()
    release = json.loads((ROOT/'configs/inference/team_model.json').read_text())
    if not a.url:
        archive = a.archive or ROOT / release['archive_relative_path']
        if not archive.is_file():
            p.error(f'Model archive missing: {archive}. Fetch the current sharing branch including artifacts/models/.')
        print(install(archive, a.dest, release))
    else:
        if a.archive:
            p.error('Use either --archive or --url')
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp)/'model.tar.gz'
            try:
                with urllib.request.urlopen(a.url, timeout=60) as src, archive.open('wb') as dst:
                    shutil.copyfileobj(src, dst)
            except Exception as exc:
                p.error(f'Download failed: {exc}. Use the bundled archive by omitting --url.')
            print(install(archive, a.dest, release))
if __name__ == '__main__':
    main()
