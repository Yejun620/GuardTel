"""Analysis (4): frozen grid-first gate on a row-disjoint UNSW archive (pre-registered).

Phase serve: build query-independent synopses with the original builder, compute generated-bank features,
apply the frozen rules and seal decisions -- no archive labels are computed in this phase.
Phase score: compute offline references (engine + independent SQLite cross-check) and score sealed decisions.
"""
from paper_review_cpu_common import *  # noqa: F401,F403
import sys as _sys
import types
import numpy as np

PRE = OUT / 'fresh_split/preregistration.json'
PRE_SHA = 'f1dc9efb40dd6a72e7da1b80483e75d6920cac9abbc1e3d1b85c8ee056844df0'
COH = ROOT / 'runs/paper_followup_2026-12-03/cohorts/reference100k'
ARCHIVE = dict(path='data/processed/nf_unsw_nb15_v2/overnight_100k/selected.csv',
               sha256='106f854f9a3630b311f8151322ce20c0a12b9da4665e38d4567c5ac0c7e6611d', rows=100000)
SEEDS = ('42', '43', '44')
CAL = FIVE / 'calibration/fresh/cpu_new100k_grid.json'
D = OUT / 'fresh_split'


def worker():
    source = ROOT / 'scripts/paper_cpu_extension_worker.py'
    w = types.ModuleType('scripts._review_fresh'); w.__file__ = str(source)
    exec(compile(source.read_text(), str(source), 'exec'), w.__dict__)
    return w


def banks():
    return {s: dict(native=COH / f'retained/seed{s}/bank.npz', tvae=COH / f'tvae/seed{s}/bank.npz',
                    copula=COH / f'copula/seed{s}.npz') for s in SEEDS}


def serve():
    assert sha(PRE) == PRE_SHA, 'pre-registration changed'
    if (D / 'decisions.json').exists():
        return
    from scripts.build_submission_synopses import build_candidates
    from app.submission_stats import ConditionalSynopsis
    from app.conditional_histogram import HistogramSynopsis
    qs = read(QUERIES); w = worker(); p = read(FIVE / 'config/protocol.json')
    syn = D / 'synopses'
    if not (syn / 'selection.json').exists():
        build_candidates(ARCHIVE, syn)   # reads the archive offline to BUILD retained synopses (as in the original study)
    sel = read(syn / 'selection.json')['selected']['65536']
    paths = dict(grid=ROOT / sel['grid']['path'], histogram=ROOT / sel['histogram']['path'])
    summaries = {}
    for base, path in paths.items():
        engine = (HistogramSynopsis if base == 'histogram' else ConditionalSynopsis)(path)
        summaries[base] = [engine.evaluate(q) for q in qs]
    feats = {}
    for s, b in banks().items():
        feats[s] = {}
        for kind, path in b.items():
            values = np.load(path, allow_pickle=False)['values']
            assert values.shape == (100000, 8)
            feats[s][kind] = w.bank_features(values, qs, ARCHIVE['rows'], kind == 'native')
            print('features', s, kind, flush=True)
    frozen = read(CAL)['rules']
    out = {}
    for base in ('grid', 'histogram'):
        rules = {s: frozen[s] for s in SEEDS} if base == 'grid' else \
            {s: {f: dict(chosen=dict(cutoff=None)) for f in ('count', 'sum', 'quantile', 'frequency')} for s in SEEDS}
        out[base] = w.select_arrays(qs, feats, summaries[base], rules, p, base, base == 'grid')
    sens = {}
    for c in frozen:   # each frozen cutoff set applied to every model
        arr = w.select_arrays(qs, feats, summaries['grid'], {s: frozen[c] for s in SEEDS}, p, 'grid', False)
        mi = arr['methods'].tolist().index('grid_calibrated')
        sens[c] = dict(points=arr['points'][:, mi], sources=arr['sources'][:, mi])
    np.savez_compressed(D / 'decisions.npz', **{f'{b}_{k}': v for b, a in out.items() for k, v in a.items()},
                        **{f'sens{c}_{k}': v for c, a in sens.items() for k, v in a.items()})
    write(D / 'summary_features.json', dict(rows=summaries, paths={k: str(v.relative_to(ROOT)) for k, v in paths.items()}))
    write(D / 'decisions.json', dict(sha256=sha(D / 'decisions.npz'), summary_features_sha256=sha(D / 'summary_features.json'),
          preregistration_sha256=PRE_SHA, frozen_rules=str(CAL.relative_to(ROOT)), frozen_rules_sha256=sha(CAL),
          banks={s: {k: [str(v.relative_to(ROOT)), sha(v)] for k, v in b.items()} for s, b in banks().items()},
          query_sha256=sha(QUERIES), label_reads=0, utc=now(), **FLAGS), exclusive=True)


def cp(k, n, alpha=0.05):
    from scipy.stats import beta
    if n == 0:
        return None
    lo = 0.0 if k == 0 else float(beta.ppf(alpha / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - alpha / 2, k + 1, n - k))
    up1 = 1.0 if k == n else float(beta.ppf(1 - alpha, k + 1, n - k))
    return dict(k=k, n=n, rate=k / n, cp95_lower=lo, cp95_upper=hi, one_sided95_upper=up1)


def score():
    seal = read(D / 'decisions.json'); assert sha(D / 'decisions.npz') == seal['sha256'] and sha(PRE) == PRE_SHA
    qs = read(QUERIES)
    lp = D / 'offline_labels.json'
    if not lp.exists():
        from scripts.paper_baselines import source
        from scripts.paper_conditional_run import independent, compare
        from app.submission_stats import ConditionalTable
        frame = source(dict(archive=ARCHIVE)); expected = independent(frame.to_numpy(), qs)
        table = ConditionalTable(frame.to_numpy(), len(frame))
        compare({q['id']: table.evaluate(q) for q in qs}, expected, 'review fresh split')
        write(lp, dict(rows=expected, independent_sql_checked=len(qs), utc=now()), exclusive=True)
    rows = read(lp)['rows']; ta = truth_arrays(qs, rows, PRIMARY_FLOORS)
    summ = read(D / 'summary_features.json')['rows']
    for base, sm in summ.items():   # soundness of retained intervals
        for q, g in zip(qs, sm):
            t = rows[q['id']]
            assert not (g['empty_certified'] and t['support'] != 0)
            if t['point'] is not None and g['interval'] is not None:
                assert g['interval'][0] - 1e-8 <= t['point'] <= g['interval'][1] + 1e-8, 'interval miss'
    a = dict(np.load(D / 'decisions.npz', allow_pickle=False))
    ev = np.asarray([q['split'] == 'evaluation' for q in qs]); pos = ta['support'] > 0
    strata = dict(evaluation_nonempty=ev & pos, all_nonempty=pos)
    res = dict(metrics=[], sensitivity=[], per_seed=[])
    RAW = ('primary_off', 'tvae_off', 'copula_off', 'simple_gate', 'cross_seed_gate')
    for base in ('grid', 'histogram'):
        methods = a[f'{base}_methods'].tolist()
        for mi, m in enumerate(methods):
            pts = a[f'{base}_points'][:, mi]; src = a[f'{base}_sources'][:, mi]
            for sname, idx in strata.items():
                numeric = np.isfinite(pts[:, idx]); wrong = wrong_array(pts, ta, .5)[:, idx]
                added = ((src == 3)[:, idx]) if m not in RAW else np.zeros_like(numeric)
                bad = unsafe_array(pts, ta, .5)[:, idx] & added
                res['metrics'].append(dict(base=base, method=m, stratum=sname, unique_questions=int(idx.sum()),
                    query_seed_pairs=int(numeric.size), numeric_answers=int(numeric.sum()),
                    numeric_coverage=float(numeric.mean()), serious_errors=int(wrong.sum()),
                    numeric_risk=float(wrong.sum() / numeric.sum()) if numeric.any() else None,
                    added=cp(int(bad.sum()), int(added.sum())) if m not in RAW else None))
                if m in ('grid_calibrated', 'grid_both', 'histogram_both'):
                    for si, s in enumerate(SEEDS):
                        res['per_seed'].append(dict(method=m, stratum=sname, seed=s,
                                                    added=cp(int(bad[si].sum()), int(added[si].sum()))))
    for c in ('42', '43', '44', '48', '49'):
        pts = a[f'sens{c}_points']; src = a[f'sens{c}_sources']
        for sname, idx in strata.items():
            for si, s in enumerate(SEEDS):
                added = (src[si] == 3) & idx; bad = unsafe_array(pts[si], ta, .5) & added
                res['sensitivity'].append(dict(cutoff_set=c, model_seed=s, stratum=sname, added=cp(int(bad.sum()), int(added.sum()))))
    res.update(preregistration_sha256=PRE_SHA, decisions_sha256=seal['sha256'], labels_sha256=sha(lp), utc=now(), **FLAGS)
    write(D / 'results.json', res, exclusive=True)
    for r in res['metrics']:
        if r['method'] in ('primary_off', 'grid_summary', 'grid_both', 'grid_calibrated', 'histogram_summary', 'histogram_both'):
            print(r['method'], r['stratum'], '%.2f' % (100 * r['numeric_coverage']), r['serious_errors'],
                  r['numeric_risk'] and '%.2f' % (100 * r['numeric_risk']), r['added'])


if __name__ == '__main__':
    {'serve': serve, 'score': score}[_sys.argv[1]]()
