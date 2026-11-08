"""P4-6: pick the demo queries by fixed rules (runbook §6.3), before P5. OFFLINE (reads calibration truths).

Writes app/demo_queries.json (serving-safe: queries + expected decisions, no truth) and
runs/p4/demo_truth.json (offline only: truths for the evaluator view). Final suite not read.
Rules:
  D1 development query `tcp` (common query)
  D2 gate-ANSWERed calibration COUNT with the largest synthetic support
  D3 gate-ABSTAINed calibration query with true support 1-99 that would be serious, lowest id
  D4 calibration query with an out-of-vocabulary eq port, lowest id
  D5 gate-ANSWERed, serious, d_seed <= 0.25 ("stable but wrong"), lowest id
"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import app  # noqa: E402,F401  (sets sys.path for guardtel)
from guardtel.contract import load_contract  # noqa: E402
from guardtel.gate import decide  # noqa: E402
from guardtel.metrics import serious  # noqa: E402
from guardtel.offline import calibration_truths  # noqa: E402
from guardtel.oracle import truths as oracle_truths  # noqa: E402
from guardtel.serving import ServingContext  # noqa: E402
from app.query_dsl import render  # noqa: E402

TITLES = {'D1': 'Common query (development: all TCP flows)',
          'D2': 'Highest-support answered query',
          'D3': 'Rare and risky: the gate abstains',
          'D4': 'Port the model can never emit',
          'D5': 'Honest limitation: stable but wrong, still answered'}


def main():
    contract = load_contract(require_frozen=True)
    gate = json.loads((ROOT / 'configs/release/gate_v1.json').read_text())
    ctx = ServingContext(contract)
    cal = json.loads((ROOT / contract['suites']['calibration']['path']).read_text())['queries']
    dev = {q['id']: q for q in json.loads((ROOT / contract['suites']['development']['path']).read_text())['queries']}
    truths = calibration_truths(contract)
    rows = []
    for q in cal:
        s = ctx.describe(q)
        d = decide(gate['params'], gate['threshold'], s)
        t = truths[q['id']]
        rows.append({'q': q, 's': s, 'd': d['decision'], 't': t,
                     'serious': serious(s['estimate'], t['truth'], q, contract)})
    by_id = lambda xs: sorted(xs, key=lambda r: r['q']['id'])[0]  # noqa: E731
    picks = {
        'D2': max((r for r in rows if r['d'] == 'ANSWER' and r['q']['aggregate']['function'] == 'count'),
                  key=lambda r: (r['s']['support'], r['q']['id'])),
        'D3': by_id([r for r in rows if r['d'] == 'ABSTAIN' and 1 <= r['t']['true_support'] <= 99 and r['serious']]),
        'D4': by_id([r for r in rows if r['s']['features'][10] == 1.0]),
        'D5': by_id([r for r in rows if r['d'] == 'ANSWER' and r['serious'] and r['s']['d_seed'] <= 0.25]),
    }
    tcp = dev['tcp']
    s = ctx.describe(tcp)
    out, truth_out = [], {}
    d1 = {'key': 'D1', 'title': TITLES['D1'], 'source_id': 'tcp', 'query': render(tcp),
          'expected_decision': decide(gate['params'], gate['threshold'], s)['decision']}
    out.append(d1)
    truth_out['D1'] = {'truth': oracle_truths([tcp], contract)['tcp']['truth'], 'estimate': s['estimate']}
    for key in ('D2', 'D3', 'D4', 'D5'):
        r = picks[key]
        out.append({'key': key, 'title': TITLES[key], 'source_id': r['q']['id'], 'query': render(r['q']),
                    'expected_decision': r['d']})
        truth_out[key] = {'truth': r['t']['truth'], 'true_support': r['t']['true_support'],
                          'estimate': r['s']['estimate'], 'serious': r['serious']}
    doc = {'frozen_before_p5': True, 'rules': __doc__.split('Rules:')[1].strip(),
           'release_commit': json.loads((ROOT / 'configs/release/release_v1.json').read_text())['git_commit'],
           'queries': out}
    (ROOT / 'app/demo_queries.json').write_text(json.dumps(doc, indent=2) + '\n')
    (ROOT / 'runs/p4').mkdir(parents=True, exist_ok=True)
    (ROOT / 'runs/p4/demo_truth.json').write_text(json.dumps({'serving_use_permitted': False, 'demo': truth_out}, indent=2) + '\n')
    for item in out:
        print(item['key'], item['expected_decision'], '|', item['query'], '|', truth_out[item['key']])


if __name__ == '__main__':
    main()
