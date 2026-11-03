import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
spec=importlib.util.spec_from_file_location('installer',Path(__file__).resolve().parents[1]/'scripts/download_team_model.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class InstallTest(unittest.TestCase):
    def archive(self, root, files):
        p=root/'model.tar.gz'
        with tarfile.open(p,'w:gz') as tar:
            for name, data in files.items():
                info=tarfile.TarInfo(name); info.size=len(data)
                tar.addfile(info,io.BytesIO(data))
        return p
    def test_verified_install_and_overwrite_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); data=b'fixture'
            manifest=json.dumps({'files':{'weights':{'sha256':hashlib.sha256(data).hexdigest()}}}).encode()
            p=self.archive(root,{'weights':data,'manifest.json':manifest})
            release={'archive_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'manifest_sha256':hashlib.sha256(manifest).hexdigest()}
            m.install(p,root/'out',release)
            self.assertEqual((root/'out/weights').read_bytes(),data)
            with self.assertRaises(FileExistsError):m.install(p,root/'out',release)
            release['archive_sha256']='bad'
            with self.assertRaises(ValueError):m.install(p,root/'other',release)
            self.assertFalse((root/'other').exists())
    def test_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); p=self.archive(root,{'../escape':b'bad'})
            with self.assertRaises(ValueError):
                m.install(p,root/'out',{'archive_sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
            self.assertFalse((root/'escape').exists())
    def test_default_installs_bundled_model_without_network(self):
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(__file__).resolve().parents[1]
            code = """import sys, runpy
from pathlib import Path

def reject_network(event, args):
    if event == 'socket.connect':
        raise RuntimeError('Installer must use the bundled archive')
sys.addaudithook(reject_network)
sys.argv = [sys.argv[1], '--dest', sys.argv[2]]
runpy.run_path(sys.argv[0], run_name='__main__')
"""
            subprocess.run([sys.executable, '-B', '-S', '-c', code,
                            str(root/'scripts/download_team_model.py'), str(Path(tmp)/'model')], check=True,
                           capture_output=True, text=True, cwd=tmp)
            self.assertTrue((Path(tmp)/'model/model.pth').is_file())
            self.assertTrue((Path(tmp)/'model/preprocessors.pkl').is_file())

if __name__=='__main__':unittest.main()
