"""Export descriptive research figures from frozen results; never selects/tunes."""
import hashlib,json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent

def read(path):return json.loads((ROOT/path).read_text())

def save(fig,name):
    fig.savefig(OUT/'figures'/f'{name}.png',dpi=180,bbox_inches='tight')
    fig.savefig(OUT/'figures'/f'{name}.svg',bbox_inches='tight')
    plt.close(fig)


def main():
    paths=['research/runs/final-v1/evaluation.json','research/runs/final-v1/predictions.json','research/runs/final-v1/offline_oracle.json','research/runs/final-v1/plan.json','research/runs/validation-v1/evaluation.json','research/runs/attribution-7/attribution.json']
    data={p:read(p) for p in paths}
    final=data[paths[0]];records=data[paths[1]];oracle=data[paths[2]];plan=data[paths[3]];val=data[paths[4]];attr=data[paths[5]]
    sha=lambda p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
    assert sha(paths[3])==(ROOT/'research/runs/final-v1/plan.sha256').read_text().strip()
    assert final['plan_hash']==sha(paths[3]) and final['prediction_hash']==sha(paths[1])
    assert len(records)==90 and len(oracle['truth'])==1088
    workload=read(plan['workload']);qm={q['id']:q for q in workload};qs=[qm[i] for i in oracle['query_ids']]
    truth=np.array(oracle['truth'])
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    picks=[(32768,16,'generator_only','Generator, 32 KiB'),(32768,16,'discrepancy','Hybrid, 32 KiB'),(32768,0,'discrepancy','Summaries, 32 KiB'),(65536,16,'discrepancy','Hybrid, 64 KiB')]
    colors=['#274c77','#d97706','#16816a','#8b5fbf'];fig,axs=plt.subplots(1,2,figsize=(10,4.5))
    aggregate=[]
    for (cap,width,strategy,label),color in zip(picks,colors):
        result=next(r for r in final['summaries'] if r['cap']==cap and r['id']==f'width{width}-{strategy}')
        seedmetrics=[]
        for seed in (7,17,27):
            draws=[r for r in records if (r['cap'],r['width'],r['strategy'],r['seed'])==(cap,width,strategy,seed)]
            seedmetrics.append([float(np.mean([np.abs(np.array(r['answers'])[np.array([q['aggregate']==agg for q in qs])]-truth[np.array([q['aggregate']==agg for q in qs])]).mean() for r in draws])) for agg in ('count','sum_bytes')])
        sm=np.array(seedmetrics);x=result['max_bytes']/1024
        aggregate.append(dict(label=label,max_bytes=result['max_bytes'],seed_mean_errors=sm.tolist(),final_objective=result['objective']))
        for j,ax in enumerate(axs):
            y=sm[:,j]/(1e6 if j else 1);mean=y.mean()
            ax.errorbar(x,mean,yerr=[[mean-y.min()],[y.max()-mean]],fmt='o',color=color,capsize=4,label=label,ms=7)
    for ax,title in zip(axs,['COUNT: mean absolute error (flows)','SUM(bytes): mean absolute error (MB)']):
        ax.set_xlabel('Maximum complete retained size across seeds (KiB)');ax.set_ylabel(title);ax.grid(alpha=.18)
    axs[1].legend(fontsize=8,loc='center left',bbox_to_anchor=(1.02,.5))
    fig.suptitle('Final accuracy versus retained size — full-coverage methods')
    fig.text(.5,-.03,'Points average three model-seed means; whiskers span their range, not confidence intervals. Same archive.',ha='center',fontsize=8)
    fig.tight_layout();save(fig,'accuracy_storage')
    fig,ax=plt.subplots(figsize=(8,4))
    ids=['width16-generator_only','width16-discrepancy','width0-discrepancy'];x=np.arange(3)
    for offset,rr,label,color in [(-.18,val,'Validation','#8aa4bc'),(.18,final,'Final','#274c77')]:
        values=[next(r['objective'] for r in rr['summaries'] if r['cap']==32768 and r['id']==i) for i in ids]
        bars=ax.bar(x+offset,values,.36,label=label,color=color);ax.bar_label(bars,fmt='%.2f',fontsize=9,padding=3)
    ax.set_xticks(x,['Generator-only','Discrepancy hybrid','Discrepancy summaries']);ax.set_ylabel('Frozen combined objective (lower better)');ax.set_ylim(0,120);ax.legend();ax.set_title('Validation ordering does not persist on the final templates (32 KiB)')
    fig.text(.5,-.02,'Equal aggregate stabilized-relative MAE; floors 1 flow and 1,048,576 bytes. Ratios, not accuracy percentages.',ha='center',fontsize=8)
    fig.tight_layout();save(fig,'validation_final')
    i=next(i for i,q in enumerate(attr['query_order']) if q['protocol']=='TCP' and q['port']==80)
    keys=['oracle','empirical_joint_binned','no_noise_fixed_noisy_structure','noisy_bn_exact','noisy_bn_sample_100k'];labels=['Original clipped records','Binning expectation','No-noise BN expectation','Noisy BN expectation','100k sampled estimate']
    values=[attr['stages'][k][i][1]/1e6 for k in keys]
    fig,ax=plt.subplots(figsize=(8,4));bars=ax.barh(labels,values,color=['#16816a','#8aa4bc','#8aa4bc','#d97706','#274c77']);ax.bar_label(bars,fmt='%.3f MB',padding=3);ax.invert_yaxis();ax.set_xlim(0,125);ax.set_xlabel('SUM(bytes), decimal MB');ax.set_title('Byte distortion appears before neural training: TCP / port 80')
    fig.text(.5,-.02,'One development query and one release seed; specified controls, not additive absolute-error components.',ha='center',fontsize=8)
    fig.tight_layout();save(fig,'stage_distortion')
    manifest=dict(inputs={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths},figure_data=aggregate,final_scoring_changed=False,description='Post-hoc descriptive exports from already scored results; no tuning')
    (OUT/'figure_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Exported three PNG/SVG figures and hashed source manifest')

if __name__=='__main__':main()
