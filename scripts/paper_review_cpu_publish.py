"""Publish compact summaries (no raw data, weights or per-question labels) and the storage figure."""
from paper_review_cpu_common import *  # noqa: F401,F403
import shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

COL = dict(summary_only='#257de0', model_only_PrvTel='#f47230', model_only_TVAE='#00b894',
           model_only_Copula='#f2a600', guardtel_summary_then_both='#6a4ce2')
NAMES = dict(summary_only='Summary only', model_only_PrvTel='PrvTel table only', model_only_TVAE='TVAE table only',
             model_only_Copula='Copula table only', guardtel_summary_then_both='Summary + both-check model')
MARK = dict(summary_only='o', model_only_PrvTel='s', model_only_TVAE='^', model_only_Copula='D', guardtel_summary_then_both='v')


def storage_figure(r):
    fig, ax = plt.subplots(2, 3, figsize=(10, 5.2), sharex=True)
    for j, ds in enumerate(DATASETS):
        for kind in COL:
            pts = [p for p in r['points'] if p['dataset'] == ds and p['kind'] == kind]
            x = np.array([p['bytes'] / 1024 for p in pts])
            ax[0, j].scatter(x, [100 * p['evaluation']['coverage'] for p in pts], s=6, color=COL[kind], alpha=.25, lw=0)
            ax[1, j].scatter(x, [100 * (p['evaluation']['risk'] or 0) for p in pts], s=6, color=COL[kind], alpha=.25, lw=0)
            caps = [c for c in r['caps'] if c['dataset'] == ds and c['kind'] == kind and c['available']]
            cx = [c['cap_kib'] for c in caps]
            ax[0, j].plot(cx, [100 * c['evaluation']['coverage'] for c in caps], color=COL[kind], marker=MARK[kind], ms=4, lw=1.5, label=NAMES[kind])
            ax[1, j].plot(cx, [100 * (c['evaluation']['risk'] or 0) for c in caps], color=COL[kind], marker=MARK[kind], ms=4, lw=1.5)
        ax[0, j].set_title(LABEL[ds], fontsize=10)
        ax[1, j].set_xscale('log', base=2); ax[1, j].set_xlabel('Retained-byte cap (KiB)')
        for a in ax[:, j]:
            a.grid(alpha=.25, lw=.5); a.tick_params(labelsize=8)
            for s in ('top', 'right'): a.spines[s].set_visible(False)
        ax[0, j].set_ylim(0, 102); ax[1, j].set_ylim(0, 70)
    ax[0, 0].set_ylabel('Numeric coverage (%)'); ax[1, 0].set_ylabel('Shown-answer serious-error risk (%)')
    ax[0, 0].legend(fontsize=7, frameon=False, loc='lower right')
    fig.suptitle('Equal-storage comparison on nonempty evaluation questions (rho=0.5). Lines: per-cap pick chosen on calibration split; dots: all configurations', fontsize=8)
    fig.tight_layout()
    for ext in ('png', 'pdf'):
        fig.savefig(PUB / f'storage_curves.{ext}', dpi=200)


def main():
    PUB.mkdir(parents=True, exist_ok=True)
    rescore = read(OUT / 'rescore/rescore_all.json'); recert = read(OUT / 'rescore/recertify.json')
    storage = read(OUT / 'storage/storage_results.json'); fresh = read(OUT / 'fresh_split/results.json')
    write(PUB / 'rescore_summary.json', dict(rows=[{k: v for k, v in r.items()} for r in rescore['rows']],
          reproduction_checks=rescore['reproduction_checks'], question_set=rescore['question_set'], sources=rescore['sources'], **FLAGS))
    write(PUB / 'recertify_summary.json', recert)
    write(PUB / 'storage_summary.json', dict(caps=storage['caps'], points=storage['points'], checks=storage['checks'],
          selection_rule=storage['selection_rule'], bytes_accounting=storage['bytes_accounting'], **FLAGS))
    write(PUB / 'fresh_split_results.json', fresh)
    for f in ('preregistration.json', 'preregistration.json.sha256'):
        shutil.copyfile(OUT / 'fresh_split' / f, PUB / f)
    storage_figure(storage)
    print('published', sorted(p.name for p in PUB.iterdir()))


if __name__ == '__main__':
    main()
