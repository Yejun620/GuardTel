import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
from app.refinement_service import RefinementService
from guardtel.query import COLUMNS


class ExportedRefinement(unittest.TestCase):
    def bundle(self,root,method='summary'):
        synopsis=root/'synopsis';synopsis.mkdir()
        np.savez(synopsis/'cells.npz',codes=np.zeros((1,len(COLUMNS)),np.uint16),counts=np.array([100]),sums=np.array([1000]))
        digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        metadata=dict(columns=list(COLUMNS),cuts={c:[0] for c in COLUMNS},archive_rows=100,
                      archive_sha256='toy',cells_sha256=digest(synopsis/'cells.npz'),privacy_guarantee_claimed=False)
        (synopsis/'metadata.json').write_text(json.dumps(metadata))
        config=dict(method=method,contract=dict(archive_rows=100,archive_sha256='toy',
                    serious_error=dict(tau_rel=.5,tau_abs={'count':10,'sum:IN_BYTES':100})),
                    synopsis=dict(kind='grid',path='synopsis'),cutoffs={})
        (root/'service.json').write_text(json.dumps(config))
        manifest=dict(privacy_guarantee_claimed=False,files={p:digest(root/p) for p in ('service.json','synopsis/cells.npz','synopsis/metadata.json')})
        (root/'manifest.json').write_text(json.dumps(manifest))

    def test_summary_service_handles_abstention_without_a_model_and_sanitizes_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);self.bundle(root);service=RefinementService(root)
            q=dict(id='q',truth=999,aggregate=dict(function='count',column=None),
                   predicates=[dict(column='PROTOCOL',operator='eq',value=6)])
            r=service.ask(q)
            self.assertEqual(r['decision'],'ABSTAIN')
            self.assertIsNone(r['evidence']['g2_score'])
            self.assertNotIn('truth',r['query'])
            q['predicates']=[];r=service.ask(q)
            self.assertEqual(r['estimate'],100)
            self.assertTrue(r['uncertainty']['exact'])

    def test_tampered_export_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);self.bundle(root)
            with (root/'synopsis/cells.npz').open('ab') as stream:stream.write(b'x')
            with self.assertRaises(ValueError):RefinementService(root)

    def test_model_policy_cannot_silently_use_a_summary_only_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);self.bundle(root,'calibrated_projection')
            with self.assertRaises(ValueError):RefinementService(root)


if __name__=='__main__':unittest.main()
