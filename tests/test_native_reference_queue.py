"""Native-input gates reject variants and corruption; loss ablation is isolated."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from native_reference_contract import native_input,REQUIRED_CHECKS,MECHANISM


class NativeGate(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/'runs',prefix='native-gate-test-')
        self.root=Path(self.temp.name);self.gate=self.root/'manifest.json'
        (self.root/'source.py').write_text('reviewed test fixture\n')
        (self.root/'synthetic.csv').write_text('x,y\n'+'1,2\n'*20000)
        digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        self.job=dict(rows=20000,epsilon=2,columns=['x','y'],reference_sha256='reference')
        self.data=dict(state='completed',mechanism=MECHANISM,rows=20000,epsilon_total=2,columns=['x','y'],
            reference_sha256='reference',checks={k:True for k in REQUIRED_CHECKS},
            epsilon_allocations={'network':1,'conditionals':1},
            reviewed_source_files={'source.py':digest(self.root/'source.py')},
            synthetic_sha256=digest(self.root/'synthetic.csv'))
        self.save()
    def tearDown(self):self.temp.cleanup()
    def save(self):self.gate.write_text(json.dumps(self.data))
    def load(self):return native_input(self.gate,self.job,self.root)
    def test_complete_fixture_contract_is_accepted(self):
        path,d=self.load();self.assertEqual(path,self.root/'synthetic.csv')
    def test_missing_input_stays_gated(self):
        self.gate.unlink()
        with self.assertRaisesRegex(ValueError,'not prepared'):self.load()
    def test_current_variants_cannot_be_substituted(self):
        for mechanism in ['public_schema_privbayes_replace_one_v1','public_schema_privbayes_replace_one_v2']:
            self.data['mechanism']=mechanism;self.save()
            with self.assertRaisesRegex(ValueError,'not eligible'):self.load()
    def test_review_check_and_budget_must_pass(self):
        self.data['checks']['fresh_mechanism_rng']=False;self.save()
        with self.assertRaisesRegex(ValueError,'incomplete'):self.load()
        self.data['checks']['fresh_mechanism_rng']=True
        self.data['epsilon_allocations']={'network':2,'conditionals':2};self.save()
        with self.assertRaisesRegex(ValueError,'total epsilon'):self.load()
    def test_code_or_csv_drift_is_rejected(self):
        (self.root/'source.py').write_text('changed\n')
        with self.assertRaisesRegex(ValueError,'source changed'):self.load()
        self.data['reviewed_source_files']['source.py']=hashlib.sha256((self.root/'source.py').read_bytes()).hexdigest();self.save()
        (self.root/'synthetic.csv').write_text('changed\n')
        with self.assertRaisesRegex(ValueError,'CSV'):self.load()


class Ablation(unittest.TestCase):
    def test_only_two_native_penalties_are_zeroed_and_loss_stays_finite(self):
        code='''
import hashlib,inspect,sys,textwrap
sys.path.insert(0,'external/PrvTel');sys.path.insert(0,'scripts')
import torch
from prvtel.models.VAE_corr import VAE
from native_correlation_ablation import apply
torch.set_num_threads(1);torch.manual_seed(0)
source=textwrap.dedent(inspect.getsource(VAE.loss));expected=hashlib.sha256(source.encode()).hexdigest()
path=inspect.getsourcefile(VAE);file_hash=hashlib.sha256(open(path,'rb').read()).hexdigest()
model=VAE(input_dim=8,num_conts=4,num_cats_per_col=[2,2],latent_dim=4,hidden_dim=16,device='cpu')
x=torch.cat([torch.nn.functional.one_hot(torch.randint(0,2,(32,)),2).float(),torch.nn.functional.one_hot(torch.randint(0,2,(32,)),2).float(),torch.randn(32,4)],dim=1)
outputs=model(x)
torch.manual_seed(42);before=model.loss(x,outputs[0],outputs[1],outputs[2],0.01)
result=apply(expected)
torch.manual_seed(42);after=model.loss(x,outputs[0],outputs[1],outputs[2],0.01)
assert sorted(result['changed_multipliers'])==['cat_corr_penalty','corr_penalty']
assert all(torch.isfinite(v).all() for v in after)
assert float(after[0].detach())<float(before[0].detach())
assert torch.equal(after[2],before[2])
assert hashlib.sha256(open(path,'rb').read()).hexdigest()==file_hash
'''
        result=subprocess.run([sys.executable,'-B','-c',code],cwd=ROOT,capture_output=True,text=True,timeout=60)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

if __name__=='__main__':unittest.main()
