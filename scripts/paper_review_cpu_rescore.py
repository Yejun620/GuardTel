"""Analysis (3): re-score the SAME sealed fresh-workload evaluation answers at stricter tolerances.

Inputs: sealed serving decisions (npz + seal), registered questions, existing offline references.
No query execution, no model use, no new decisions. Legacy final_queries.json is never opened.
"""
from paper_review_cpu_common import *  # noqa: F401,F403
import numpy as np

RHOS = (0.5, 0.25, 0.10, 0.05)
FLOORSETS = dict(primary=PRIMARY_FLOORS, strict=STRICT_FLOORS, zero=dict(count=0, sum=0, quantile=0, frequency=0))
RAW = ('primary_off', 'tvae_off', 'copula_off', 'simple_gate', 'cross_seed_gate')


def main():
    qs = read(QUERIES); assert sha(QUERIES) == 'dc738a32961fc88aa732d345002110b2734968b6763de82c44ef21206a6f9699'
    families = np.asarray([q['family'] for q in qs]); ev = np.asarray([q['split'] == 'evaluation' for q in qs])
    rows, checks, sources = [], [], {str(QUERIES.relative_to(ROOT)): sha(QUERIES)}
    for dataset in DATASETS:
        lp = label_path(dataset); labels = read(lp)['rows']; sources[str(lp.relative_to(ROOT))] = sha(lp)
        for base in BASES:
            npz = FIVE / f'serving/fresh/cpu_{dataset}_{base}.npz'; seal = read(npz.with_suffix('.json'))
            assert sha(npz) == seal['sha256'] and seal['query_sha256'] == sha(QUERIES)
            saved_path = FIVE / f'evaluation/fresh/cpu_{dataset}_{base}.json'; saved = read(saved_path)
            assert saved['decision_seal_sha256'] == sha(npz.with_suffix('.json'))
            sources[str(npz.relative_to(ROOT))] = sha(npz); sources[str(saved_path.relative_to(ROOT))] = sha(saved_path)
            with np.load(npz, allow_pickle=False) as a:
                points, status, src, methods = a['points'], a['status'], a['sources'], a['methods'].tolist()
            for fname, floors in FLOORSETS.items():
                ta = truth_arrays(qs, labels, floors)
                nonempty = ev & (ta['support'] > 0)
                for mi, method in enumerate(methods):
                    p = points[:, mi][:, nonempty]; numeric = np.isfinite(p)
                    added = ((src[:, mi] == 3) & nonempty[None, :])[:, nonempty] if method not in RAW else np.zeros_like(numeric)
                    for rho in RHOS:
                        wrong = wrong_array(points[:, mi], ta, rho)[:, nonempty]
                        unsafe_added = unsafe_array(points[:, mi], ta, rho)[:, nonempty] & added
                        nd = int((numeric & np.isfinite(ta['point'][nonempty])[None, :]).sum())
                        fam = {f: dict(answers=int(numeric[:, families[nonempty] == f].sum()),
                                       serious=int(wrong[:, families[nonempty] == f].sum()))
                               for f in ('count', 'sum', 'quantile', 'frequency')}
                        row = dict(dataset=dataset, base=base, method=method, floors=fname, rho=rho,
                                   query_seed_pairs=int(p.size), unique_questions=int(nonempty.sum()),
                                   numeric_answers=int(numeric.sum()), numeric_coverage=float(numeric.mean()),
                                   serious_errors=int(wrong.sum()), numeric_risk=int(wrong.sum()) / nd if nd else None,
                                   model_added_answers=int(added.sum()), model_added_unsafe=int(unsafe_added.sum()),
                                   model_added_risk=int(unsafe_added.sum()) / int(added.sum()) if added.any() else None,
                                   per_family=fam)
                        rows.append(row)
                        if fname == 'primary' and rho == 0.5:
                            ref = next(r for r in saved['rows'] if r['method'] == method and r['stratum'] == 'nonempty')
                            ok = (ref['numeric_answers'], ref['serious_errors'], ref['model_added_answers'], ref['model_added_unsafe']) == \
                                 (row['numeric_answers'], row['serious_errors'], row['model_added_answers'], row['model_added_unsafe'])
                            checks.append(dict(dataset=dataset, base=base, method=method, reproduces_sealed_evaluation=ok))
                            assert ok, (dataset, base, method, ref, row)
    write(OUT / 'rescore/rescore_all.json', dict(rows=rows, reproduction_checks=checks, sources=sources,
        question_set='Public-broad fresh workload, evaluation split (864 questions/archive; nonempty subset), '
                     'configs/paper_cic_five_seed_2026-12-08_v2/queries.json. Already scored once at rho=0.5; '
                     'contract_v1 final_queries.json not used.',
        rhos=RHOS, floorsets=FLOORSETS, new_query_executions=0, new_decisions=0, utc=now(), **FLAGS))
    print('rows', len(rows), 'checks', len(checks), 'all_ok', all(c['reproduces_sealed_evaluation'] for c in checks))


if __name__ == '__main__':
    main()
