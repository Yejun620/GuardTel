import json
from pathlib import Path
import subprocess
import sys
import unittest

from app.backend_api import response, UnifiedBackend

ROOT = Path(__file__).resolve().parents[1]
QUERY = dict(id='q', aggregate=dict(function='count', column=None), predicates=[])
CONTRACT = dict(serious_error=dict(tau_rel=.5, tau_abs={'count':10, 'sum:IN_BYTES':49368.737}))


class BackendTests(unittest.TestCase):
    def test_model_fallback_never_inherits_summary_certificate(self):
        h = dict(g2_decision='ANSWER', model_estimate=100, g2_score=.1, g2_threshold=.2)
        s = dict(estimate=None, interval=[0,1000], exact=False)
        r = response(QUERY, 'summary_then_g2', {}, CONTRACT, h, s)
        self.assertEqual(r['decision'], 'ANSWER')
        self.assertIsNone(r['uncertainty']['interval'])
        self.assertFalse(r['uncertainty']['within_tolerance_for_all_interval_values'])
        self.assertEqual(r['evidence']['summary_interval'], [0,1000])

    def test_approximate_summary_and_exact_summary_are_distinct(self):
        for lo,hi,exact in ((90,110,False),(100,100,True)):
            r = response(QUERY, 'summary', {}, CONTRACT,
                         summary=dict(estimate=100, interval=[lo,hi], exact=exact))
            self.assertEqual(r['uncertainty']['exact'], exact)
            self.assertTrue(r['uncertainty']['within_tolerance_for_all_interval_values'])
            self.assertFalse(r['privacy_guarantee_claimed'])

    def test_invalid_domain_and_aggregates_are_rejected(self):
        for value in (-1, 1.5, True, 2**63):
            q = dict(QUERY, predicates=[dict(column='PROTOCOL', operator='eq', value=value)])
            with self.assertRaises(ValueError):
                response(q, 'summary', {}, CONTRACT, summary={})
        q = dict(QUERY, aggregate=dict(function='mean', column='FLOW_DURATION_MILLISECONDS'))
        with self.assertRaises(ValueError):
            response(q, 'summary', {}, CONTRACT, summary={})

    def test_query_metadata_does_not_echo_evaluator_fields(self):
        r = response(dict(QUERY, truth=123), 'summary', {}, CONTRACT,
                     summary=dict(estimate=None, interval=[0,1000], exact=False))
        self.assertNotIn('truth', r['query'])
        self.assertEqual(r['decision'], 'ABSTAIN')

    def test_actual_audited_worker_and_malformed_request_recovery(self):
        requests = '\n'.join(('bad json', json.dumps(dict(text='count where PROTOCOL = 6')),
                               json.dumps(dict(text='count', unexpected=True))))+'\n'
        p = subprocess.run([sys.executable, '-B', 'scripts/backend_worker.py'], cwd=ROOT,
                           input=requests, capture_output=True, text=True, check=True)
        rows = [json.loads(line) for line in p.stdout.splitlines()]
        self.assertEqual([r['ok'] for r in rows], [False,True,False])
        self.assertEqual(rows[1]['record']['schema_version'], 'guardtel-response-v1')
        self.assertFalse(rows[1]['scored'])


if __name__ == '__main__':
    unittest.main()
