"""Analysis (3b): re-certify retained synopsis intervals at stricter tolerances (serving-side, label-free),
then score them. Complements the re-scoring of sealed answers; intervals come from the sealed synopsis features."""
from paper_review_cpu_common import *  # noqa: F401,F403
import numpy as np
from app.submission_stats import certified_point
from paper_review_cpu_rescore import RHOS, FLOORSETS


def main():
    qs = read(QUERIES); ev = np.asarray([q['split'] == 'evaluation' for q in qs]); rows = []
    for dataset in DATASETS:
        labels = read(label_path(dataset))['rows']
        for base in BASES:
            feats = read(FIVE / f'synopsis_features/fresh/{dataset}_{base}.json')['rows']
            for fname, floors in FLOORSETS.items():
                ta = truth_arrays(qs, labels, floors); nonempty = ev & (ta['support'] > 0)
                for rho in RHOS:
                    pts = np.full(len(qs), np.nan)
                    for i, (q, g) in enumerate(zip(qs, feats)):
                        if not nonempty[i] or not g['certified'] or g['interval'] is None:
                            continue
                        lo, hi = g['interval']
                        x = certified_point(max(lo, 0.0), hi, rho, floors[q['family']])
                        if x is not None:
                            pts[i] = x
                    wrong = wrong_array(pts, ta, rho)
                    n = int(nonempty.sum()); a = int(np.isfinite(pts[nonempty]).sum())
                    rows.append(dict(dataset=dataset, base=base, floors=fname, rho=rho, nonempty_questions=n,
                                     certified=a, coverage=a / n, serious_errors=int(wrong[nonempty].sum())))
    write(OUT / 'rescore/recertify.json', dict(rows=rows, note='Coverage per unique nonempty evaluation question '
          '(synopses are seed-independent). Intervals are the sealed retained-bound intervals; certification '
          'uses app.submission_stats.certified_point; labels used only for scoring afterwards.', utc=now(), **FLAGS))
    for r in rows:
        if r['floors'] != 'zero':
            print(r['dataset'], r['base'], r['floors'], r['rho'], '%.2f' % (100 * r['coverage']), r['serious_errors'])


if __name__ == '__main__':
    main()
