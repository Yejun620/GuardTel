"""Preserve frozen numerical policy while clarifying historical metrics and UI scope."""
import ast
import contextlib
import copy
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from app.chat import plan as P
from app.chat import witness_card
from app.chat.router import Router
from app.witness_engine import (WitnessEngine, EVIDENCE, HISTORICAL_EVALUATION,
                                REASON_TEXT, report, verify_retained_inputs)

ROOT = Path(__file__).resolve().parents[1]
QUERY = P.normalize(dict(function='count', column=None, predicates=[]))


class FakeModel:
    def __init__(self, value, name):
        self.value, self.name = value, name

    def ask(self, query):
        return dict(model=self.name, label=self.name, estimate=self.value,
                    own_check='answer', own_reason='', per_batch=[self.value]*5)


def engine(values):
    result = WitnessEngine.__new__(WitnessEngine)
    result.models = [FakeModel(v,str(i)) for i,v in enumerate(values)]
    return result


class WitnessIntegrationTests(unittest.TestCase):
    def test_frozen_numerical_functions_and_constants_match_upstream(self):
        original = subprocess.run(['git','show','c011dcb:app/witness_engine.py'],
                                  cwd=ROOT,check=True,capture_output=True,text=True).stdout
        current = (ROOT/'app/witness_engine.py').read_text()
        def definitions(source):
            tree = ast.parse(source); result = {}
            for node in tree.body:
                if isinstance(node,ast.FunctionDef):
                    result[node.name] = ast.dump(node, include_attributes=False)
                if isinstance(node,ast.ClassDef):
                    for child in node.body:
                        if isinstance(child,ast.FunctionDef):
                            result[node.name+'.'+child.name] = ast.dump(child,include_attributes=False)
                if isinstance(node,ast.Assign):
                    for target in node.targets:
                        names = [t.id for t in target.elts] if isinstance(target,ast.Tuple) else [getattr(target,'id','')]
                        if set(names) & {'ROWS','ARCHIVE','NBATCH','FLOOR','SPREAD_MAX','Z','UDP_BIG_SHARE','BARELY',
                                         'TIER_PORTS','TIER_CATEGORIES','DOC_PORTS','DOC_CATEGORIES'}:
                            result[','.join(names)] = ast.dump(node,include_attributes=False)
            return result
        before, after = definitions(original), definitions(current)
        keys = ['WitnessEngine.ask','Model.ask','Model._check','tolerance','hard_broken',
                'clearly_more','measure','mask','port_tier','named','named_tier',
                'ROWS,ARCHIVE,NBATCH','FLOOR','SPREAD_MAX,Z,UDP_BIG_SHARE,BARELY',
                'TIER_PORTS','TIER_CATEGORIES','DOC_PORTS','DOC_CATEGORIES']
        for key in keys:
            self.assertEqual(before[key],after[key],key)

    def test_median_zero_is_not_four_exact_zeros(self):
        for estimates in ([0,0,0,8],[0,0,0,None]):
            res = engine(estimates).ask_chat(QUERY)
            self.assertEqual((res['decision'],res['value']),('ANSWER',0))
            for lang in ('en','ko'):
                text, card = witness_card.card(QUERY,res,lang)
                self.assertNotIn('All four models say 0',str(card))
                self.assertNotIn('모델 4개 모두 0',str(card))
                self.assertIn('not verified' if lang=='en' else '확인한 것은 아니',text)
                self.assertEqual(card['number'],0)
                self.assertFalse(card['raw'])
            count_row = dict(card['evidence'])['사용 가능한 추정 / 정확히 0인 추정']
            self.assertIn('3/4',count_row)

    def test_unconfirmed_nonzero_is_withheld_and_scaled_only_for_display(self):
        res = engine([100,101,102,103]).ask_chat(QUERY)
        self.assertEqual(res['decision'],'ABSTAIN')
        self.assertEqual(res['verdict'],'not_confirmed')
        text,card = witness_card.card(QUERY,res,'en')
        self.assertEqual(card['decision'],'abstain')
        self.assertTrue(card['raw'])
        self.assertEqual(card['number'],507.5)
        self.assertNotIn('507.5',text)
        self.assertIn('withheld',text)
        self.assertIn('not a new100k evaluation',str(card['evidence']))

    def test_historical_counts_match_saved_aggregate_without_inference(self):
        saved = json.loads((ROOT/'sunghyun_lab/nlq2/exp/graded_round9.json').read_text())
        self.assertEqual(HISTORICAL_EVALUATION['questions_evaluated'],saved['n'])
        self.assertEqual(HISTORICAL_EVALUATION['research_shown_including_unconfirmed'],saved['K9']['shown']['n'])
        self.assertEqual(EVIDENCE['zero']['serious_errors'],saved['K9']['zero']['serious'])
        self.assertEqual(EVIDENCE['not_confirmed']['serious_errors'],saved['K9']['warn']['serious'])
        self.assertEqual(EVIDENCE['shown']['seriously_wrong'],saved['K9']['shown']['rate'])
        self.assertAlmostEqual(HISTORICAL_EVALUATION['research_shown_coverage_generated'],165/280)
        self.assertFalse(HISTORICAL_EVALUATION['new_chat_or_100k_evaluation'])
        out=io.StringIO()
        with contextlib.redirect_stdout(out):report()
        self.assertIn('165/255',out.getvalue())
        self.assertIn('165/280',out.getvalue())
        self.assertIn('13 unconfirmed',out.getvalue())
        self.assertIn('estimate',out.getvalue())

    def test_changed_or_incomplete_retained_inputs_fail_closed(self):
        source = json.loads((ROOT/'artifacts/witness_v1/retained_manifest.json').read_text())
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);manifest=root/'artifacts/witness_v1/retained_manifest.json'
            manifest.parent.mkdir(parents=True)
            manifest.write_text(json.dumps(source))
            for name in source['files']:
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'retained input changed'):
                verify_retained_inputs(root)
            source['files']={};manifest.write_text(json.dumps(source))
            with self.assertRaisesRegex(ValueError,'Incomplete'):
                verify_retained_inputs(root)

    def test_selected_witness_never_falls_through_to_hybrid_for_grouped_queries(self):
        class Worker:
            def __init__(self):self.calls=[]
            def call(self,request):
                self.calls.append(request)
                return dict(ok=True,result=dict(verdict='unsupported',decision='ABSTAIN',reason='single_number_only'))
        worker=Worker();router=Router(worker,None,{'engines':[{'id':'witness','ready':True}]})
        router.local.engine='witness'
        query=P.normalize(dict(QUERY,group_by='PROTOCOL'))
        _,card,decision,value=router.run(query,'en','flows')
        self.assertEqual(worker.calls[0]['op'],'witness')
        self.assertEqual(decision,'ABSTAIN')
        self.assertIsNone(value)
        self.assertTrue(card['unvalidated'])


if __name__=='__main__':unittest.main()
