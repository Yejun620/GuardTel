"""Supplementary descriptive metrics/figures from a completed frozen experiment."""
import argparse,hashlib,json,time
from pathlib import Path
import numpy as np
from research.consistency_experiment import load,sha,correct
from research.four_field import answer_cells


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);a=p.parse_args();out=Path(a.run)
    plan,cfg,qs=load(out);construction=json.loads((out/'construction.json').read_text());result={}
    assert sha(out/'construction.json')==(out/'construction.sha256').read_text().strip()
    for role in plan['roles']:
        report=json.loads((out/f'{role}_evaluation.json').read_text());oracle=json.loads((out/f'{role}_offline_oracle.json').read_text())
        assert sha(out/f'{role}_evaluation.json')==(out/f'{role}_evaluation.sha256').read_text().strip()
        truth=np.asarray(oracle['truth']);result[role]={}
        for method in cfg['methods']:
            rows=[r for r in construction['records'] if (r['role'],r['method'])==(role,method)]
            err=abs(np.array([r['predictions'] for r in rows])-truth);stats={}
            for agg,floor in [('count',1),('sum_bytes',1048576)]:
                mask=np.array([q['aggregate']==agg for q in qs]);stats[agg]=dict(median_absolute=float(np.median(err[:,mask])),mean_stabilized_relative=float((err[:,mask]/np.maximum(abs(truth[mask]),floor)).mean()),seed_mae=err[:,mask].mean(1).tolist())
            sizes=[r['retained_bytes'] for r in rows]
            # Standalone serving benchmark reads ONLY one retained summary and public queries.
            r=rows[0];folder=out/role/str(r['seed'])/method
            with np.load(folder/'release.npz') as z:release={k:z[k] for k in z.files}
            assert sha(folder/'release.npz')==r['release_hash']
            assert sum(f.stat().st_size for f in folder.iterdir())==r['retained_bytes']
            with np.load(out/role/str(r['seed'])/'signed.npz') as z:signed={k:z[k] for k in z.files}
            recomputed,_=correct(signed,cfg,method)
            np.testing.assert_allclose(release['counts'],recomputed['counts'],rtol=0,atol=1e-9)
            np.testing.assert_allclose(release['sums'],recomputed['sums'],rtol=0,atol=1e-5)
            times=[]
            for _ in range(3):
                start=time.perf_counter();answers=[answer_cells(release,q) for q in qs];times.append(time.perf_counter()-start)
            np.testing.assert_allclose(answers,r['predictions'],rtol=1e-10,atol=1e-5)
            result[role][method]=dict(aggregates=stats,min_bytes=min(sizes),max_bytes=max(sizes),fits_caps_all_seeds={str(c):max(sizes)<=c for c in cfg['storage_caps']},representative_seed=r['seed'],retained_only_batch_seconds=times,query_batch_size=len(qs))
    (out/'supplementary.json').write_text(json.dumps(result,indent=2))
    figdir=Path('research/report/consistency_figures');figdir.mkdir(exist_ok=True)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    final=json.loads((out/'test_evaluation.json').read_text());methods=cfg['methods'];labels=['Raw clamp','N simplex +\nglobal sum bounds','N simplex +\nbin sum bounds','Joint weighted\nprojection'];colors=['#7a8794','#d48b2b','#16816a','#376a9f']
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    fig,axs=plt.subplots(1,2,figsize=(11,4.6))
    for ax,agg,title,scale in zip(axs,['count','sum_bytes'],['COUNT mean absolute error (flows)','SUM mean absolute error (MB)'],[1,1e6]):
        values=[next(r for r in final['summaries'] if r['method']==m)['metrics'][agg]['all']['mae']/scale for m in methods]
        bars=ax.bar(range(4),values,color=colors)
        for i,m in enumerate(methods):ax.scatter([i]*5,np.array(result['test'][m]['aggregates'][agg]['seed_mae'])/scale,c='black',s=12,alpha=.55)
        ax.set_xticks(range(4),labels,fontsize=8);ax.set_ylabel(title);ax.set_yscale('log');ax.bar_label(bars,fmt='%.2f',padding=4,fontsize=9);ax.set_ylim(bottom=min(values)*.6,top=max(values)*2)
    fig.suptitle('Fresh week-4 test: consistency postprocessing of the same signed releases')
    fig.text(.5,-.02,'Bars average 5 release seeds; points are seed means. Log y axes. Sequential method selected on week 3.',ha='center',fontsize=9)
    fig.tight_layout()
    for suffix in ('png','svg'):fig.savefig(figdir/f'test_errors.{suffix}',dpi=180,bbox_inches='tight')
    plt.close(fig)
    manifest={str(out/f):sha(out/f) for f in ('plan.json','construction.json','validation_evaluation.json','test_evaluation.json','supplementary.json')}
    (figdir/'source_manifest.json').write_text(json.dumps(manifest,indent=2))
    print('Supplementary metrics, cap checks, retained-only reload/timings and PNG/SVG figure complete')
    for method,r in result['test'].items():print(method,r['aggregates'],'bytes',r['min_bytes'],r['max_bytes'],'query batch seconds',r['retained_only_batch_seconds'])

if __name__=='__main__':main()
