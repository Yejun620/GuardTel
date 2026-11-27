#!/usr/bin/env python3
"""Development-only paired replay, support diagnosis and 20k/100k tail checks."""
import copy
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'src'))
from scripts.check_team_integration import CHILD, serving, summarize
from scripts.audit_team_query_history import identity
from studio.guard3 import Summary, _box_test, fits


def run_variant(queries, version):
    # Reuse the boundary-audited child; no oracle or original data in this process.
    from scripts import check_team_integration as checks
    original = checks.CHILD
    checks.CHILD = CHILD.replace('from app.team_hybrid import TeamHybrid',
        'from app.team_hybrid_v2 import TeamHybridV2 as TeamHybrid').replace(
        "service = TeamHybrid(Path(payload['runtime']))",
        f"service = TeamHybrid(Path(payload['runtime']), require_precision={version == 'precision'})")
    try:
        result = serving(queries, ROOT / 'runs/team_integration_2026-11-21', True)
        assert not result['forbidden_attempts'] and not result['offline_modules_imported']
        return result['results']
    finally:
        checks.CHILD = original


def main():
    from guardtel.contract import load_contract
    from guardtel.query import validate
    contract = load_contract(require_frozen=True)
    out = ROOT / 'runs/team_followup_2026-11-21'
    old = json.loads((ROOT / 'runs/team_integration_2026-11-21/development_calibration_predictions.json').read_text())
    cal = old[8:]
    unsupported = Counter()
    for row in cal:
        for predicate in row['query'].get('predicates', []):
            if _box_test(predicate) is None:
                unsupported[predicate['column'] + ':' + predicate['operator']] += 1
    supported = [r for r in cal if r['summary_estimate'] is not None]
    operator_raw = json.loads((ROOT / 'sunghyun_lab/guard3/questions_ops.json').read_text())['questions']
    operator, skipped, seen = [], Counter(), set()
    for q in operator_raw:
        if q['aggregate']['function'] not in ('count', 'sum'):
            skipped['aggregate'] += 1
            continue
        try:
            validate(q)
        except ValueError:
            skipped['query_grammar'] += 1
            continue
        if identity(q) not in seen:
            seen.add(identity(q))
            operator.append(q)
    # This entire operator source is historical development replay, including old "test" piles.
    baseline_ops = serving(operator, ROOT / 'runs/team_integration_2026-11-21', True)['results']
    queries = [r['query'] for r in cal] + operator
    variants = {name: run_variant(queries, name) for name in ('tail_only', 'precision')}
    # Only this offline parent imports the oracle, after all serving decisions are fixed.
    from guardtel.oracle import truths
    labels = truths(queries, contract)
    report = dict(scope='Development replay; no final validation or policy retuning',
        privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False,
        final_queries_executed=0, unsupported_predicate_occurrences=dict(unsupported),
        summary_supported=len(supported), summary_unsupported=len(cal)-len(supported),
        supported_already_accepted_by_g2=sum(r['g2_decision']=='ANSWER' for r in supported),
        operator_queries=len(operator), operator_exclusions=dict(skipped),
        calibration_baseline=summarize(cal, labels, contract),
        operator_baseline=summarize(baseline_ops, labels, contract), variants={})
    for name, rows in variants.items():
        report['variants'][name] = dict(calibration=summarize(rows[:len(cal)], labels, contract),
            operator_replay=summarize(rows[len(cal):], labels, contract),
            boundary_queries=len(rows), forbidden_attempts=[])
    # Clipping and full-target noise diagnostics, with identical box noise.
    from app.summary_tail import TailSummary
    from guardtel.executor import ColumnarTable
    demo = json.loads((ROOT / 'app/team_demo_queries.json').read_text())['queries']
    scale_results = {}
    for scale, data, base_path in (
        ('20k', 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv', 'sunghyun_lab/guard3/artifacts/summary_table.json'),
        ('100k', 'data/processed/nf_unsw_nb15_v2/overnight_100k/selected.csv', 'runs/team_scale100k_2026-11-21/summary_table.json')):
        table = ColumnarTable.from_csv(ROOT / data)
        base, tail = Summary(ROOT / base_path), TailSummary(out / f'summary_tail_{scale}.json')
        rows = []
        for q in demo:
            raw = table.execute(q, table.rows)['estimate']
            b, sd = base.answer(q, True)
            t, _ = tail.answer(q, True)
            rows.append(dict(query_id=q['id'], truth=raw, clipped_estimate=b, tail_estimate=t,
                clipped_relative_error=abs(b-raw)/abs(raw) if raw else None,
                tail_relative_error=abs(t-raw)/abs(raw) if raw else None, noise_sd=sd))
        scale_results[scale] = dict(queries=rows, base_bytes=(ROOT / base_path).stat().st_size,
            corrected_bytes=(out / f'summary_tail_{scale}.json').stat().st_size,
            exact_tail_is_nonprivate=True)
    report['summary_scales'] = scale_results
    pinned = ['app/team_hybrid_v2.py', 'app/summary_tail.py', 'scripts/build_team_tail_summary.py',
              'scripts/analyze_team_followup.py']
    report['source_sha256'] = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in pinned}
    (out / 'diagnostics.json').write_text(json.dumps(report, indent=2) + '\n')
    (out / 'variant_predictions.json').write_text(json.dumps(variants, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
