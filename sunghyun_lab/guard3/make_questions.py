"""Step 1a: generate GuardTel-3 questions and split them by template (practice / test).

Data-independent: values come from the team contract's *calibration* grids and listed services,
avoiding the contract's final-pool values. Never reads the sealed final suite.
Output: sunghyun_lab/guard3/questions.json
"""
import hashlib
import itertools
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 20261116
FINAL_POOL_DST = {21, 22, 25, 53, 80, 110, 123, 443, 445, 3389}   # common services
# Revision 1: common services are allowed again (the final FILE is still never read); see RULES.md.
DST = sorted({0, 23, 69, 111, 135, 137, 139, 143, 161, 179, 389, 993, 995, 1433, 1900, 3306, 5060, 5353,
              8080, 8443, 20, 67, 88, 514, 6881, 5190} | FINAL_POOL_DST)
SRC = [20, 67, 80, 123, 137, 1900, 5353, 8080]
GRIDS = {
    'IN_BYTES': [32, 128, 256, 1024, 2048, 8192, 16384, 32768, 131072, 1048576],
    'OUT_BYTES': [32, 128, 256, 1024, 2048, 8192, 32768, 131072, 1048576],
    'IN_PKTS': [1, 4, 16, 64, 128, 256],
    'OUT_PKTS': [2, 8, 32, 64, 128, 256],
}
COLUMNS = ['PROTOCOL', 'L4_DST_PORT', 'L4_SRC_PORT', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS']
AGGS = [({'function': 'count', 'column': None}, 2), ({'function': 'sum', 'column': 'IN_BYTES'}, 1),
        ({'function': 'mean', 'column': 'IN_BYTES'}, 1)]
PER_TEMPLATE = 4
TEMPLATES_PER_COMPLEXITY = {1: 28, 2: 40, 3: 40}


def predicate(col, rng):
    if col == 'PROTOCOL':
        return {'column': col, 'operator': 'eq', 'value': rng.choice([6, 6, 17, 17, 1])}
    if col in ('L4_DST_PORT', 'L4_SRC_PORT'):
        return {'column': col, 'operator': rng.choices(['eq', 'ne'], [0.8, 0.2])[0],
                'value': rng.choice(DST if col == 'L4_DST_PORT' else SRC)}
    return {'column': col, 'operator': rng.choice(['lt', 'ge']), 'value': rng.choice(GRIDS[col])}


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=SEED)
    ap.add_argument('--out', default='questions.json')
    ap.add_argument('--prefix', default='g3')
    a = ap.parse_args()
    seed = a.seed
    rng = random.Random(seed)
    templates = []
    for k, n in TEMPLATES_PER_COMPLEXITY.items():
        sets = list(itertools.combinations(COLUMNS, k))
        rng.shuffle(sets)
        chosen = []
        while len(chosen) < n:
            cols = sets[len(chosen) % len(sets)]
            agg = rng.choices([a for a, _ in AGGS], [w for _, w in AGGS])[0]
            key = (agg['function'], agg['column'], cols)
            if key not in {(t[0]['function'], t[0]['column'], t[1]) for t in chosen} or len(chosen) >= len(sets):
                chosen.append((agg, cols))
        templates += chosen
    # split whole templates: practice / test
    order = list(range(len(templates)))
    random.Random(seed + 1).shuffle(order)
    test_ids = set(order[: len(order) // 2])
    questions, seen = [], set()
    for ti, (agg, cols) in enumerate(templates):
        made = tries = 0
        while made < PER_TEMPLATE and tries < 50:
            tries += 1
            preds = [predicate(c, rng) for c in cols]
            q = {'aggregate': agg, 'predicates': preds}
            key = json.dumps(q, sort_keys=True)
            if key in seen:
                continue
            seen.add(key)
            made += 1
            questions.append({'id': f'{a.prefix}_{len(questions):04d}', 'template': ti,
                              'pile': 'test' if ti in test_ids else 'practice',
                              'complexity': len(cols), **q})
    out = {'seed': seed, 'note': 'Sunghyun GuardTel-3 workload; calibration-grid values only; '
                                 'final suite never read.', 'questions': questions}
    text = json.dumps(out, indent=1)
    (HERE / a.out).write_text(text)
    piles = {p: sum(q['pile'] == p for q in questions) for p in ('practice', 'test')}
    print(len(questions), 'questions', piles, 'templates', len(templates),
          'sha256', hashlib.sha256(text.encode()).hexdigest()[:16])


if __name__ == '__main__':
    main()
