"""Rebuild Draft4 vector figures from the bundled aggregate evidence only."""
import json
import csv
import hashlib
import os
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/tmp/guardtel-paper-v4-matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,PathPatch,Patch
from matplotlib.path import Path as MplPath
from matplotlib.text import Text
import numpy as np
PAPER=Path(__file__).resolve().parents[1]
OUT=PAPER/'figures'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8,'axes.titlesize':9,'axes.labelsize':8,
    'xtick.labelsize':7.5,'ytick.labelsize':8,'pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none',
    'axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':.6,'savefig.facecolor':'white'})
INK='#172735';TEAL='#087F73';BLUE='#285DA8';GOLD='#B27B22';GRAY='#657587'
VALIDATION=[]


def finish(fig,name,minimum_pt=7):
    fig.canvas.draw();renderer=fig.canvas.get_renderer();items=[];outside=[];small=[]
    canvas=fig.bbox
    for text in fig.findobj(match=Text):
        if not text.get_visible() or not text.get_text().strip():continue
        bbox=text.get_window_extent(renderer)
        if bbox.width==0 or bbox.height==0:continue
        items.append((text.get_text(),bbox))
        if bbox.x0<canvas.x0-.5 or bbox.x1>canvas.x1+.5 or bbox.y0<canvas.y0-.5 or bbox.y1>canvas.y1+.5:outside.append(text.get_text())
        if text.get_fontsize()<minimum_pt:small.append(text.get_text())
    intersections=[]
    for i,(a,box_a) in enumerate(items):
        for b,box_b in items[i+1:]:
            width=min(box_a.x1,box_b.x1)-max(box_a.x0,box_b.x0)
            height=min(box_a.y1,box_b.y1)-max(box_a.y0,box_b.y0)
            if width>.7 and height>.7:intersections.append([a,b])
    result=dict(figure=name,width_inches=fig.get_figwidth(),height_inches=fig.get_figheight(),
        text_items=len(items),minimum_font_pt=minimum_pt,text_overlaps=intersections,text_outside_canvas=outside,small_text=small)
    result['actual_minimum_font_pt']=min(t.get_fontsize() for t in fig.findobj(match=Text) if t.get_visible() and t.get_text().strip())
    VALIDATION.append(result)
    if outside or intersections or small:raise AssertionError(json.dumps(result,indent=2))
    tight=fig.get_tightbbox(renderer)
    result['exported_width_inches']=tight.width+.03
    result['exported_height_inches']=tight.height+.03
    for extension in ('pdf','svg','png'):
        fig.savefig(OUT/(name+'.'+extension),dpi=300,bbox_inches='tight',pad_inches=.015)
    plt.close(fig)


def architecture():
    fig=plt.figure(figsize=(7.16,2.55));ax=fig.add_axes([.005,.005,.99,.99]);ax.set_xlim(0,18);ax.set_ylim(0,6.35);ax.axis('off')
    for bottom,height,title in [(4.35,1.85,'A  OFFLINE CONSTRUCTION'),(1.85,2.23,'B  RETAINED-ONLY SERVING'),(.12,1.46,'C  OFFLINE EVALUATION')]:
        ax.add_patch(FancyBboxPatch((.6,bottom),17.1,height,boxstyle='round,pad=0.02,rounding_size=.1',
            linewidth=.55,edgecolor='#D6DFE6',facecolor='#F5F8FA',zorder=0))
        ax.text(.86,bottom+height-.22,title,fontsize=8.2,fontweight='bold',color=INK,va='center')
    nodes={}
    def box(name,x,y,w,h,label,color='#FFFFFF',fontsize=8.1):
        rect=FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle='round,pad=0.02,rounding_size=.09',
            edgecolor=TEAL if name in ('policy','output') else '#8E9EAC',facecolor=color,linewidth=.85,zorder=2)
        ax.add_patch(rect);text=ax.text(x,y,label,ha='center',va='center',fontsize=fontsize,color=INK,linespacing=1.15,zorder=3)
        nodes[name]=(rect,text)
    box('raw',2.0,5.15,2.25,.90,'Original\nflow archive')
    box('build',5.7,5.15,3.2,1.15,'Build synopses\nTrain generators\nCalibrate rules')
    box('stored',12.35,5.15,7.35,1.15,'Grid + extrema (+ optional histograms)\nFixed generated tables: PrvTel / TVAE / Copula\nFrozen rules (calibration labels only)',fontsize=7.9)
    box('query',2.0,2.82,2.25,.90,'Structured\nquery')
    box('loader',5.7,2.82,3.2,.90,'Retained evidence\nNo original rows',fontsize=8)
    box('policy',10.25,2.82,4.1,1.40,'GuardTel decision\nCertificate or empty first\nElse: empirical checks\nOtherwise: abstain','#E8F5F1',7.9)
    box('output',15.35,2.82,3.35,1.40,'Certified number\nEmpirical estimate\nCertified empty\nAbstain','#EDF3FB',8)
    box('evaluate',10.25,.68,6.6,.82,'Reference evaluator\nScore sealed answers against original rows',fontsize=8)
    routes=[]
    def arrow(points,style='-',color=GRAY):
        routes.append(points)
        codes=[MplPath.MOVETO]+[MplPath.LINETO]*(len(points)-1)
        ax.add_patch(PathPatch(MplPath(points,codes),fill=False,lw=.9,color=color,ls=style,zorder=1))
        start,end=map(np.asarray,points[-2:]);unit=(end-start)/np.linalg.norm(end-start)
        ax.annotate('',xy=end,xytext=end-unit*.28,arrowprops=dict(arrowstyle='-|>',lw=.9,color=color,
            mutation_scale=7,shrinkA=0,shrinkB=0),zorder=1)
    arrow([(3.15,5.15),(4.08,5.15)]);arrow([(7.32,5.15),(8.65,5.15)])
    arrow([(12.35,4.55),(12.35,4.205),(5.7,4.205),(5.7,3.29)])
    arrow([(3.15,2.82),(4.08,2.82)]);arrow([(7.32,2.82),(8.18,2.82)]);arrow([(12.32,2.82),(13.65,2.82)])
    arrow([(.85,5.15),(.3,5.15),(.3,.68),(6.92,.68)],'--')
    arrow([(15.35,2.1),(15.35,.68),(13.57,.68)],'--')
    ax.text(3.7,.90,'Original archive: offline only',ha='center',fontsize=7.5,color=GRAY)
    ax.text(16.45,1.22,'After sealing',ha='center',fontsize=7.5,color=GRAY)
    fig.canvas.draw();renderer=fig.canvas.get_renderer();failures=[]
    for name,(rect,text) in nodes.items():
        outer=rect.get_window_extent(renderer);inner=text.get_window_extent(renderer)
        if not(outer.x0+3<inner.x0 and inner.x1<outer.x1-3 and outer.y0+3<inner.y0 and inner.y1<outer.y1-3):
            failures.append(dict(node=name,box=[outer.width,outer.height],text=[inner.width,inner.height]))
    if failures:raise AssertionError('Node labels do not fit: '+json.dumps(failures))
    collisions=[]
    for text in fig.findobj(match=Text):
        if not text.get_visible() or not text.get_text().strip():continue
        bbox=text.get_window_extent(renderer)
        for route in routes:
            screen=ax.transData.transform(route)
            for a,b in zip(screen[:-1],screen[1:]):
                if abs(a[0]-b[0])<.1 and bbox.x0<a[0]<bbox.x1 and min(max(a[1],b[1]),bbox.y1)-max(min(a[1],b[1]),bbox.y0)>.7:collisions.append(text.get_text())
                if abs(a[1]-b[1])<.1 and bbox.y0<a[1]<bbox.y1 and min(max(a[0],b[0]),bbox.x1)-max(min(a[0],b[0]),bbox.x0)>.7:collisions.append(text.get_text())
    if collisions:raise AssertionError('Arrow crosses text: '+str(collisions))
    finish(fig,'architecture_v4')
    VALIDATION[-1]['arrow_text_collisions']=collisions


METHODS=[('native_off','PrvTel only',GRAY,''),('tvae_off','TVAE only',GRAY,''),('copula_off','Copula only',GRAY,''),
    ('native_simple','Simple variability gate',GRAY,''),('native_g2','Cross-seed gate',GRAY,''),
    ('budget_65536_grid','Grid certificate',TEAL,''),('guard_tvae_only','Grid + TVAE check',GOLD,'//'),
    ('guard_copula_only','Grid + Copula check',GOLD,'//'),('guard_both','Grid + both checks',GOLD,'//'),
    ('guard_calibrated','Grid + calibrated checks',GOLD,'//'),('budget_65536_histogram','Histogram certificate',BLUE,'')]


def coverage(data):
    fig=plt.figure(figsize=(7.16,2.85))
    for j,(cohort,title) in enumerate([('new100k','(a) NF-UNSW-NB15-v2'),('ton100k','(b) NF-ToN-IoT-v2')]):
        ax=fig.add_axes([.255+j*.385,.21,.35,.70]);y=np.arange(len(METHODS))
        for i,(method,label,color,hatch) in enumerate(METHODS):
            metrics=data['methods'][cohort][method]['nonempty']
            value=100*metrics['defined_numeric_coverage'];bad=100*metrics['numeric_serious_errors']/metrics['queries'];good=value-bad
            ax.barh(i,good,height=.66,color=TEAL,edgecolor='white',linewidth=.5,zorder=3)
            if bad:
                ax.barh(i,bad,left=good,height=.66,color='#B74636',edgecolor='white',linewidth=0,hatch='////',zorder=3)
            inside=value>82
            ax.text(value-1.8 if inside else value+1.8,i,f'{value:.1f}%',ha='right' if inside else 'left',va='center',
                fontsize=7.6,fontweight='bold' if method.endswith('histogram') else 'normal',color='white' if inside else INK,zorder=4,
                bbox=dict(facecolor='#B74636' if bad else TEAL,edgecolor='none',pad=.5) if inside else None)
        ax.set_ylim(len(METHODS)-.45,-.7);ax.set_xlim(0,102);ax.set_xticks([0,25,50,75,100]);ax.set_yticks(y)
        ax.set_yticklabels([m[1] for m in METHODS] if j==0 else ['']*len(METHODS),fontsize=7.8)
        ax.tick_params(axis='y',length=0,pad=6);ax.tick_params(axis='x',length=3,color=GRAY)
        ax.grid(axis='x',color='#E2E8EE',lw=.55,zorder=0);ax.set_title(title,pad=5,fontweight='bold')
        ax.spines['left'].set_visible(False);ax.spines['bottom'].set_color(GRAY);ax.spines['bottom'].set_bounds(0,100)
    handles=[Patch(facecolor=TEAL,label='Within error budget'),Patch(facecolor='#B74636',edgecolor='white',hatch='////',label='Serious error'),
        Patch(facecolor='white',edgecolor=GRAY,label='Unanswered (blank)')]
    fig.text(.615,.105,'Nonempty-query numeric coverage (%)',ha='center',va='center',fontsize=8)
    fig.legend(handles=handles,ncol=3,loc='lower center',bbox_to_anchor=(.61,.005),frameon=False,fontsize=7.7,
        columnspacing=2,handlelength=1.6,labelspacing=.65)
    finish(fig,'coverage_v4')


def residual(data):
    methods=[('guard_tvae_only','TVAE check'),('guard_copula_only','Copula check'),('guard_both','Both checks'),('guard_calibrated','Calibrated checks')]
    fig=plt.figure(figsize=(7.16,2.05))
    for j,(cohort,title) in enumerate([('new100k','(a) UNSW: residual model answers'),('ton100k','(b) ToN-IoT: residual model answers')]):
        ax=fig.add_axes([.15+j*.515,.24,.32,.65]);labels=[]
        for i,(method,label) in enumerate(methods):
            m=data['methods'][cohort][method]['model_added'];n=m['numeric_answers'];bad=m['unsafe_answers'];risk=100*bad/n if n else 0
            ax.barh(i,risk,height=.53,color=GOLD,edgecolor='#835A1A',linewidth=.6,hatch='//',zorder=3)
            ax.plot(risk,i,'|',ms=10,mew=1,color='#7C5213',zorder=4)
            ax.text(risk+1.2,i,f'{risk:.1f}%',va='center',fontsize=8,color=INK)
            labels.append(f'{label}\n{bad}/{n} unsafe')
        ax.set_ylim(3.65,-.65);ax.set_xlim(0,42);ax.set_xticks([0,10,20,30,40]);ax.set_yticks(range(4));ax.set_yticklabels(labels,fontsize=7.7)
        ax.tick_params(axis='y',length=0,pad=6);ax.grid(axis='x',color='#E2E8EE',lw=.55,zorder=0)
        ax.set_title(title,pad=4,fontweight='bold',fontsize=8.5)
        ax.spines['left'].set_visible(False);ax.spines['bottom'].set_color(GRAY)
    fig.text(.60,.065,'Unsafe / additional model answers (%)',ha='center',va='center',fontsize=7.8)
    finish(fig,'residual_risk_v4')


def run():
    data=json.loads((PAPER/'results/draft4_evidence.json').read_text());OUT.mkdir(exist_ok=True)
    architecture();coverage(data);residual(data)
    with (PAPER/'results/draft4_plot_data.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['dataset','method','nonempty_coverage_percent','nonempty_serious_error_percent','additional_model_answers','additional_unsafe_answers','within_budget_share_of_nonempty_percent','serious_error_share_of_nonempty_percent'])
        for dataset in ('new100k','ton100k'):
            for method,*_ in METHODS:
                r=data['methods'][dataset][method];m=r['nonempty'];a=r['model_added']
                bad=100*m['numeric_serious_errors']/m['queries']
                writer.writerow([dataset,method,100*m['defined_numeric_coverage'],100*m['numeric_risk'] if m['numeric_risk'] is not None else '',a['numeric_answers'],a['unsafe_answers'],100*m['defined_numeric_coverage']-bad,bad])
    (PAPER/'results/draft4_figure_validation.json').write_text(json.dumps(dict(figures=VALIDATION,
        data_sha256=hashlib.sha256((PAPER/'results/draft4_evidence.json').read_bytes()).hexdigest(),
        validation='Rendered text bounding boxes: no text overlaps, clipping, or undersized labels. Node labels fit their rectangles. Manual PDF inspection remains required.'),indent=2)+'\n')


if __name__=='__main__':run()
