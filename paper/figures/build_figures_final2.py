"""Final figure review: decision branches and repeat ranges, aggregates only."""
import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import numpy as np

PAPER=Path(__file__).resolve().parents[1];OUT=PAPER/'figures'
import os
os.environ.setdefault('MPLCONFIGDIR','/tmp/guardtel-paper-v7-matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, PathPatch, Patch
from matplotlib.path import Path as MplPath
from matplotlib.text import Text
from matplotlib.lines import Line2D
import types
VALIDATION=[]
INK='#172735';TEAL='#087F73';BLUE='#285DA8';GOLD='#B27B22';GRAY='#657587';RED='#B74636'
plt.rcParams.update({'font.family':'Liberation Serif','font.size':8.2,'axes.titlesize':9,'axes.labelsize':8.2,
'xtick.labelsize':8.2,'ytick.labelsize':8.2,'pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none',
'axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':.6,'savefig.facecolor':'white'})
def finish(fig,name,minimum_pt=8):
    fig.canvas.draw();renderer=fig.canvas.get_renderer();items=[];outside=[];small=[];canvas=fig.bbox
    for text in fig.findobj(match=Text):
        if not text.get_visible() or not text.get_text().strip():continue
        bbox=text.get_window_extent(renderer)
        if bbox.width==0 or bbox.height==0:continue
        items.append((text.get_text(),bbox))
        if bbox.x0<canvas.x0-.5 or bbox.x1>canvas.x1+.5 or bbox.y0<canvas.y0-.5 or bbox.y1>canvas.y1+.5:outside.append(text.get_text())
        if text.get_fontsize()<minimum_pt:small.append(text.get_text())
    overlaps=[]
    for i,(a,x) in enumerate(items):
        for b,y in items[i+1:]:
            if min(x.x1,y.x1)-max(x.x0,y.x0)>.7 and min(x.y1,y.y1)-max(x.y0,y.y0)>.7:overlaps.append([a,b])
    result=dict(figure=name,text_overlaps=overlaps,text_outside_canvas=outside,small_text=small,
        width_inches=fig.get_figwidth(),height_inches=fig.get_figheight(),text_items=len(items),
        actual_minimum_font_pt=min(t.get_fontsize() for t in fig.findobj(match=Text) if t.get_visible() and t.get_text().strip()))
    if outside or overlaps or small:raise AssertionError(json.dumps(result,indent=2))
    for extension in ('pdf','svg','png'):fig.savefig(OUT/(name+'.'+extension),dpi=300,bbox_inches='tight',pad_inches=.015)
    VALIDATION.append(result);plt.close(fig)


def architecture():
    fig=plt.figure(figsize=(7.16,2.55));ax=fig.add_axes([.005,.005,.99,.99]);ax.set_xlim(0,18);ax.set_ylim(0,6.35);ax.axis('off')
    for bottom,height,title in [(4.35,1.85,'A  OFFLINE CONSTRUCTION'),(1.85,2.23,'B  RETAINED-ONLY SERVING'),(.12,1.46,'C  OFFLINE EVALUATION')]:
        ax.add_patch(FancyBboxPatch((.6,bottom),17.1,height,boxstyle='round,pad=0.02,rounding_size=.1',linewidth=.55,edgecolor='#D6DFE6',facecolor='#F5F8FA',zorder=0))
        ax.text(.86,bottom+height-.22,title,fontsize=8.2,fontweight='bold',color=INK,va='center')
    nodes={}
    def box(name,x,y,w,h,label,color='#FFFFFF',fontsize=8.2):
        rect=FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle='round,pad=0.02,rounding_size=.09',edgecolor=TEAL if name in ('policy','output') else '#8E9EAC',facecolor=color,linewidth=.85,zorder=2)
        ax.add_patch(rect);text=ax.text(x,y,label,ha='center',va='center',fontsize=fontsize,color=INK,linespacing=1.15,zorder=3);nodes[name]=(rect,text)
    box('raw',2.,5.15,2.25,.90,'Original\nflow archive')
    box('build',5.7,5.15,3.2,1.15,'Build synopses\nTrain generators\nCalibrate rules')
    box('stored',12.35,5.15,7.35,1.15,'Grid + extrema (+ optional histograms)\nFixed PrvTel and baseline tables\nFrozen rules (calibration labels only)',fontsize=8.2)
    box('query',2.,2.82,2.25,.90,'Structured\nquery')
    box('loader',5.7,2.82,3.2,.90,'Retained evidence\nNo original rows',fontsize=8.2)
    box('policy',10.25,2.82,4.1,1.5,'GuardTel: certificate / empty\nQuantile/freq.: prove nonempty\nThen: empirical model checks\nOtherwise: abstain','#E8F5F1',8.2)
    box('certified',15.25,3.48,3.75,.52,'Certified number / empty','#E8F5F1',8.2)
    box('empirical',15.25,2.82,3.75,.52,'Empirical estimate','#EDF3FB',8.2)
    box('abstained',15.25,2.16,3.75,.52,'Abstain + reason','#FFFFFF',8.2)
    box('evaluate',10.25,.68,6.6,.82,'Reference evaluator\nScore sealed answers against original rows',fontsize=8.2)
    routes=[]
    def arrow(points,style='-',head=True):
        routes.append(points);codes=[MplPath.MOVETO]+[MplPath.LINETO]*(len(points)-1)
        ax.add_patch(PathPatch(MplPath(points,codes),fill=False,lw=.9,color=GRAY,ls=style,zorder=1))
        if head:
            start,end=map(np.asarray,points[-2:]);unit=(end-start)/np.linalg.norm(end-start)
            ax.annotate('',xy=end,xytext=end-unit*.28,arrowprops=dict(arrowstyle='-|>',lw=.9,color=GRAY,mutation_scale=7,shrinkA=0,shrinkB=0),zorder=1)
    arrow([(3.15,5.15),(4.08,5.15)]);arrow([(7.32,5.15),(8.65,5.15)])
    arrow([(12.35,4.55),(12.35,4.205),(5.7,4.205),(5.7,3.29)])
    arrow([(3.15,2.82),(4.08,2.82)]);arrow([(7.32,2.82),(8.18,2.82)])
    arrow([(12.32,3.19),(12.85,3.19),(12.85,3.48),(13.355,3.48)])
    arrow([(12.32,2.82),(13.355,2.82)])
    arrow([(12.32,2.44),(12.85,2.44),(12.85,2.16),(13.355,2.16)])
    arrow([(.85,5.15),(.3,5.15),(.3,.68),(6.92,.68)],'--')
    for y in (3.48,2.82,2.16):arrow([(17.145,y),(17.50,y)],'--',head=False)
    arrow([(17.50,3.48),(17.50,.68),(13.57,.68)],'--')
    ax.text(3.7,.90,'Original archive: offline only',ha='center',fontsize=8.2,color=GRAY)
    ax.text(16.45,1.22,'After sealing',ha='center',fontsize=8.2,color=GRAY)
    fig.canvas.draw();renderer=fig.canvas.get_renderer();collisions=[]
    for name,(rect,text) in nodes.items():
        outer=rect.get_window_extent(renderer);inner=text.get_window_extent(renderer)
        if not(outer.x0+3<inner.x0 and inner.x1<outer.x1-3 and outer.y0+3<inner.y0 and inner.y1<outer.y1-3):raise AssertionError('Node label does not fit: '+name)
    for text in fig.findobj(match=Text):
        if not text.get_visible() or not text.get_text().strip():continue
        box=text.get_window_extent(renderer)
        for route in routes:
            screen=ax.transData.transform(route)
            for a,b in zip(screen[:-1],screen[1:]):
                if abs(a[0]-b[0])<.1 and box.x0<a[0]<box.x1 and min(max(a[1],b[1]),box.y1)-max(min(a[1],b[1]),box.y0)>.7:collisions.append(text.get_text())
                if abs(a[1]-b[1])<.1 and box.y0<a[1]<box.y1 and min(max(a[0],b[0]),box.x1)-max(min(a[0],b[0]),box.x0)>.7:collisions.append(text.get_text())
    if collisions:raise AssertionError('Arrow/text collisions: '+str(collisions))
    finish(fig,'architecture_final2');VALIDATION[-1]['arrow_text_collisions']=collisions

G=types.SimpleNamespace(plt=plt,finish=finish,architecture=architecture,VALIDATION=VALIDATION,Patch=Patch,TEAL=TEAL,RED=RED,INK=INK,GRAY=GRAY,GOLD=GOLD,BLUE=BLUE)
DATA=json.loads((PAPER/'results/draft9_evidence.json').read_text()) if (PAPER/'results/draft9_evidence.json').exists() else None
REPEATS=json.loads((PAPER/'results/final2_repeat_coverage.json').read_text())
ROWS=[]
CORPORA=[('new100k','(a) UNSW'),('ton100k','(b) ToN-IoT'),('cic100k','(c) CIC-IDS2018')]


def m(dataset,method):return DATA['metrics']['fresh']['cpu_'+dataset][method]['nonempty']
def record(fig,dataset,method,field,value):
    ROWS.append(dict(figure=fig,dataset=dataset,method=method,pointer=f'/metrics/fresh/cpu_{dataset}/{method}/nonempty/{field}',value=value))


def coverage():
    methods=[('primary_off','PrvTel'),('tvae_off','TVAE'),('copula_off','Copula'),('grid_summary','Grid certificate'),
        ('grid_both','Grid + checks'),('histogram_summary','Small histogram'),
        ('large_histogram_summary','Large histogram'),('large_histogram_both','Large hist. + checks')]
    fig=plt.figure(figsize=(7.16,2.25))
    for j,(dataset,title) in enumerate(CORPORA):
        ax=fig.add_axes([.205+j*.26,.295,.24,.60])
        for i,(method,label) in enumerate(methods):
            row=m(dataset,method);n=row['query_seed_pairs'];good=(row['numeric_answers']-row['serious_errors'])/n*100
            bad=row['serious_errors']/n*100;cov=row['numeric_coverage']*100
            ax.barh(i,good,height=.61,color=G.TEAL,zorder=3)
            ax.barh(i,bad,left=good,height=.61,color=G.RED,hatch='////',edgecolor='white',linewidth=0,zorder=3)
            repeats=next(r for r in REPEATS['rows'] if r['dataset']==dataset and r['method']==method)
            assert math.isclose(repeats['pooled_coverage'],row['numeric_coverage'])
            low=100*min(r['numeric_coverage'] for r in repeats['repeats'])
            high=100*max(r['numeric_coverage'] for r in repeats['repeats'])
            if high-low>1e-8:
                ax.plot([low,high],[i,i],color=G.INK,lw=.65,zorder=5)
                ax.vlines([low,high],i-.13,i+.13,color=G.INK,lw=.65,zorder=5)
            ax.text(max(cov,high)+1.7,i,f'{cov:.1f}',ha='left',va='center',color=G.INK,
                fontsize=8.2,fontweight='bold' if method=='large_histogram_summary' else 'normal')
            for field in ('numeric_answers','serious_errors','query_seed_pairs','numeric_coverage'):record('coverage',dataset,method,field,row[field])
        ax.set_xlim(0,118);ax.spines['bottom'].set_bounds(0,100);ax.set_ylim(len(methods)-.4,-.7);ax.set_xticks([0,50,100]);ax.set_yticks(range(len(methods)))
        ax.set_yticklabels([label for _,label in methods] if j==0 else ['']*len(methods),fontsize=8.2)
        ax.tick_params(axis='y',length=0,pad=5);ax.grid(axis='x',color='#E2E8EE',lw=.55,zorder=0)
        ax.set_title(title,fontsize=8.4,fontweight='bold',pad=5);ax.spines['left'].set_visible(False)
    fig.text(.59,.13,'Numeric coverage (%)',ha='center',fontsize=8.2)
    fig.legend(handles=[G.Patch(facecolor=G.TEAL,label='Within error budget'),G.Patch(facecolor=G.RED,hatch='////',edgecolor='white',label='Serious error'),
        G.Patch(facecolor='white',edgecolor=G.GRAY,label='Unanswered'),
        Line2D([0],[0],color=G.INK,lw=.65,marker='|',label='Repeat range')],ncol=4,loc='lower center',bbox_to_anchor=(.52,.015),
        frameon=False,fontsize=8.2,columnspacing=1.0,handlelength=1.25)
    G.finish(fig,'coverage_final2')


def residual():
    methods=[('grid_both','Grid + checks'),('histogram_both','Small hist. + checks'),
        ('large_histogram_both','Large hist. + checks'),('large_histogram_calibrated','Large + calibrated')]
    risks=[100*m(dataset,method)['model_added_unsafe']/m(dataset,method)['model_added_answers']
        for dataset,_ in CORPORA for method,_ in methods if m(dataset,method)['model_added_answers']]
    limit=min(140,max(60,10*math.ceil((max(risks,default=0)+40)/10)))
    ticks=[0,50,100] if limit>100 else list(range(0,int(limit)+1,20))
    fig=plt.figure(figsize=(7.16,1.60))
    for j,(dataset,title) in enumerate(CORPORA):
        ax=fig.add_axes([.205+j*.26,.30,.24,.58])
        for i,(method,label) in enumerate(methods):
            row=m(dataset,method);n=row['model_added_answers'];bad=row['model_added_unsafe'];risk=100*bad/n if n else 0.
            if risk:
                ax.barh(i,risk,height=.57,color=G.RED,edgecolor='#8D342A',linewidth=.5,hatch='//',zorder=3)
            text=f'{risk:.1f}% ({bad}/{n})' if n else 'N/A (0 added)'
            ax.text(risk+1.8 if n else limit*.50,i,text,ha='left' if n else 'center',va='center',fontsize=8.2,
                color=G.INK if n else G.GRAY,fontstyle='normal' if n else 'italic')
            for field in ('model_added_answers','model_added_unsafe'):record('residual',dataset,method,field,row[field])
        ax.set_xlim(0,limit);ax.set_ylim(len(methods)-.3,-.6);ax.set_xticks(ticks);ax.set_yticks(range(len(methods)))
        ax.set_yticklabels([label for _,label in methods] if j==0 else ['']*len(methods),fontsize=8.2)
        ax.tick_params(axis='y',length=0,pad=5);ax.grid(axis='x',color='#E2E8EE',lw=.55,zorder=0)
        ax.set_title(title,fontsize=8.4,fontweight='bold',pad=5);ax.spines['left'].set_visible(False)
    fig.text(.59,.07,'Unsafe / additional model answers (%)',ha='center',fontsize=8.2)
    G.finish(fig,'residual_final2')
    G.VALIDATION[-1]['shared_risk_axis_max']=limit


def retention():
    fig=plt.figure(figsize=(3.45,2.22));ax=fig.add_axes([.16,.32,.80,.60])
    for dataset,label,color,marker in [('new100k','UNSW',G.TEAL,'o'),('ton100k','ToN',G.BLUE,'s'),('cic100k','CIC',G.GOLD,'^')]:
        points=DATA['extensions']['retention'][dataset]
        ax.plot([p['bytes']/1024 for p in points],[p['coverage']*100 for p in points],color=color,marker=marker,ms=3.5,lw=1.1,label=label)
        for i,item in enumerate(points):
            for field in ('bytes','coverage'):
                ROWS.append(dict(figure='retention',dataset=dataset,method=item['name'],pointer=f'/extensions/retention/{dataset}/{i}/{field}',value=item[field]))
    ax.set_xscale('log',base=2);ax.set_xlim(32,1024);ax.set_xticks([32,64,128,256,512,1024]);ax.set_xticklabels(['32','64','128','256','512','1,024'],fontsize=8.2)
    ax.set_ylim(20,102);ax.set_yticks([25,50,75,100]);ax.grid(color='#E2E8EE',lw=.55)
    ax.set_ylabel('Numeric coverage (%)',fontsize=8.2);ax.set_xlabel('Actual retained data (KiB)',fontsize=8.2,labelpad=3)
    fig.legend(*ax.get_legend_handles_labels(),ncol=3,loc='lower center',bbox_to_anchor=(.56,.005),frameon=False,
        fontsize=8.2,columnspacing=1.1,handlelength=1.4)
    G.finish(fig,'retention_final2')


def run():
    if DATA is None:raise RuntimeError('Bundled aggregate evidence missing')
    G.architecture();coverage();retention();residual()
    result=PAPER/'results';result.mkdir(exist_ok=True)
    fields=['figure','dataset','method','pointer','value']
    with (result/'final2_plot_data.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields,lineterminator='\n');writer.writeheader();writer.writerows(ROWS)
    record=dict(data_sha256=hashlib.sha256((result/'draft9_evidence.json').read_bytes()).hexdigest(),
        repeat_data_sha256=hashlib.sha256((result/'final2_repeat_coverage.json').read_bytes()).hexdigest(),figures=G.VALIDATION)
    (result/'final2_figure_validation.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(dict(figures=len(G.VALIDATION),plot_values=len(ROWS),overlaps=0)))


if __name__=='__main__':run()
