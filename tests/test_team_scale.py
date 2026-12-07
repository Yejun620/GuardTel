"""Scale serving, cache integrity and resource bounds on invented tables."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'src'))
from scripts.run_team_scale_queue import available, jobs
from scripts.audit_team_query_history import identity
from guardtel.query import validate
try:
    import numpy as np
    from app.team_scale import ScaleService
    HAVE=True
except ImportError:
    HAVE=False


@unittest.skipUnless(HAVE,'numerical runtime not installed')
class ScaleTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        columns=['L4_SRC_PORT','L4_DST_PORT','PROTOCOL','IN_BYTES','OUT_BYTES','IN_PKTS','OUT_PKTS','FLOW_DURATION_MILLISECONDS']
        data=[[1,22,6,100,50,1,1,10],[2,53,17,200,50,1,1,10]]
        pool=self.root/'pools.npz'
        np.savez(pool,**{c:np.array([r[i] for r in data]*2) for i,c in enumerate(columns)})
        ref=self.root/'reference.csv'
        ref.write_text(','.join(columns)+'\n'+'\n'.join(','.join(map(str,r)) for r in data)+'\n')
        summary=self.root/'summary.json'
        summary.write_text(json.dumps(dict(meta=dict(archive_rows=100,archive_sha256='fixture',
            epsilon_count=.5,epsilon_sum=.5,privacy_guarantee_claimed=False),
            cells={'TCP|22|0':[50,5000],'UDP|53|1':[50,10000],'TCP|80|0':[40,4000]},tail_excess={})))
        item=lambda p:dict(path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
        self.index=dict(contract=dict(archive_rows=100,archive_sha256='fixture',pool_seeds=[1,2],per_pool_rows=2,
            g2_lambda=4,disagreement_cap=1000,serious_error=dict(tau_rel=.5,tau_abs={'count':10,'sum:IN_BYTES':49368.737})),
            pools=item(pool),references={'seed43':item(ref),'seed44':item(ref)},summary=item(summary),threshold=0)
        self.save()

    def tearDown(self):self.temp.cleanup()
    def save(self):(self.root/'serving_index.json').write_text(json.dumps(self.index))
    def query(self,port=22):return dict(aggregate=dict(function='count',column=None),
        predicates=[dict(column='L4_DST_PORT',operator='eq',value=port)])

    def test_count_uses_archive_scale(self):
        result=ScaleService(self.root).ask(self.query())
        self.assertEqual(result['model_estimate'],50)
        self.assertEqual(result['decision'],'ANSWER')

    def test_shared_zero_is_overridden_by_precise_summary(self):
        result=ScaleService(self.root).ask(self.query(80))
        self.assertEqual(result['model_estimate'],0)
        self.assertEqual((result['decision'],result['estimate']),('SUMMARY',40))

    def test_no_cutoff_refuses_serving(self):
        self.index['threshold']=None;self.save();service=ScaleService(self.root)
        self.assertIn('g2_score',service.describe(self.query()))
        with self.assertRaisesRegex(ValueError,'Calibrate'):service.ask(self.query())

    def test_cache_corruption_refused(self):
        (self.root/'pools.npz').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'changed'):ScaleService(self.root)


class ResourceAndIdentityTests(unittest.TestCase):
    def test_bounded_queue_smoke_then_three_matched_seeds(self):
        cases=list(jobs())
        self.assertEqual([case[0] for case in cases],['smoke','native_seed42','native_seed43','native_seed44'])
        if not cases[0][2].exists():self.skipTest('local smoke config not present')
        self.assertEqual(json.loads(cases[0][2].read_text())['training']['epochs'],2)
        for label,seed,path,_ in cases[1:]:
            cfg=json.loads(path.read_text())
            self.assertEqual((cfg['seed'],cfg['training']['epochs']),(seed,200))

    def test_busy_gpu_is_not_available_even_with_memory(self):
        self.assertFalse(available(97,10000));self.assertFalse(available(0,1024))
        self.assertTrue(available(10,4096))

    def test_explicit_shared_gpu_mode_requires_free_memory(self):
        self.assertTrue(available(100,10000,True))
        self.assertFalse(available(100,1024,True))

    def test_integer_comparison_identity_normalization(self):
        a=dict(aggregate=dict(function='count',column=None),predicates=[dict(column='IN_BYTES',operator='le',value=127)])
        b=dict(aggregate=dict(function='count',column=None),predicates=[dict(column='IN_BYTES',operator='lt',value=128)])
        self.assertEqual(identity(a),identity(b))

    def test_new_suite_group_disjointness_audit_only(self):
        directory=ROOT/'configs/integration/team_scale_v2_2026-11-21'
        if not directory.exists():self.skipTest('local new scale suite not present')
        groups=[]
        for name in ('development','calibration','reserved_final'):
            qs=json.loads((directory/(name+'.json')).read_text())['queries']
            self.assertEqual(len(qs),144)
            for q in qs:validate(q)
            identities={identity(q,True) for q in qs}
            self.assertEqual(len(identities),72);groups.append(identities)
        self.assertFalse(groups[0]&groups[1] or groups[0]&groups[2] or groups[1]&groups[2])


if __name__=='__main__':unittest.main()
