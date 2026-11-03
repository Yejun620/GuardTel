"""Meaningful boundary, sensitivity and mechanism checks; not a proof by testing."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from public_schema_privbayes import encode_public,decode_public,public_noisy_counts,run_variant


class ZeroNoise:
    def __init__(self): self.scale=None
    def laplace(self,loc,scale,size): self.scale=scale;return np.zeros(size)


class VariantReview(unittest.TestCase):
    def schema(self):
        return json.loads((ROOT/'configs/nf_unsw_nb15_v2/public_schema_privbayes_smoke_v1.json').read_text())

    def test_replace_one_histogram_sensitivity_and_full_public_support(self):
        a=pd.DataFrame({'x':[0,0,0,0],'y':[0,0,0,0]})
        b=a.copy();b.loc[0]=[2,3]
        cardinalities={'x':3,'y':4}
        rng=ZeroNoise();left=public_noisy_counts(['x','y'],a,cardinalities,0.5,rng)
        right=public_noisy_counts(['x','y'],b,cardinalities,0.5,rng)
        self.assertEqual(len(left),12)
        self.assertEqual(left[['x','y']].values.tolist(),right[['x','y']].values.tolist())
        self.assertEqual(float(np.abs(left['count']-right['count']).sum()),2)
        self.assertEqual(rng.scale,4)

    def test_recordwise_clipping_and_exact_port_query_bins(self):
        schema=self.schema()
        f=pd.DataFrame({c:[0,53,443,np.nan] for c in schema['columns']})
        f.loc[0,'IN_BYTES']=-10;f.loc[3,'IN_BYTES']=np.inf
        encoded=encode_public(f,schema)
        decoded=decode_public(encoded,schema)
        self.assertEqual(decoded.loc[1,'L4_DST_PORT'],53)
        self.assertEqual(decoded.loc[2,'L4_DST_PORT'],443)
        self.assertEqual(decoded.loc[0,'IN_BYTES'],0)
        self.assertTrue(np.isfinite(decoded.to_numpy()).all())
        self.assertTrue((decoded.PROTOCOL.between(0,255)).all())
        self.assertTrue((decoded.IN_BYTES.between(0,2**32-1)).all())
        changed=f.copy();changed.loc[2,'IN_BYTES']=123456789
        other=encode_public(changed,schema)
        self.assertEqual(int((encoded!=other).any(axis=1).sum()),1)

    def test_unsupported_adjacency_and_budget_fail_before_private_access(self):
        schema=self.schema();frame=pd.DataFrame(0,index=range(schema['rows']),columns=schema['columns'])
        bad=copy.deepcopy(schema);bad['epsilon_total']=1
        with self.assertRaisesRegex(ValueError,'sum'):
            run_variant(frame,bad,Path('/does-not-exist'),None)
        bad=copy.deepcopy(schema);bad['adjacency']='user_level'
        with self.assertRaisesRegex(ValueError,'fixed-size'):
            run_variant(frame,bad,Path('/does-not-exist'),None)

    def test_fresh_noise_and_public_description_metadata(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'runs',prefix='privacy-variant-test-') as folder:
            base=Path(folder)
            script='''
import json,sys
from pathlib import Path
sys.path.insert(0,'scripts')
import pandas as pd
from public_schema_privbayes import run_variant
from prvtel_privbayes_runtime import load_runtime
schema=json.loads(Path(sys.argv[1]).read_text());schema['rows']=64
frame=pd.DataFrame({c:[i%8 for i in range(64)] for c in schema['columns']})
out=Path(sys.argv[2]);out.mkdir()
_,ledger=run_variant(frame,schema,out,load_runtime)
assert ledger['epsilon_total']==2 and ledger['mechanism_rng'].startswith('fresh')
assert not ledger['privacy_guarantee_claimed']
'''
            products=[]
            for index in range(2):
                out=base/f'case{index}'/'prep';out.parent.mkdir()
                result=subprocess.run([sys.executable,'-B','-c',script,
                    str(ROOT/'configs/nf_unsw_nb15_v2/public_schema_privbayes_smoke_v1.json'),str(out)],
                    cwd=ROOT,capture_output=True,text=True,timeout=60)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                products.append((out/'description.json').read_bytes())
                desc=json.loads(products[-1])
                self.assertEqual(desc['meta']['num_tuples'],64)
                self.assertEqual(desc['meta']['candidate_keys'],[])
                for attribute in desc['attribute_description'].values():
                    self.assertEqual(attribute['missing_rate'],0)
                    self.assertEqual(attribute['distribution_bins'],list(range(len(attribute['distribution_bins']))))
            self.assertNotEqual(products[0],products[1], 'Fresh mechanism noise must not repeat seed0 outputs.')

    def test_raw_reads_and_unapproved_preprocessing_files_are_blocked(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'runs',prefix='privacy-boundary-test-') as folder:
            run=Path(folder);(run/'preprocess').mkdir();(run/'private').mkdir()
            for p in [run/'preprocess/manifest.json',run/'preprocess/synthetic.csv',
                      run/'preprocess/unapproved.csv',run/'private/raw.csv']:
                p.write_text('test')
            code='''
import sys
from pathlib import Path
sys.path.insert(0,'scripts')
from privacy_boundary import install_boundary
run=Path(sys.argv[1]);attempts=install_boundary(run/'preprocess/manifest.json',run/'model')
assert (run/'preprocess/synthetic.csv').read_text()=='test'
for p in [run/'private/raw.csv',run/'preprocess/unapproved.csv',Path('data/processed/nf_unsw_nb15_v2/pilot_selected.csv')]:
 try: p.read_text()
 except PermissionError: pass
 else: raise AssertionError('Unapproved raw read succeeded')
assert len(attempts)==3
'''
            result=subprocess.run([sys.executable,'-B','-c',code,str(run)],cwd=ROOT,capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)


if __name__=='__main__': unittest.main()
