"""Stable retained-only backend for team integrations; no evaluator imports.

The summary-then-G2 mode is an experimental comparison, not a certified policy.
The existing demo and its frozen method are not changed by this adapter.
"""
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.query import validate

MODES = ('hybrid', 'summary', 'summary_then_g2')


def checked_query(query):
    validate(query)
    if query['aggregate'] not in ({'function': 'count', 'column': None},
                                   {'function': 'sum', 'column': 'IN_BYTES'}):
        raise ValueError('This backend supports COUNT and SUM(IN_BYTES)')
    for atom in query.get('predicates', []):
        if type(atom['value']) is not int or not 0 <= atom['value'] <= 2**63-1:
            raise ValueError('Conditions require nonnegative int64 integers')


def response(query, mode, versions, contract, hybrid=None, summary=None):
    """Normalize serving evidence without inventing intervals for model answers."""
    checked_query(query)
    if mode not in MODES:
        raise ValueError('Unknown backend mode')
    point = None
    decision, source, code = 'ABSTAIN', None, 'no_accepted_answer'
    bounds = None
    exact = None
    certified = False
    if mode == 'hybrid':
        if hybrid is None:
            raise ValueError('Hybrid evidence is required')
        decision, point = hybrid['decision'], hybrid['estimate']
        source = {'ANSWER': 'generated_samples', 'SUMMARY': 'legacy_tail_summary', 'ABSTAIN': None}[decision]
        code = {'ANSWER': 'legacy_gate_accepted', 'SUMMARY': 'legacy_summary_accepted',
                'ABSTAIN': 'legacy_policy_abstained'}[decision]
    else:
        if summary is None:
            raise ValueError('Joint synopsis evidence is required')
        if summary['estimate'] is not None:
            point, decision, source, code = summary['estimate'], 'SUMMARY', 'joint_grid_summary', 'summary_interval_passed'
            bounds = list(summary['interval'])
            exact, certified = bool(summary['exact']), True
        elif mode == 'summary_then_g2':
            if hybrid is None:
                raise ValueError('G2 evidence is required')
            if hybrid['g2_decision'] == 'ANSWER':
                point, decision, source, code = hybrid['model_estimate'], 'ANSWER', 'generated_samples', 'experimental_g2_fallback'
            else:
                code = 'summary_and_gate_abstained'
        else:
            code = 'summary_interval_too_wide'
    if point is not None and (not math.isfinite(point) or point < 0):
        raise ValueError('Invalid backend estimate')
    if (decision == 'ABSTAIN') != (point is None):
        raise ValueError('Decision and estimate disagree')
    function = query['aggregate']['function']
    floor_key = 'count' if function == 'count' else 'sum:IN_BYTES'
    public_query = dict(id=query.get('id', 'adhoc'), aggregate=dict(query['aggregate']),
                        predicates=[{k: atom[k] for k in ('column', 'operator', 'value')}
                                    for atom in query.get('predicates', [])])
    return dict(schema_version='guardtel-response-v1', query=public_query, mode=mode,
                decision=decision, estimate=point, source=source, reason=code,
                uncertainty=dict(interval=bounds, exact=exact,
                                 within_tolerance_for_all_interval_values=certified,
                                 qualification='Conditional on sound non-private synopsis bounds' if certified else None),
                evidence=dict(summary_interval=list(summary['interval']) if summary is not None else None,
                              g2_score=hybrid['g2_score'] if hybrid is not None else None,
                              g2_threshold=hybrid['g2_threshold'] if hybrid is not None else None),
                tolerance=dict(relative=contract['serious_error']['tau_rel'],
                               absolute=contract['serious_error']['tau_abs'][floor_key]),
                versions=versions, experimental=mode == 'summary_then_g2',
                privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False)


class UnifiedBackend:
    def __init__(self, mode='summary', runtime=None, synopsis=None, contract=None):
        if mode not in MODES:
            raise ValueError('Unknown backend mode')
        self.mode, self.hybrid, self.summary = mode, None, None
        runtime = Path(runtime or ROOT / 'artifacts/serving/final_demo_v1')
        synopsis = Path(synopsis or ROOT / 'artifacts/research/general_summary_v1/retained')
        self.versions = dict(method='guardtel-backend-v1', artifacts={})
        def fingerprint(path):
            return hashlib.sha256(path.read_bytes()).hexdigest()
        if mode in ('hybrid', 'summary_then_g2'):
            from app.team_scale import ScaleService
            self.hybrid = ScaleService(runtime)
            self.contract = self.hybrid.contract
            self.versions['artifacts']['serving_index_sha256'] = fingerprint(runtime / 'serving_index.json')
        else:
            self.contract = contract or json.loads((ROOT / 'artifacts/research/general_summary_v1/contract.json').read_text())
        if mode in ('summary', 'summary_then_g2'):
            from app.grid_synopsis import GridSynopsis
            self.summary = GridSynopsis(synopsis)
            if self.summary.meta['archive_rows'] != self.contract['archive_rows']:
                raise ValueError('Synopsis archive size mismatch')
            expected = self.contract.get('archive_sha256')
            if expected and self.summary.meta['archive_sha256'] != expected:
                raise ValueError('Synopsis and generated evidence use different archives')
            self.versions['artifacts']['synopsis_metadata_sha256'] = fingerprint(synopsis / 'metadata.json')
        self.versions['archive_sha256'] = (self.summary.meta['archive_sha256'] if self.summary is not None
                                             else self.contract['archive_sha256'])

    def ask(self, query):
        checked_query(query)
        h = self.hybrid.ask(query) if self.hybrid is not None else None
        s = self.summary.ask(query, self.contract) if self.summary is not None else None
        return response(query, self.mode, self.versions, self.contract, h, s)
