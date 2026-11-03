"""V2 mathematical sanity checks and postprocessing/domain regressions."""
import itertools
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from public_schema_privbayes_v2 import mi_sensitivity,encode,decode,reconcile,sparse_marginal,validate


def entropy(counts):
    p=np.array(counts,dtype=float);p=p[p>0]/sum(counts)
    return float(-sum(p*np.log(p)))


class V2Review(unittest.TestCase):
    def schema(self):return json.loads((ROOT/'configs/nf_unsw_nb15_v2/privacy_v2_plan_v1/grouped_16m_n2048.json').read_text())

    def test_mi_replacement_bound_exhaustively_on_small_tables(self):
        for n in range(2,7):
            for a in range(n+1):
                for b in range(n-a+1):
                    for c in range(n-a-b+1):
                        flat=np.array([a,b,c,n-a-b-c]);table=flat.reshape(2,2)
                        mi=entropy(table.sum(axis=0))+entropy(table.sum(axis=1))-entropy(flat)
                        for i,j in itertools.permutations(range(4),2):
                            if flat[i]==0:continue
                            other=flat.copy();other[i]-=1;other[j]+=1;t=other.reshape(2,2)
                            new=entropy(t.sum(axis=0))+entropy(t.sum(axis=1))-entropy(other)
                            self.assertLessEqual(abs(new-mi),mi_sensitivity(n)+1e-12)
        self.assertLess(mi_sensitivity(20000),0.002)

    def test_grouped_protocol_and_public_caps_do_not_make_tcp_udp_from_other(self):
        s=self.schema();f=pd.DataFrame({c:[1,6,17,132] for c in s['columns']})
        f.loc[0,'IN_BYTES']=2**40
        result=decode(encode(f,s),s)
        self.assertEqual(result.loc[1,'PROTOCOL'],6);self.assertEqual(result.loc[2,'PROTOCOL'],17)
        self.assertNotIn(result.loc[0,'PROTOCOL'],[6,17]);self.assertNotIn(result.loc[3,'PROTOCOL'],[6,17])
        self.assertLess(result.IN_BYTES.max(),2**24)
        f.loc[0,'L4_DST_PORT']=53;f.loc[1,'L4_DST_PORT']=443
        result=decode(encode(f,s),s)
        self.assertEqual(result.loc[0,'L4_DST_PORT'],53);self.assertEqual(result.loc[1,'L4_DST_PORT'],443)

    def test_joint_projection_preserves_only_sanitized_target_marginals(self):
        p=np.array([0.7,0,0.3]);q=np.array([0.1,0.4,0,0.5])
        m,fallback=reconcile(np.array([[10,-9,3,0],[0,0,0,0],[3,90,3,1]]),p,q,28)
        np.testing.assert_allclose(m.sum(axis=0),q,atol=1e-6)
        np.testing.assert_allclose(m.sum(axis=1),p,atol=1e-6)
        self.assertTrue(np.all(m>=0))
        self.assertTrue(np.all(m[1]==0));self.assertTrue(np.all(m[:,2]==0))

    def test_sparse_projection_uses_only_dp_vector_and_keeps_valid_distribution(self):
        q,threshold=sparse_marginal([0.8,0.1999,0.0001],20000,32,0.01)
        self.assertAlmostEqual(q.sum(),1);self.assertEqual(q[2],0)
        q,_=sparse_marginal([1/3]*3,64,32,0.01)
        self.assertAlmostEqual(q.sum(),1);self.assertTrue(np.isfinite(q).all())

    def test_candidate_budgets_and_caps_are_valid(self):
        for p in (ROOT/'configs/nf_unsw_nb15_v2/privacy_v2_plan_v1').glob('grouped*.json'):
            s=json.loads(p.read_text());validate(s);self.assertEqual(sum(s['epsilon_split'].values()),2)

    def test_actual_native_sampler_with_v2_public_metadata_and_fresh_rng(self):
        code='''
import sys,json
from pathlib import Path
sys.path.insert(0,'scripts')
import pandas as pd
from public_schema_privbayes_v2 import run_variant
from prvtel_privbayes_runtime import load_runtime
s=json.loads(Path(sys.argv[1]).read_text());s['rows']=128
f=pd.DataFrame({c:[53 if 'PORT' in c else 6 if c=='PROTOCOL' else 100 for _ in range(128)] for c in s['columns']})
out=Path(sys.argv[2]);out.mkdir()
generated,ledger=run_variant(f,s,out,load_runtime)
assert len(generated)==128 and not generated.isna().any().any()
assert ledger['epsilon_total']==2 and ledger['mechanism_rng'].startswith('fresh')
assert not ledger['privacy_guarantee_claimed']
'''
        with tempfile.TemporaryDirectory(dir=ROOT/'runs',prefix='v2-test-') as temp:
            out=Path(temp)/'preprocess'
            p=subprocess.run([sys.executable,'-B','-c',code,str(ROOT/'configs/nf_unsw_nb15_v2/privacy_v2_plan_v1/grouped_16m_n2048.json'),str(out)],
                 cwd=ROOT,capture_output=True,text=True,timeout=60)
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)

if __name__=='__main__':unittest.main()
