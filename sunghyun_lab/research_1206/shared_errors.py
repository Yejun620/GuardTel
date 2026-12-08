"""OFFLINE aggregate: do generators fail on the same questions? (shared blind spots)
For each pair: P(B seriously wrong | A seriously wrong) and the phi correlation of serious flags,
over questions both answer (contract grading)."""
import json, pickle, sys, math
from itertools import combinations
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import harness as H  # noqa: E402
F = pickle.load(open(H.PRIVATE / 'flags_dev.pkl', 'rb'))
T = json.loads((H.PRIVATE / 'truth.json').read_text())
qs = F['questions']; keys = [q['set'] + ':' + q['id'] for q in qs]
def flags(n):
    out = []
    for i, f in enumerate(F['gens'][n]['flags']):
        out.append(None if f['estimate'] is None else H.serious_contract(f['estimate'], T[keys[i]], qs[i]['ir']))
    return out
names = sys.argv[1:] or list(F['gens'])
S = {n: flags(n) for n in names}
def pair(a, b):
    xs = [(x, y) for x, y in zip(S[a], S[b]) if x is not None and y is not None]
    n = len(xs); n11 = sum(1 for x, y in xs if x and y); n1_ = sum(x for x, _ in xs); n_1 = sum(y for _, y in xs)
    p = n11 / n1_ if n1_ else None
    den = math.sqrt(n1_ * (n - n1_) * n_1 * (n - n_1)) if n else 0
    phi = (n * n11 - n1_ * n_1) / den if den else None
    return {'n': n, 'p_b_wrong_given_a_wrong': p, 'phi': phi}
res = {f'{a}|{b}': pair(a, b) for a, b in combinations(names, 2)}
(H.PRIVATE / 'shared_errors.json').write_text(json.dumps(res, indent=1))
fam = {n: F['gens'][n]['family'] for n in names}
import collections
agg = collections.defaultdict(list)
for k, v in res.items():
    a, b = k.split('|')
    kind = 'same family' if fam[a] == fam[b] else 'different family'
    agg[(fam[a] if fam[a] == fam[b] else 'cross', kind)].append(v['phi'])
for (f, kind), v in sorted(agg.items()):
    v = [x for x in v if x is not None]
    print(f'{f:14s} {kind:17s} pairs {len(v):3d}  mean phi {sum(v)/len(v):.2f}')
