"""Web TOC implementation of Liu & Pontius (2021), doi:10.3390/rs13193922.

Independent of the categorical engine and the QGIS plugin. Ties enter together.
AUC measures area within the feasible parallelogram, not the enclosing rectangle.
"""
import csv
import io
import math
from collections import Counter
from typing import Literal
import numpy as np
from pydantic import BaseModel, Field
from engine import HTTPException, Response, lock, plt
from resampling import groups_for_bootstrap,draw_weights

SOURCE='https://doi.org/10.3390/rs13193922'
SOFTWARE_REFERENCE=dict(author='Zhen Liu',title='PyTOC: A Python library for generating Total Operating Characteristic (TOC) Curves.',url='https://github.com/lazygis/pytoc',licence='MIT',relationship='Original Python package; this toolkit uses an independent implementation, not a bundled PyTOC dependency.')
class CSVInput(BaseModel):
    text: str
class Curve(BaseModel):
    column: str
    name: str = Field(default='',max_length=60)
    direction: Literal['higher','lower'] = 'higher'
class Stratum(BaseModel):
    name: str
    size: float
    rank: int
class TOCInput(CSVInput):
    reference_column: str = 'reference'
    curves: list[Curve]
    design: Literal['srs','strat','census'] = 'srs'
    stratum_column: str = 'stratum'
    strata: list[Stratum] = Field(default_factory=list)
    extent: float | None = None
    bootstrap_reps: int = Field(default=0,ge=0,le=1000)
    seed: int = Field(default=42,ge=0)
    block_column: str = ''
class TOCPlot(TOCInput):
    fmt: Literal['png','jpeg'] = 'png'
    units: str = 'size units'
    percent: bool = True
    uniform: bool = True
    strata_baseline: bool = True
    stars: bool = True
    labels: bool = False
    show_bands: bool = True
    active: int = 0
    point: int = 0
    width: float = Field(default=7,ge=4,le=16)
    height: float = Field(default=7,ge=4,le=16)

def fail(message):
    raise HTTPException(400,message)

def read_csv(text):
    if len(text)>20_000_000: fail('CSV exceeds the 20 MB text limit.')
    try:
        rows=list(csv.reader(io.StringIO(text.lstrip('\ufeff')),strict=True))
    except csv.Error as exc: fail('Invalid CSV: '+str(exc))
    if len(rows)<2: fail('Supply a CSV header and at least two observations.')
    columns=[c.strip() for c in rows[0]]
    if not all(columns) or len(set(columns))!=len(columns): fail('CSV column names must be nonempty and unique.')
    records=[]
    for line,row in enumerate(rows[1:],2):
        if not row: continue
        if len(row)!=len(columns): fail('CSV row %s has the wrong number of fields.'%line)
        records.append((line,dict(zip(columns,[v.strip() for v in row]))))
    if not 2<=len(records)<=100000: fail('Use between 2 and 100,000 observations.')
    return columns,records

def inspect_csv(d):
    columns,records=read_csv(d.text)
    values={}
    for c in columns:
        unique=list(dict.fromkeys(row[c] for _,row in records))
        values[c]=unique if len(unique)<=100 else None
    return dict(columns=columns,observations=len(records),values=values)

def finite(value,description):
    try: result=float(value)
    except (ValueError,TypeError): fail(description+' must be numeric.')
    if not math.isfinite(result): fail(description+' must be finite.')
    return result

def points(scores,reference,weights,direction):
    # Stable sorting is for reproducibility; grouping makes input order irrelevant.
    order=np.argsort(scores if direction=='lower' else -scores,kind='stable')
    ordered=scores[order]
    end=np.r_[np.flatnonzero(ordered[1:]!=ordered[:-1]),len(order)-1]
    x=np.r_[0.,np.cumsum(weights[order])[end]]
    y=np.r_[0.,np.cumsum((weights*reference)[order])[end]]
    thresholds=[None]+ordered[end].tolist()
    return x,y,thresholds

def curve_result(scores,reference,weights,direction,name,extent,abundance):
    x,y,thresholds=points(scores,reference,weights,direction)
    # Set exact final totals to suppress accumulated rounding at the endpoint.
    x[-1]=extent;y[-1]=abundance
    # Integrate scaled coordinates to avoid squaring large/small population sizes.
    u=x/extent;v=y/abundance;q=abundance/extent
    integral=float(np.sum(np.diff(u)*(v[1:]+v[:-1])/2))
    auc=(integral-q/2)/(1-q)
    auc=float(np.clip(auc,0,1))
    out=[]
    for rank,(threshold,diagnosed,hits) in enumerate(zip(thresholds,x,y)):
        false=max(0.,float(diagnosed-hits));miss=max(0.,float(abundance-hits));correct=max(0.,float(extent-abundance-false))
        out.append(dict(rank=rank,threshold=threshold,diagnosed=float(diagnosed),hits=float(hits),false_alarms=false,misses=miss,correct_rejections=correct,
            user_accuracy=float(hits/diagnosed) if diagnosed else None,producer_accuracy=float(hits/abundance),
            f1=float(2*hits/(2*hits+false+miss)),iou=float(hits/(hits+false+miss)),
            overall_accuracy=float((hits+correct)/extent),quantity_difference=abs(false-miss),allocation_difference=2*min(false,miss)))
    nearest=int(np.argmin(np.abs(x-abundance)))
    exact=bool(np.any(np.isclose(x,abundance,rtol=1e-12,atol=0)))
    return dict(name=name,direction=direction,auc=auc,points=out,nearest_quantity_rank=nearest,
        quantity_match=dict(diagnosed=abundance,hits=float(np.interp(abundance,x,y)),attainable=exact))

def compute_toc(d):
    columns,records=read_csv(d.text)
    if d.reference_column not in columns: fail('Select an existing binary reference column.')
    if not 1<=len(d.curves)<=6: fail('Choose between one and six index curves.')
    if len({c.column for c in d.curves})!=len(d.curves): fail('Choose each index column only once.')
    refs=[];scores=[[] for _ in d.curves]
    for line,row in records:
        ref=finite(row[d.reference_column],'Reference at row %s'%line)
        if ref not in (0,1): fail('Reference at row %s must be 0 (absence) or 1 (presence).'%line)
        refs.append(ref)
        for j,curve in enumerate(d.curves):
            if curve.column not in columns or curve.column==d.reference_column: fail('Select an index column distinct from the reference column.')
            scores[j].append(finite(row[curve.column],'Index %s at row %s'%(curve.column,line)))
    reference=np.asarray(refs);n=len(records);strata=[];baseline=None
    if d.design=='strat':
        if d.stratum_column not in columns: fail('Select the sampling-stratum column.')
        ids=[row[d.stratum_column] for _,row in records]
        if not all(ids): fail('Every observation needs a sampling-stratum identifier.')
        count=Counter(ids)
        if len(d.strata)>100: fail('Use at most 100 sampling strata.')
        if len({s.name for s in d.strata})!=len(d.strata) or set(count)!=set(s.name for s in d.strata): fail('Supply a population size for every sampled stratum, with no extra or duplicate strata.')
        if len({s.rank for s in d.strata})!=len(d.strata) or any(s.rank<1 for s in d.strata): fail('Stratum ranks must be distinct positive integers, earliest first.')
        sizes={s.name:finite(s.size,'Stratum size') for s in d.strata}
        if any(size<=0 for size in sizes.values()): fail('Each stratum population size must be greater than zero.')
        try: extent=math.fsum(sizes.values())
        except OverflowError: fail('Rescale stratum population sizes to avoid numeric overflow.')
        weights=np.asarray([sizes[id]/count[id] for id in ids])
        for s in sorted(d.strata,key=lambda s:s.rank):
            strata.append(dict(name=s.name,size=s.size,samples=count[s.name],weight=s.size/count[s.name],rank=s.rank))
        ranks={s.name:s.rank for s in d.strata}
        baseline_scores=np.asarray([ranks[id] for id in ids],dtype=float)
    else:
        extent=finite(d.extent,'Population extent') if d.extent is not None else float(n)
        if extent<=0: fail('Population extent must be greater than zero.')
        weights=np.full(n,extent/n)
    if not math.isfinite(extent) or not np.isfinite(weights).all() or np.any(weights<=0): fail('Population sizes are outside the supported numeric range.')
    abundance=float(np.sum(weights*reference))
    if abundance<=0 or abundance>=extent: fail('TOC requires both reference presence (1) and absence (0).')
    if not 0<abundance/extent<1: fail('Rescale population sizes to preserve both presence and absence numerically.')
    curves=[curve_result(np.asarray(values),reference,weights,c.direction,c.name.strip() or c.column,extent,abundance) for c,values in zip(d.curves,scores)]
    if d.design=='strat': baseline=curve_result(baseline_scores,reference,weights,'lower','Strata baseline',extent,abundance)
    warnings=['Straight segments join tied-score groups; an interpolated quantity-match star may not be an attainable threshold.']
    bootstrap=None
    if d.bootstrap_reps and d.design=='census':fail('A complete census has no sampling uncertainty. Disable bootstrap for census TOC results.')
    if d.bootstrap_reps:
        if d.bootstrap_reps<100:fail('Use 100–1,000 bootstrap replicates or disable confidence intervals.')
        ids=ids if d.design=='strat' else ['all']*n
        populations=sizes if d.design=='strat' else {'all':extent}
        blocks=None
        if d.block_column:
            if d.block_column not in columns:fail('Select an existing spatial-block column.')
            blocks=[row[d.block_column] for _,row in records]
        groups=groups_for_bootstrap(ids,blocks)
        bootstrap=bootstrap_curves(curves,baseline,scores,baseline_scores if baseline else None,reference,ids,populations,groups,extent,d.bootstrap_reps,d.seed,warnings)
    else:warnings.append('Point estimates only. Enable bootstrap to estimate TOC confidence bands and AUC intervals.')
    if d.design=='strat' and any(s['samples']<2 for s in strata): warnings.append('At least one stratum has only one observation; inspect the sampling design carefully.')
    return dict(observations=n,design=d.design,extent=extent,abundance=abundance,prevalence=abundance/extent,strata=strata,curves=curves,strata_baseline=baseline,uniform_auc=.5,warnings=warnings,reference=SOURCE,software_reference=SOFTWARE_REFERENCE,bootstrap=bootstrap)

def bootstrap_curves(curves,baseline,scores,baseline_scores,reference,strata,populations,groups,extent,reps,seed,warnings):
    targets=list(curves)+([baseline] if baseline else [])
    values=list(scores)+([baseline_scores] if baseline else [])
    cached=[]
    for c,s in zip(targets,values):
        s=np.asarray(s);order=np.argsort(s if c['direction']=='lower' else -s,kind='stable');v=s[order]
        end=np.r_[np.flatnonzero(v[1:]!=v[:-1]),len(order)-1]
        cached.append((order,end))
    grid=np.linspace(0,1,101);areas=[[] for _ in targets];bands=[[] for _ in targets];rng=np.random.default_rng(seed)
    for _ in range(reps):
        weights=draw_weights(rng,groups,populations,len(reference));p=float(np.sum(weights*reference));q=p/extent
        for j,(order,end) in enumerate(cached):
            x=np.r_[0,np.cumsum(weights[order])[end]]/extent
            y=np.r_[0,np.cumsum((weights*reference)[order])[end]]/extent
            x[-1]=1;y[-1]=q
            bands[j].append(np.interp(grid,x,y))
            if 0<q<1:
                integral=float(np.sum(np.diff(x)*(y[1:]+y[:-1])/2))
                areas[j].append(float(np.clip((integral-q*q/2)/(q*(1-q)),0,1)))
    for c,a,b in zip(targets,areas,bands):
        lo,hi=np.percentile(b,[2.5,97.5],axis=0)
        c['band']=dict(diagnosed_fraction=grid.tolist(),lower_hits_fraction=lo.tolist(),upper_hits_fraction=hi.tolist())
        c['auc_ci']=np.percentile(a,[2.5,97.5]).tolist() if len(a)>=max(50,reps//2) else None
        c['valid_auc_replicates']=len(a)
        if len(a)<reps:warnings.append(c['name']+': '+str(reps-len(a))+' bootstrap replicates had only one reference class; these are omitted from the AUC interval, but retained for curve bands.')
    method='spatial-block bootstrap within sampling strata' if any(len(units)<len(ids) for _,ids,units in groups) else 'paired-observation bootstrap within sampling strata'
    warnings.append('95% pointwise percentile bands (not simultaneous bands) and AUC intervals use '+method+'. Population sizes are held fixed; no finite-population correction is applied. Bands can cross the estimated-abundance parallelogram because reference abundance varies across replicates. Threshold tuning on these observations requires independent validation.')
    return dict(replicates=reps,seed=seed,method=method,confidence=.95)

def plot_toc(d):
    r=compute_toc(d);e=r['extent'];p=r['abundance'];scale=100/e if d.percent else 1
    ymax=max([p]+[max(c['band']['upper_hits_fraction'])*e for c in r['curves'] if d.show_bands and c.get('band')])
    with lock,plt.rc_context({'font.size':10,'axes.spines.top':False,'axes.spines.right':False}):
        fig,ax=plt.subplots(figsize=(d.width,d.height),layout='constrained')
        x=np.array([0,p,e-p,e]);x=np.unique(np.sort(x))
        lower=np.maximum(0,x-(e-p));upper=np.minimum(x,p)
        ax.fill_between(x*scale,upper*scale,ymax*scale,color='#e9e4df')
        ax.fill_between(x*scale,0,lower*scale,color='#e9e4df')
        ax.plot(x*scale,lower*scale,color='#806c5c',lw=.8)
        ax.plot(x*scale,upper*scale,color='#806c5c',lw=.8)
        if d.uniform: ax.plot([0,e*scale],[0,p*scale],'--',color='#806c5c',label='Uniform (AUC 0.5000)')
        colors=['#007b78','#a74627','#bb8b21','#6253a2','#3571a1','#b14f76']
        all_curves=[(c,colors[i],'-') for i,c in enumerate(r['curves'])]
        if d.strata_baseline and r['strata_baseline']: all_curves.append((r['strata_baseline'],'#35271f',':'))
        for c,color,style in all_curves:
            pts=c['points'];xx=np.array([v['diagnosed'] for v in pts])*scale;yy=np.array([v['hits'] for v in pts])*scale
            label='%s (AUC %.4f)'%(c['name'],c['auc'])
            if c.get('auc_ci'):label+=' [%.4f, %.4f]'%tuple(c['auc_ci'])
            if d.show_bands and c.get('band'):
                band=c['band'];ax.fill_between(np.asarray(band['diagnosed_fraction'])*e*scale,np.asarray(band['lower_hits_fraction'])*e*scale,np.asarray(band['upper_hits_fraction'])*e*scale,color=color,alpha=.13)
            ax.plot(xx,yy,style,color=color,lw=1.8,label=label)
            if len(pts)<=100: ax.plot(xx,yy,'.',color=color,ms=3)
            if d.stars: ax.plot(p*scale,c['quantity_match']['hits']*scale,'*',color='#b12932',ms=10,clip_on=False)
            if d.labels:
                for i in np.unique(np.linspace(1,len(pts)-1,min(8,len(pts)-1)).astype(int)):
                    ax.annotate(str(pts[i]['threshold']), (xx[i],yy[i]),xytext=(3,5),textcoords='offset points',fontsize=7,color=color)
        if not 0<=d.active<len(r['curves']): fail('Select a valid curve.')
        pts=r['curves'][d.active]['points']
        if not 0<=d.point<len(pts): fail('Select a valid threshold rank.')
        selected=pts[d.point];ax.plot(selected['diagnosed']*scale,selected['hits']*scale,'o',mfc='white',mec=colors[d.active],ms=7,zorder=6)
        ax.set_xlim(0,e*scale);ax.set_ylim(0,ymax*scale);ax.set_box_aspect(1)
        units='% of extent' if d.percent else d.units[:80]
        ax.set_xlabel('Diagnosed presence (Hits + False alarms)\n'+units,fontsize=9 if d.width<6 else 10);ax.set_ylabel('Hits ('+units+')')
        ax.set_title('Total Operating Characteristic',loc='left',weight='bold');ax.grid(alpha=.15);ax.set_axisbelow(True)
        ax.legend(loc='upper left',fontsize=8,framealpha=.9)
        fig.supxlabel('Liu & Pontius (2021) · doi:10.3390/rs13193922\nOriginal Python package: PyTOC · github.com/lazygis/pytoc\nPointwise bootstrap bands when enabled; quantity-match stars can be interpolated.',fontsize=7.5)
        buf=io.BytesIO();fig.savefig(buf,format=d.fmt,dpi=300,facecolor='white');plt.close(fig)
        return Response(buf.getvalue(),media_type='image/png' if d.fmt=='png' else 'image/jpeg',headers={})
