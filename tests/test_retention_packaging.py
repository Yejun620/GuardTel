"""Package boundaries and integrity, using temporary fixture files only."""
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from research import package_candidates as package


class PackagingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / 'checkout'
        self.root.mkdir()
        self.mock = patch.object(package, 'ROOT', self.root)
        self.mock.start()
        self.addCleanup(self.mock.stop)

    def write(self, name, blob=b'fixture\n'):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(blob)
        return path

    def test_payload_and_outside_scope_rejected(self):
        for name in ('research/runs/oracle.json', 'research/offline/truth.py',
                     'research/source.csv', 'research/source.json', 'research/model.npz',
                     'research/.venv/config.py', 'src/guardtel/new.py', '../escape.md'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                package.inspect_candidate(name)

    def test_binary_secret_and_symlink_rejected(self):
        for name, blob in [('research/a.py', b'x\0y'),
                           ('research/b.md', b'AKIA' + b'A' * 16),
                           ('research/report/figures/fake.png', b'not png')]:
            self.write(name, blob)
            with self.subTest(name=name), self.assertRaises(ValueError):
                package.inspect_candidate(name)
        link = self.root / 'research/link.md'
        link.symlink_to(self.write('elsewhere.md'))
        with self.assertRaises(ValueError):
            package.inspect_candidate('research/link.md')

    def test_export_is_exact_and_detects_later_change(self):
        # Real temporary Git fixture: confirm the source index stays byte-identical.
        def git(*args):
            return subprocess.check_output(['git', '-C', str(self.root), *args], stderr=subprocess.DEVNULL)
        git('init', '-q')
        self.write('.gitignore', b'/research/runs/\n')
        git('add', '.gitignore')
        git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
            '-c', 'commit.gpgsign=false', 'commit', '-qm', 'fixture base')
        # A real temporary nested repository supplies the pinned gitlink.
        upstream = self.root / 'external/PrvTel'
        upstream.mkdir(parents=True)
        git('-C', str(upstream), 'init', '-q')
        git('-C', str(upstream), '-c', 'user.name=Fixture',
            '-c', 'user.email=fixture@example.invalid', '-c', 'commit.gpgsign=false',
            'commit', '--allow-empty', '-qm', 'fixture upstream')
        head = git('-C', str(upstream), 'rev-parse', 'HEAD').decode().strip()
        git('update-index', '--add', '--cacheinfo', f'160000,{head},external/PrvTel')
        git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
            '-c', 'commit.gpgsign=false', 'commit', '-qm', 'fixture pin')
        index = (self.root / '.git/index').read_bytes()
        self.write('research/example.py')
        self.write('research/runs/offline_oracle.json', b'{"truth": [123]}')
        out = self.root.parent / 'review'
        package.export(out)
        package.verify(out / 'manifest.json')
        manifest = json.loads((out / 'manifest.json').read_text())
        self.assertEqual(set(manifest['files']), {'research/example.py'})
        with tarfile.open(out / 'candidates.tar') as archive:
            self.assertEqual(archive.getnames(), ['research/example.py'])
        self.assertEqual((self.root / '.git/index').read_bytes(), index)
        paths = (out / 'paths.nul').read_bytes()
        (out / 'paths.nul').write_bytes(b'src/guardtel/unrelated.py\0')
        with self.assertRaisesRegex(ValueError, 'path list changed'):
            package.verify(out / 'manifest.json')
        (out / 'paths.nul').write_bytes(paths)
        self.write('research/example.py', b'changed\n')
        with self.assertRaisesRegex(ValueError, 'Candidate changed'):
            package.verify(out / 'manifest.json')
        self.write('research/example.py')
        with (out / 'candidates.tar').open('ab') as archive:
            archive.write(b'tamper')
        with self.assertRaisesRegex(ValueError, 'archive changed'):
            package.verify(out / 'manifest.json')


if __name__ == '__main__':
    unittest.main()
