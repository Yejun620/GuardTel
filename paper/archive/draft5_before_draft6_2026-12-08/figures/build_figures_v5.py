"""Standalone Draft5 vector figures; only the bundled aggregate snapshot is read."""
import csv
import hashlib
import json
import os
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/tmp/guardtel-paper-v5-matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,PathPatch,Patch
from matplotlib.path import Path as MplPath
from matplotlib.text import Text
import numpy as np

PAPER=Path(__file__).resolve().parents[1];OUT=PAPER/'figures';VALIDATION=[];PLOT_ROWS=[]
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8,'axes.titlesize':9,'axes.labelsize':8,
    'xtick.labelsize':7.5,'ytick.labelsize':8,'pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none',
    'axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':.6,'savefig.facecolor':'white'})
INK='#172735';TEAL='#087F73';BLUE='#285DA8';GOLD='#B27B22';GRAY='#657587';RED='#B74636'


def finish(fig,name,minimum_pt=7):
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
    def box(name,x,y,w,h,label,color='#FFFFFF',fontsize=8.1):
        rect=FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle='round,pad=0.02,rounding_size=.09',edgecolor=TEAL if name in ('policy','output') else '#8E9EAC',facecolor=color,linewidth=.85,zorder=2)
        ax.add_patch(rect);text=ax.text(x,y,label,ha='center',va='center',fontsize=fontsize,color=INK,linespacing=1.15,zorder=3);nodes[name]=(rect,text)
    box('raw',2.,5.15,2.25,.90,'Original\nflow archive')
    box('build',5.7,5.15,3.2,1.15,'Build synopses\nTrain generators\nCalibrate rules')
    box('stored',12.35,5.15,7.35,1.15,'Grid + extrema (+ optional histograms)\nFixed PrvTel and baseline tables\nFrozen rules (calibration labels only)',fontsize=7.9)
    box('query',2.,2.82,2.25,.90,'Structured\nquery')
    box('loader',5.7,2.82,3.2,.90,'Retained evidence\nNo original rows',fontsize=8)
    box('policy',10.25,2.82,4.1,1.4,'GuardTel decision\nCertificate or empty first\nElse: empirical checks\nOtherwise: abstain','#E8F5F1',7.9)
    box('output',15.35,2.82,3.35,1.4,'Certified number\nEmpirical estimate\nCertified empty\nAbstain','#EDF3FB',8)
    box('evaluate',10.25,.68,6.6,.82,'Reference evaluator\nScore sealed answers against original rows',fontsize=8)
    routes=[]
    def arrow(points,style='-'):
        routes.append(points);codes=[MplPath.MOVETO]+[MplPath.LINETO]*(len(points)-1)
        ax.add_patch(PathPatch(MplPath(points,codes),fill=False,lw=.9,color=GRAY,ls=style,zorder=1))
        start,end=map(np.asarray,points[-2:]);unit=(end-start)/np.linalg.norm(end-start)
        ax.annotate('',xy=end,xytext=end-unit*.28,arrowprops=dict(arrowstyle='-|>',lw=.9,color=GRAY,mutation_scale=7,shrinkA=0,shrinkB=0),zorder=1)
    arrow([(3.15,5.15),(4.08,5.15)]);arrow([(7.32,5.15),(8.65,5.15)])
    arrow([(12.35,4.55),(12.35,4.205),(5.7,4.205),(5.7,3.29)])
    arrow([(3.15,2.82),(4.08,2.82)]);arrow([(7.32,2.82),(8.18,2.82)]);arrow([(12.32,2.82),(13.65,2.82)])
    arrow([(.85,5.15),(.3,5.15),(.3,.68),(6.92,.68)],'--');arrow([(15.35,2.1),(15.35,.68),(13.57,.68)],'--')
    ax.text(3.7,.90,'Original archive: offline only',ha='center',fontsize=7.5,color=GRAY)
    ax.text(16.45,1.22,'After sealing',ha='center',fontsize=7.5,color=GRAY)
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
    finish(fig,'architecture_v5');VALIDATION[-1]['arrow_text_collisions']=collisions


METHODS=[('primary_off','PrvTel only'),('tvae_off','TVAE only'),('copula_off','Copula only'),('simple_gate','Simple variability gate'),
    ('cross_seed_gate','Cross-seed gate'),('grid_summary','Grid certificate'),('grid_both','Grid + both checks'),
    ('grid_calibrated','Grid + calibrated'),('histogram_summary','Histogram certificate'),('histogram_both','Histogram + both checks')]


def metric(data,dataset,method):return data['metrics']['fresh']['cpu_'+dataset][method]['nonempty']


def record(kind,dataset,method,path,value):
    PLOT_ROWS.append(dict(figure=kind,dataset=dataset,method=method,pointer=path,value=value))


def coverage(data):
    fig=plt.figure(figsize=(7.16,2.6))
    for j,(dataset,title) in enumerate([('new100k','(a) NF-UNSW-NB15-v2'),('ton100k','(b) NF-ToN-IoT-v2')]):
        ax=fig.add_axes([.255+j*.385,.21,.35,.70]);y=np.arange(len(METHODS))
        for i,(method,label) in enumerate(METHODS):
            m=metric(data,dataset,method);value=100*m['numeric_coverage'];bad=100*m['serious_errors']/m['query_seed_pairs'];good=value-bad
            ax.barh(i,good,height=.64,color=TEAL,edgecolor='white',linewidth=.5,zorder=3)
            if bad:ax.barh(i,bad,left=good,height=.64,color=RED,edgecolor='white',linewidth=0,hatch='////',zorder=3)
            inside=value>82
            ax.text(value-1.8 if inside else value+1.8,i,f'{value:.1f}%',ha='right' if inside else 'left',va='center',fontsize=7.6,
                color='white' if inside else INK,bbox=dict(facecolor=RED if bad else TEAL,edgecolor='none',pad=.5) if inside else None)
            record('coverage',dataset,method,f'/metrics/fresh/cpu_{dataset}/{method}/nonempty/numeric_coverage',m['numeric_coverage'])
            record('coverage_error',dataset,method,f'/metrics/fresh/cpu_{dataset}/{method}/nonempty/serious_errors',m['serious_errors'])
        ax.set_ylim(len(METHODS)-.45,-.7);ax.set_xlim(0,102);ax.set_xticks([0,25,50,75,100]);ax.set_yticks(y)
        ax.set_yticklabels([m[1] for m in METHODS] if j==0 else ['']*len(METHODS),fontsize=7.8)
        ax.tick_params(axis='y',length=0,pad=6);ax.tick_params(axis='x',length=3,color=GRAY);ax.grid(axis='x',color='#E2E8EE',lw=.55,zorder=0)
        ax.set_title(title,pad=5,fontweight='bold');ax.spines['left'].set_visible(False);ax.spines['bottom'].set_color(GRAY);ax.spines['bottom'].set_bounds(0,100)
    fig.text(.615,.105,'Nonempty-query numeric coverage (%)',ha='center',va='center',fontsize=8)
    fig.legend(handles=[Patch(facecolor=TEAL,label='Within error budget'),Patch(facecolor=RED,edgecolor='white',hatch='////',label='Serious error'),
        Patch(facecolor='white',edgecolor=GRAY,label='Unanswered (blank)')],ncol=3,loc='lower center',bbox_to_anchor=(.61,.005),frameon=False,fontsize=7.7,columnspacing=2,handlelength=1.6)
    finish(fig,'coverage_v5')


def residual(data):
    methods=[('grid_tvae','Grid + TVAE'),('grid_copula','Grid + Copula'),('grid_both','Grid + both'),('grid_calibrated','Grid + calibrated'),('histogram_both','Histogram + both')]
    fig=plt.figure(figsize=(7.16,2.3))
    for j,(dataset,title) in enumerate([('new100k','(a) UNSW: additional model answers'),('ton100k','(b) ToN: additional model answers')]):
        ax=fig.add_axes([.17+j*.51,.22,.30,.67]);labels=[]
        for i,(method,label) in enumerate(methods):
            m=metric(data,dataset,method);n=m['model_added_answers'];bad=m['model_added_unsafe'];risk=100*bad/n
            ax.barh(i,risk,height=.56,color=GOLD,edgecolor='#835A1A',linewidth=.6,hatch='//',zorder=3)
            ax.text(risk+1.3,i,f'{risk:.1f}%',va='center',fontsize=8,color=INK);labels.append(f'{label}\n{bad}/{n} unsafe')
            for field in ('model_added_answers','model_added_unsafe'):record('residual',dataset,method,f'/metrics/fresh/cpu_{dataset}/{method}/nonempty/{field}',m[field])
        ax.set_ylim(4.65,-.65);ax.set_xlim(0,58);ax.set_xticks([0,15,30,45]);ax.set_yticks(range(len(methods)));ax.set_yticklabels(labels,fontsize=7.7)
        ax.tick_params(axis='y',length=0,pad=6);ax.grid(axis='x',color='#E2E8EE',lw=.55,zorder=0);ax.set_title(title,pad=4,fontweight='bold',fontsize=8.3)
        ax.spines['left'].set_visible(False);ax.spines['bottom'].set_color(GRAY)
    fig.text(.60,.065,'Unsafe / additional model answers (%)',ha='center',va='center',fontsize=7.8)
    finish(fig,'residual_v5')


def retention(data):
    fig=plt.figure(figsize=(7.16,2.15))
    for j,(dataset,title) in enumerate([('new100k','(a) UNSW'),('ton100k','(b) ToN-IoT')]):
        ax=fig.add_axes([.095+j*.50,.34,.365,.54])
        for kind,color,marker,label in [('grid',GRAY,'s','Grid + extrema'),('histogram',BLUE,'o','Grid + target histograms')]:
            keys=['original_'+kind,'refined_256_'+kind,'refined_1024_'+kind];points=[data['budgets'][dataset]['fresh'][k] for k in keys]
            ax.plot([p['kib'] for p in points],[p['coverage']*100 for p in points],color=color,marker=marker,lw=1.4,ms=4,label=label,zorder=3)
            for key,item in zip(keys,points):
                for field in ('bytes','coverage'):record('retention',dataset,key,f'/budgets/{dataset}/fresh/{key}/{field}',item[field])
        ax.set_xscale('log',base=2);ax.set_xlim(12,1100);ax.set_xticks([16,64,256,1024]);ax.set_xticklabels(['16','64','256','1,024'])
        ax.set_ylim(10,103);ax.set_yticks([25,50,75,100]);ax.grid(color='#E2E8EE',lw=.55);ax.set_title(title,fontweight='bold',pad=4)
        ax.set_ylabel('Numeric coverage (%)' if j==0 else '');ax.spines['left'].set_color(GRAY);ax.spines['bottom'].set_color(GRAY)
    fig.text(.57,.17,'Actual retained data (KiB, logarithmic scale)',ha='center',fontsize=8)
    handles,labels=ax.get_legend_handles_labels();fig.legend(handles,labels,ncol=2,loc='lower center',bbox_to_anchor=(.57,.005),frameon=False,fontsize=7.7)
    finish(fig,'retention_v5')


def run():
    data=json.loads((PAPER/'results/draft5_evidence.json').read_text());OUT.mkdir(exist_ok=True)
    architecture();coverage(data);residual(data);retention(data)
    with (PAPER/'results/draft5_plot_data.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=['figure','dataset','method','pointer','value']);writer.writeheader();writer.writerows(PLOT_ROWS)
    (PAPER/'results/draft5_figure_validation.json').write_text(json.dumps(dict(figures=VALIDATION,
        data_sha256=hashlib.sha256((PAPER/'results/draft5_evidence.json').read_bytes()).hexdigest(),
        validation='Rendered text bounds and pairwise text/arrow checks; compact vector export. Manual PDF review is separate.'),indent=2)+'\n')


if __name__=='__main__':run()
