"""Submission path guards, integrity and deterministic archives on invented files."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
from verify_submission import admitted_path,digest,inventory,verify
spec=importlib.util.spec_from_file_location('submission_builder',ROOT/'scripts/build_submission.py')
builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)


def fixture(root):
    (root/'README.md').write_text('invented package')
    (root/'verify_submission.py').write_text('# invented verifier fixture')
    completion=root/'source/docs/results/guardtel_final_v1/completion.json';completion.parent.mkdir(parents=True)
    completion.write_text(json.dumps(dict(status='completed_final_do_not_rerun')))
    serving=root/'serving';serving.mkdir();(serving/'fixture.bin').write_bytes(b'fixed payload')
    (serving/'manifest.json').write_text(json.dumps(dict(artifact_version='fixture',files={
        'fixture.bin':dict(sha256=digest(serving/'fixture.bin'),bytes=13)})))
    manifest=dict(format_version=1,scope='guardtel_branch_submission_v1',source_revision='a'*40,
                  serving_artifact_version='fixture',files=inventory(root))
    (root/'MANIFEST.json').write_text(json.dumps(manifest));return manifest


class SubmissionTests(unittest.TestCase):
    def test_paths_deny_traversal_secrets_raw_runs_and_new_truths(self):
        for name in ('../escape','/absolute','source/a/../b','source/.env','source/.git/config',
                     'source/data/raw.csv','source/runs/final/result.json','source/research/report.md',
                     'source/final_truth.json','serving/final_truth.json','source/id_ed25519','source/key.pem',
                     'serving/data/raw.csv','serving/external/PrvTel/prvtel/data/raw.csv',
                     'serving/external/PrvTel/prvtel/data/preprocessing.py/raw.csv'):
            with self.assertRaises(ValueError,msg=name):admitted_path(name)
        for name in ('source/data/.gitkeep','source/runs/.gitkeep',
                     'source/examples/development_evaluation/development_truth.json','serving/src/a.py',
                     'serving/external/PrvTel/prvtel/data/preprocessing.py',
                     'serving/external/PrvTel/prvtel/data/dataloaders.py',
                     'serving/external/PrvTel/prvtel/data/big_data_transforms.py'):
            admitted_path(name)

    def test_manifest_verifies_then_rejects_file_tampering(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);fixture(root)
            with contextlib.redirect_stdout(io.StringIO()):verify(root)
            (root/'README.md').write_text('changed')
            with self.assertRaises(ValueError):verify(root)

    def test_final_completion_must_remain_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);m=fixture(root)
            path=root/'source/docs/results/guardtel_final_v1/completion.json';path.write_text(json.dumps(dict(status='pending')))
            m['files']=inventory(root);(root/'MANIFEST.json').write_text(json.dumps(m))
            with self.assertRaisesRegex(ValueError,'completion'):verify(root)

    def test_serving_extra_file_rejected_even_when_outer_manifest_is_updated(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);m=fixture(root);(root/'serving/extra.txt').write_text('unexpected')
            m['files']=inventory(root);(root/'MANIFEST.json').write_text(json.dumps(m))
            with self.assertRaisesRegex(ValueError,'sub-inventory'):verify(root)

    def test_symlinks_and_oracle_files_are_not_inventoried(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'README.md').symlink_to(ROOT/'README.md')
            with self.assertRaises(ValueError):inventory(root)
            (root/'README.md').unlink();(root/'source').mkdir();(root/'source/final_truth.json').write_text('{}')
            with self.assertRaises(ValueError):inventory(root)

    def test_archive_is_byte_identical_and_cannot_include_itself(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);root=folder/'payload';root.mkdir();fixture(root)
            a=folder/'a.tar.gz';b=folder/'different-name.tar.gz'
            builder.deterministic_archive(root,a);builder.deterministic_archive(root,b)
            self.assertEqual(a.read_bytes(),b.read_bytes())
            with self.assertRaises(ValueError):builder.deterministic_archive(root,root/'inside.tar.gz')

    def test_builder_refuses_existing_output_before_git_or_copying(self):
        with patch.object(Path,'exists',return_value=True),patch.object(builder.subprocess,'check_output',side_effect=AssertionError('Git read')) as git:
            with self.assertRaises(FileExistsError):builder.build(ROOT/'runs/existing')
            git.assert_not_called()


if __name__=='__main__':unittest.main()
