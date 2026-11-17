"""Steps 3-5 for GuardTel-3.

  python sunghyun_lab/guard3/run.py signals   # serving-side: model batches + summary (no raw, no truth)
  python sunghyun_lab/guard3/run.py tune      # practice pile only -> runs/guard3/frozen.json
  python sunghyun_lab/guard3/run.py test      # grades the test pile ONCE (refuses a second run)
"""
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / 'src'):
    sys.path.insert(0, str(p))
OUT = ROOT / 'runs/guard3'
QUESTIONS = ROOT / 'sunghyun_lab/guard3/questions.json'
LAMBDAS = [0.0, 0.5, 1.0, 2.0]
TARGET = 0.70
FLOOR = {'count': 10.0, 'sum': 49368.737, 'mean': 10.0}


def questions(pile=None):
    qs = json.loads(QUESTIONS.read_text())['questions']
    return [q for q in qs if pile is None or q['pile'] == pile]


# ----------------------------------------------------------------------------- serving side
def collect_signals():
    from studio.engine import Studio
    from studio.guard3 import Summary, signals
    studio, summ = Studio(), Summary(OUT / 'summary_table.json')
    t0, out = time.perf_counter(), {}
    lat = []
    for q in questions():
        t = time.perf_counter()
        s = signals(studio, summ, q)
        lat.append(time.perf_counter() - t)
        out[q['id']] = {k: (None if isinstance(v, float) and math.isinf(v) and k != 'anchor_gap' else v)
                        for k, v in s.items()}
    lat.sort()
    meta = {'seconds': time.perf_counter() - t0, 'latency_p50': lat[len(lat) // 2],
            'latency_p95': lat[int(len(lat) * 0.95)], 'batches': 5, 'rows_per_batch': 4000}
    (OUT / 'signals.json').write_text(json.dumps({'meta': meta, 'signals': out}, default=str))
    print('signals for', len(out), 'questions', json.dumps(meta))


# ----------------------------------------------------------------------------- offline grading
def serious(shown, truth, f, support):
    if truth is None:                       # MEAN with no real flows
        return shown is not None
    if shown is None:
        return True
    return abs(shown - truth) > max(0.5 * abs(shown), FLOOR[f])


def load_all(pile):
    sig = json.loads((OUT / 'signals.json').read_text())['signals']
    tr = json.loads((OUT / 'truth.json').read_text())['answers']
    rows = []
    for q in questions(pile):
        s = dict(sig[q['id']])
        s['anchor_gap'] = float(s['anchor_gap']) if s['anchor_gap'] is not None else math.inf
        s['spread'] = math.inf if s['spread'] is None else s['spread']
        rows.append((q, s, tr[q['id']]))
    return rows


def policy(name, params):
    from studio.guard3 import decide, risk

    def run(sig):
        if name == 'answer_all':
            return ('ABSTAIN', None) if sig['undefined'] else ('ANSWER', sig['estimate'])
        if name == 'summary_only':
            return ('SUMMARY', sig['summary_answer']) if sig['fits'] and sig['summary_answer'] is not None \
                else ('ABSTAIN', None)
        if name in ('spread_only', 'two_way'):
            if sig['undefined']:
                return ('ABSTAIN', None)
            lam = 0.0 if name == 'spread_only' else params['lambda']
            return ('ANSWER', sig['estimate']) if risk(sig, lam) <= params['threshold'] else ('ABSTAIN', None)
        d = decide(sig, params)
        return (d['decision'], d['answer'])
    return run


def score(rows, run):
    res = {'n': len(rows), 'shown': 0, 'serious': 0, 'by': {'ANSWER': [0, 0], 'SUMMARY': [0, 0], 'ABSTAIN': [0, 0]},
           'phantom': 0, 'missed': 0, 'stable_bias_total': 0, 'stable_bias_caught': 0}
    for q, s, t in rows:
        f = q['aggregate']['function']
        decision, shown = run(s)
        bad_model = (not s['undefined']) and serious(s['estimate'], t['truth'], f, t['support'])
        stable = bad_model and s['spread'] <= 0.25
        res['stable_bias_total'] += stable
        res['by'][decision][0] += 1
        if decision == 'ABSTAIN':
            res['stable_bias_caught'] += stable
            continue
        bad = serious(shown, t['truth'], f, t['support'])
        res['shown'] += 1
        res['serious'] += bad
        res['by'][decision][1] += bad
        if decision == 'SUMMARY' and stable and not bad:
            res['stable_bias_caught'] += 1
        if f != 'mean':
            res['phantom'] += (t['truth'] == 0 and (shown or 0) >= 1)
            res['missed'] += (t['support'] >= 10 and (shown or 0) < 1)
    res['coverage'] = res['shown'] / res['n']
    res['serious_rate'] = res['serious'] / res['shown'] if res['shown'] else None
    return res


def fit_threshold(rows, name, lam):
    """Smallest-risk-first threshold so that shown/total is closest to TARGET (practice only)."""
    from studio.guard3 import risk
    cands = sorted({risk(s, lam) for _, s, _ in rows if not s['undefined'] and math.isfinite(risk(s, lam))})
    best = None
    for t in cands + [math.inf]:
        r = score(rows, policy(name, {'lambda': lam, 'threshold': t}))
        d = abs(r['coverage'] - TARGET)
        if best is None or d < best[0] - 1e-9:
            best = (d, t, r)
    return best[1], best[2]


def tune():
    rows = load_all('practice')
    out = {'target_coverage': TARGET, 'pile': 'practice', 'candidates': {}}
    t, r = fit_threshold(rows, 'spread_only', 0.0)
    out['spread_only'] = {'lambda': 0.0, 'threshold': t, 'practice': r}
    best = None
    for lam in LAMBDAS:
        t, r = fit_threshold(rows, 'three_way', lam)
        out['candidates'][str(lam)] = {'threshold': t, 'practice': r}
        if best is None or (r['serious_rate'] or 1) < best[2]['serious_rate'] - 1e-9:
            best = (lam, t, r)
    out['three_way'] = {'lambda': best[0], 'threshold': best[1], 'practice': best[2]}
    t2, r2 = fit_threshold(rows, 'two_way', best[0])
    out['two_way'] = {'lambda': best[0], 'threshold': t2, 'practice': r2}
    out['frozen_at'] = time.strftime('%Y-%m-%d %H:%M:%S')
    (OUT / 'frozen.json').write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({k: (v['lambda'], v['threshold'], round(v['practice']['coverage'], 3),
                          round(v['practice']['serious_rate'] or 0, 3))
                      for k, v in out.items() if isinstance(v, dict) and 'lambda' in v}, default=str))


def test():
    marker = OUT / 'test_graded.json'
    shipped = ROOT / 'sunghyun_lab/guard3/artifacts/test_graded.json'
    if marker.exists() or shipped.exists():
        raise SystemExit('The test pile was already graded once; refusing a second run.')
    fz = json.loads((OUT / 'frozen.json').read_text())
    rows = load_all('test')
    res = {'answer_all': score(rows, policy('answer_all', {})),
           'spread_only': score(rows, policy('spread_only', fz['spread_only'])),
           'summary_only': score(rows, policy('summary_only', {})),
           'two_way': score(rows, policy('two_way', fz['two_way'])),
           'three_way': score(rows, policy('three_way', fz['three_way']))}
    res['_frozen'] = {k: fz[k] for k in ('spread_only', 'two_way', 'three_way')}
    marker.write_text(json.dumps(res, indent=1, default=str))
    for k, r in res.items():
        if k.startswith('_'):
            continue
        print(f"{k:13s} cover {r['coverage']:.3f} serious {r['serious_rate'] or 0:.3f} "
              f"phantom {r['phantom']} missed {r['missed']} stable {r['stable_bias_caught']}/{r['stable_bias_total']} "
              f"by {r['by']}")


if __name__ == '__main__':
    {'signals': collect_signals, 'tune': tune, 'test': test}[sys.argv[1]]()
