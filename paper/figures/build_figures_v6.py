"""Standalone compact Draft6 scientific figures from bundled aggregates only."""
import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import numpy as np

PAPER=Path(__file__).resolve().parents[1];OUT=PAPER/'figures'
spec=importlib.util.spec_from_file_location('draft6_geometry',OUT/'build_figures_v5.py')
G=importlib.util.module_from_spec(spec);spec.loader.exec_module(G);G.OUT=OUT;G.PAPER=PAPER
plt=G.plt
DATA=json.loads((PAPER/'results/draft6_evidence.json').read_text()) if (PAPER/'results/draft6_evidence.json').exists() else None
ROWS=[]
CORPORA=[('new100k','(a) UNSW'),('ton100k','(b) ToN-IoT'),('cic100k','(c) CIC-IDS2018')]


def m(dataset,method):return DATA['metrics']['fresh']['cpu_'+dataset][method]['nonempty']
def record(fig,dataset,method,field,value):
    ROWS.append(dict(figure=fig,dataset=dataset,method=method,pointer=f'/metrics/fresh/cpu_{dataset}/{method}/nonempty/{field}',value=value))


def coverage():
    methods=[('primary_off','PrvTel'),('tvae_off','TVAE'),('copula_off','Copula'),('grid_summary','Grid certificate'),
        ('grid_both','Grid + checks'),('histogram_summary','Small histogram'),
        ('large_histogram_summary','Large histogram'),('large_histogram_both','Large hist. + checks')]
    fig=plt.figure(figsize=(7.16,2.85))
    for j,(dataset,title) in enumerate(CORPORA):
        ax=fig.add_axes([.205+j*.26,.225,.24,.64])
        for i,(method,label) in enumerate(methods):
            row=m(dataset,method);n=row['query_seed_pairs'];good=(row['numeric_answers']-row['serious_errors'])/n*100
            bad=row['serious_errors']/n*100;cov=row['numeric_coverage']*100
            ax.barh(i,good,height=.61,color=G.TEAL,zorder=3)
            ax.barh(i,bad,left=good,height=.61,color=G.RED,hatch='////',edgecolor='white',linewidth=0,zorder=3)
            ax.text(cov-1.7 if cov>=87 else cov+1.7,i,f'{cov:.1f}',ha='right' if cov>=87 else 'left',
                va='center',color='white' if cov>=87 else G.INK,fontsize=7.3,fontweight='bold' if method=='large_histogram_summary' else 'normal')
            for field in ('numeric_answers','serious_errors','query_seed_pairs','numeric_coverage'):record('coverage',dataset,method,field,row[field])
        ax.set_xlim(0,107);ax.set_ylim(len(methods)-.4,-.7);ax.set_xticks([0,50,100]);ax.set_yticks(range(len(methods)))
        ax.set_yticklabels([label for _,label in methods] if j==0 else ['']*len(methods),fontsize=7.6)
        ax.tick_params(axis='y',length=0,pad=5);ax.grid(axis='x',color='#E2E8EE',lw=.55,zorder=0)
        ax.set_title(title,fontsize=8.4,fontweight='bold',pad=5);ax.spines['left'].set_visible(False)
    fig.text(.59,.105,'Numeric coverage (%)',ha='center',fontsize=8)
    fig.legend(handles=[G.Patch(facecolor=G.TEAL,label='Within error budget'),G.Patch(facecolor=G.RED,hatch='////',edgecolor='white',label='Serious error'),
        G.Patch(facecolor='white',edgecolor=G.GRAY,label='Unanswered')],ncol=3,loc='lower center',bbox_to_anchor=(.59,.004),
        frameon=False,fontsize=7.5,columnspacing=1.5,handlelength=1.5)
    G.finish(fig,'coverage_v6')


def residual():
    methods=[('grid_both','Grid + checks'),('histogram_both','Small hist. + checks'),
        ('large_histogram_both','Large hist. + checks'),('large_histogram_calibrated','Large + calibrated')]
    risks=[100*m(dataset,method)['model_added_unsafe']/m(dataset,method)['model_added_answers']
        for dataset,_ in CORPORA for method,_ in methods if m(dataset,method)['model_added_answers']]
    limit=min(105,max(30,10*math.ceil((max(risks,default=0)+7)/10)))
    ticks=[0,50,100] if limit>100 else list(range(0,int(limit)+1,20))
    fig=plt.figure(figsize=(7.16,1.95))
    for j,(dataset,title) in enumerate(CORPORA):
        ax=fig.add_axes([.205+j*.26,.29,.24,.58])
        for i,(method,label) in enumerate(methods):
            row=m(dataset,method);n=row['model_added_answers'];bad=row['model_added_unsafe'];risk=100*bad/n if n else 0.
            ax.barh(i,risk,height=.57,color=G.GOLD,edgecolor='#835A1A',linewidth=.5,hatch='//',zorder=3)
            text=f'{bad}/{n}' if n else '0 added'
            inside=risk>=.67*limit
            ax.text(risk-1.8 if inside else risk+1.8,i,text,ha='right' if inside else 'left',va='center',fontsize=7.5,color='white' if inside else G.INK)
            for field in ('model_added_answers','model_added_unsafe'):record('residual',dataset,method,field,row[field])
        ax.set_xlim(0,limit);ax.set_ylim(len(methods)-.3,-.6);ax.set_xticks(ticks);ax.set_yticks(range(len(methods)))
        ax.set_yticklabels([label for _,label in methods] if j==0 else ['']*len(methods),fontsize=7.6)
        ax.tick_params(axis='y',length=0,pad=5);ax.grid(axis='x',color='#E2E8EE',lw=.55,zorder=0)
        ax.set_title(title,fontsize=8.4,fontweight='bold',pad=5);ax.spines['left'].set_visible(False)
    fig.text(.59,.075,'Unsafe / additional model answers (%)',ha='center',fontsize=8)
    G.finish(fig,'residual_v6')
    G.VALIDATION[-1]['shared_risk_axis_max']=limit


def retention():
    fig=plt.figure(figsize=(3.45,2.22));ax=fig.add_axes([.16,.32,.80,.60])
    for dataset,label,color,marker in [('new100k','UNSW',G.TEAL,'o'),('ton100k','ToN',G.BLUE,'s'),('cic100k','CIC',G.GOLD,'^')]:
        points=DATA['extensions']['retention'][dataset]
        ax.plot([p['bytes']/1024 for p in points],[p['coverage']*100 for p in points],color=color,marker=marker,ms=3.5,lw=1.1,label=label)
        for i,item in enumerate(points):
            for field in ('bytes','coverage'):
                ROWS.append(dict(figure='retention',dataset=dataset,method=item['name'],pointer=f'/extensions/retention/{dataset}/{i}/{field}',value=item[field]))
    ax.set_xscale('log',base=2);ax.set_xlim(32,1024);ax.set_xticks([32,64,128,256,512,1024]);ax.set_xticklabels(['32','64','128','256','512','1,024'],fontsize=7.2)
    ax.set_ylim(20,102);ax.set_yticks([25,50,75,100]);ax.grid(color='#E2E8EE',lw=.55)
    ax.set_ylabel('Numeric coverage (%)',fontsize=8);ax.set_xlabel('Actual retained data (KiB)',fontsize=8,labelpad=3)
    fig.legend(*ax.get_legend_handles_labels(),ncol=3,loc='lower center',bbox_to_anchor=(.56,.005),frameon=False,
        fontsize=7.5,columnspacing=1.1,handlelength=1.4)
    G.finish(fig,'retention_v6')


def run():
    if DATA is None:raise RuntimeError('Bundled Draft6 evidence missing')
    G.architecture();coverage();residual();retention()
    result=PAPER/'results';result.mkdir(exist_ok=True)
    fields=['figure','dataset','method','pointer','value']
    with (result/'draft6_plot_data.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields,lineterminator='\n');writer.writeheader();writer.writerows(ROWS)
    record=dict(data_sha256=hashlib.sha256((result/'draft6_evidence.json').read_bytes()).hexdigest(),figures=G.VALIDATION)
    (result/'draft6_figure_validation.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(dict(figures=len(G.VALIDATION),plot_values=len(ROWS),overlaps=0)))


if __name__=='__main__':run()
