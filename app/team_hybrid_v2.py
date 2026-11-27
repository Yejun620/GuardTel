"""New development ablation; preserves frozen G2 and baseline hybrid code.

Two additions: non-private tail correction and an optional summary-noise check.
No correctness label or original record is available to this serving module.
"""
import math
from pathlib import Path
import time

from app.team_hybrid import DEFAULT_RUNTIME, TeamHybrid
from app.summary_tail import TailSummary
from studio.guard3 import direct_disagreement, fits, tolerance

ROOT = Path(__file__).resolve().parents[1]


def route(base, summary_answer, summary_sd, supported, require_precision=True):
    function = base['query']['aggregate']['function']
    supported = bool(supported and summary_answer is not None and summary_sd is not None
                     and math.isfinite(summary_answer) and math.isfinite(summary_sd) and summary_sd >= 0)
    precise = bool(supported and 2 * summary_sd <= tolerance(summary_answer, function))
    available = supported and (precise or not require_precision)
    conflict = direct_disagreement(dict(fits=supported, estimate=base['model_estimate'],
        summary_answer=summary_answer, summary_sd=summary_sd, function=function))
    if conflict:
        decision, answer = ('SUMMARY', summary_answer) if available else ('ABSTAIN', None)
        reason = 'Model-summary conflict; use summary only if its noise check passes'
    elif base['g2_decision'] == 'ANSWER':
        decision, answer, reason = 'ANSWER', base['model_estimate'], 'Frozen G2 accepted the model'
    elif available:
        decision, answer, reason = 'SUMMARY', summary_answer, 'G2 abstained; supported summary passed'
    else:
        decision, answer, reason = 'ABSTAIN', None, 'No accepted model or precise supported summary'
    return dict(decision=decision, estimate=answer, source={'ANSWER': 'model_pools',
        'SUMMARY': 'nonprivate_tail_summary', 'ABSTAIN': None}[decision], reason=reason,
        summary_estimate=summary_answer, summary_sd=summary_sd, summary_precise=precise,
        summary_supported=supported, summary_conflict=conflict)


class TeamHybridV2(TeamHybrid):
    def __init__(self, runtime=DEFAULT_RUNTIME, summary=None, require_precision=True):
        super().__init__(runtime)
        path = summary or ROOT / 'runs/team_followup_2026-11-21/summary_tail_20k.json'
        self.corrected = TailSummary(path)
        if self.corrected.meta['archive_rows'] != self.archive_rows:
            raise ValueError('Summary archive size mismatch')
        if self.corrected.meta['archive_sha256'] != self.contract['archive']['sha256']:
            raise ValueError('Summary archive provenance mismatch')
        self.require_precision = require_precision

    def ask(self, query):
        started = time.perf_counter()
        base = super().ask(query)
        supported = fits(query)
        answer, sd = self.corrected.answer(query, True) if supported else (None, None)
        return {**base, **route(base, answer, sd, supported, self.require_precision),
            'elapsed_ms': 1000 * (time.perf_counter() - started),
            'policy_version': 'team-tail-hybrid-v2' if self.require_precision else 'team-tail-hybrid-v2-no-noise-check',
            'privacy_guarantee_claimed': False, 'paper_numerical_reproduction_claimed': False}
