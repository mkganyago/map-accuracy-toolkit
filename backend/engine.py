from dataclasses import dataclass

class HTTPException(Exception):
    def __init__(self, status_code, detail):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)

@dataclass
class Response:
    body: bytes
    media_type: str
    headers: dict

from pydantic import BaseModel
import numpy as np
import csv, io, math, threading
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import patheffects
from scipy.stats import binomtest
lock=threading.Lock()
class Data(BaseModel):
    names:list[str]; matrix:list[list[float]]; design:str='srs'; weights:list[float]=[]; area:float|None=None; mode:str='accuracy'; reps:int=0
class Plot(Data):
    chart:str='heatmap'; palette:str='tab10'; fmt:str='png'; width:float=7; height:float=5; focus:int=0; font:float=10; show_intervals:bool=True
class Import(BaseModel):
    text:str; kind:str
class Plan(BaseModel):
    names:list[str]; weights:list[float]; anticipated:list[float]; target:float=.02; minimum:int=20; allocation:str='neyman'
class Records(BaseModel):
    records:list[dict]; reps:int=1000

def div(a,b):
    with np.errstate(divide='ignore',invalid='ignore'): return np.divide(a,b)
def clean(x):
    if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
    if isinstance(x,(list,tuple,np.ndarray)):return [clean(v) for v in x]
    if isinstance(x,(float,np.floating)):return float(x) if np.isfinite(x) else None
    if isinstance(x,np.integer):return int(x)
    return x

def validate(d):
    n=len(d.names); m=np.asarray(d.matrix,float)
    if not 2<=n<=100 or len(set(d.names))!=n or any(not x.strip() for x in d.names) or m.shape!=(n,n) or not np.isfinite(m).all() or (m<0).any() or m.sum()<=0 or (m!=np.floor(m)).any():raise HTTPException(400,'Use unique class names and a nonempty square matrix of nonnegative integer counts.')
    if m.sum()>1e12:raise HTTPException(400,'Sample count too large.')
    if d.mode not in ['accuracy','validation','change'] or d.design not in ['srs','strat']:raise HTTPException(400,'Unknown analysis mode or design.')
    w=None
    if d.design=='strat':
        w=np.asarray(d.weights,float)
        if w.shape!=(n,) or not np.isfinite(w).all() or (w<0).any() or w.sum()<=0 or ((w>0)&(m.sum(1)==0)).any() or ((w==0)&(m.sum(1)>0)).any():raise HTTPException(400,'Provide positive mapped area/pixel weights for every sampled stratum and samples for every positive-weight stratum.')
        w=w/w.sum()
    if d.area is not None and (not np.isfinite(d.area) or d.area<=0):raise HTTPException(400,'Total area must be positive.')
    return m,w

def metrics(m,w,mode):
    r=m.sum(1); p=m/m.sum() if w is None else np.divide(m,r[:,None],out=np.zeros_like(m,dtype=float),where=r[:,None]>0)*w[:,None]
    R=p.sum(1); C=p.sum(0); D=p.diagonal(); oa=D.sum(); pe=R@C
    omission=C-D; commission=R-D; q=abs(C-R); e=2*(np.minimum(p,p.T).sum(1)-D); s=np.maximum(0,omission+commission-q-e)
    cls={'Quantity':q,'Exchange':e,'Shift':s,'Quantity intensity':div(q,omission+commission),'Exchange intensity':div(e,omission+commission),'Shift intensity':div(s,omission+commission)}
    g={'Quantity':q.sum()/2,'Exchange':e.sum()/2,'Shift':s.sum()/2,'Allocation':(e+s).sum()/2}
    if mode=='change':
        cls.update({'Persistence':D,'Gross gain':omission,'Gross loss':commission,'Net change':C-R,'Gross change':omission+commission,'Gain intensity':div(omission,C),'Loss intensity':div(commission,R)})
        g.update({'Persistence':oa,'Total change':1-oa})
    else:
        ua=div(D,R); pa=div(D,C); f1=div(2*D,R+C); iou=div(D,R+C-D)
        cls.update({'User accuracy':ua,'Producer accuracy':pa,'Commission error':1-ua,'Omission error':1-pa,'F1':f1,'IoU':iou,'Specificity':div(1-R-C+D,1-C),'Adjusted proportion':C,'Agreement':D,'Omission disagreement':omission,'Commission disagreement':commission})
        g.update({'Overall accuracy':oa,'Kappa':div(oa-pe,1-pe),'MCC':div(oa-pe,np.sqrt(max(0,(1-R@R)*(1-C@C)))),'Macro F1':np.nanmean(f1),'Balanced accuracy':np.nanmean(pa),'Mean IoU':np.nanmean(iou)})
    return p,R,C,cls,g

def wilson(p,n):
    if n<=0 or not np.isfinite(p):return [np.nan,np.nan]
    z=1.95996398454; den=1+z*z/n; c=(p+z*z/(2*n))/den; h=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/den;return [max(0,c-h),min(1,c+h)]
def normal(p,v):
    if not np.isfinite(v) or not np.isfinite(p):return [np.nan,np.nan]
    h=1.95996398454*np.sqrt(max(0,v));return [max(0,p-h),min(1,p+h)]

def compute(d):
    m,w=validate(d); p,R,C,cls,g=metrics(m,w,d.mode); r=m.sum(1); c=m.sum(0); n=len(r); ci={}; gc={}; warnings=[]
    if d.mode!='change':
        ua=cls['User accuracy'];pa=cls['Producer accuracy'];
        if w is None:
            ci['User accuracy']=[wilson(x,k) for x,k in zip(ua,r)];ci['Producer accuracy']=[wilson(x,k) for x,k in zip(pa,c)];gc['Overall accuracy']=wilson(g['Overall accuracy'],m.sum());ci['Adjusted proportion']=[wilson(x,m.sum()) for x in C]
        else:
            a=np.divide(m,r[:,None],out=np.zeros_like(m,dtype=float),where=r[:,None]>0); v=np.zeros_like(m); valid=(w>0)&(r>1);v[valid]=w[valid,None]**2*a[valid]*(1-a[valid])/(r[valid,None]-1);v[(w>0)&(r<=1)]=np.nan
            ci['User accuracy']=[normal(ua[i],div(ua[i]*(1-ua[i]),r[i]-1)) if r[i]>1 else [np.nan,np.nan] for i in range(n)]
            gc['Overall accuracy']=normal(g['Overall accuracy'],np.trace(v));ci['Adjusted proportion']=[normal(C[i],v[:,i].sum()) for i in range(n)];ci['Producer accuracy']=[]
            for j in range(n):
                var=( (1-pa[j])**2*v[j,j]+pa[j]**2*np.delete(v[:,j],j).sum())/C[j]**2 if C[j]>0 else np.nan;ci['Producer accuracy'].append(normal(pa[j],var))
            warnings.append('Stratified normal intervals assume independent random samples within map-class strata; no finite population correction. Boundary estimates can yield zero-width intervals.')
        for error,key in [('Commission error','User accuracy'),('Omission error','Producer accuracy')]:ci[error]=[[1-b,1-a] for a,b in ci[key]]
        if d.area:cls['Adjusted area']=C*d.area;ci['Adjusted area']=np.asarray(ci['Adjusted proportion'])*d.area
        if d.reps:
            if not 100<=d.reps<=5000:raise HTTPException(400,'Bootstrap replicates must be 100–5000.')
            rng=np.random.default_rng(42); gg={k:[] for k in g};cc={k:[] for k in cls if k!='Adjusted area'}
            for _ in range(d.reps):
                b=rng.multinomial(int(m.sum()),(m/m.sum()).ravel()).reshape(m.shape) if w is None else np.array([rng.multinomial(int(k),row/k) if k else np.zeros(n) for k,row in zip(r,m)])
                _,_,_,bc,bg=metrics(b,w,d.mode)
                for k in gg:gg[k].append(bg[k])
                for k in cc:cc[k].append(bc[k])
            for k,x in gg.items():
                if k not in gc:gc[k]=np.nanpercentile(x,[2.5,97.5])
            for k,x in cc.items():
                if k not in ci:ci[k]=np.nanpercentile(x,[2.5,97.5],axis=0).T
            warnings.append('Percentile bootstrap uses independent samples (within strata when weighted); seed 42. Undefined replicate metrics are omitted.')
    else:warnings.append('Temporal comparisons describe observed transitions, not validation accuracy. Intensities are per interval, not annualised.')
    return clean({'samples':m.sum(),'matrix':p,'row_proportion':R,'column_proportion':C,'class_metrics':cls,'overall':g,'class_ci':ci,'overall_ci':gc,'warnings':warnings})
def calculate(d:Data):return compute(d)
def load(d:Import):
    try:
        rows=list(csv.reader(io.StringIO(d.text.lstrip('\ufeff')),delimiter='\t' if '\t' in d.text.splitlines()[0] else ','));rows=[r for r in rows if any(x.strip() for x in r)];rows=[[x.strip() for x in r] for r in rows]
        if d.kind=='pairs':
            h=rows[0]; assert 'map_class' in h and 'ref_class' in h,'Required headers: map_class, ref_class';assert all(len(r)==len(h) for r in rows[1:]),'Invalid row length';rs=[dict(zip(h,r)) for r in rows[1:]];assert rs and all(r['map_class'] and r['ref_class'] for r in rs),'Missing class values';names=sorted({r[k] for r in rs for k in ('map_class','ref_class','model_b') if r.get(k)});m=np.zeros((len(names),len(names)),int)
            for r in rs:m[names.index(r['map_class']),names.index(r['ref_class'])]+=1
            return {'names':names,'matrix':m.tolist(),'records':rs}
        names=rows[0][1:]; assert len(rows)==len(names)+1 and all(len(r)==len(names)+1 for r in rows[1:]),'Expected labeled square matrix (header plus row labels).';assert [r[0] for r in rows[1:]]==names,'Row and column labels must match in order.';m=[[float(x) for x in r[1:]] for r in rows[1:]];validate(Data(names=names,matrix=m));return {'names':names,'matrix':m,'records':[]}
    except Exception as e:raise HTTPException(400,str(e) or 'Invalid CSV')
def plan(d:Plan):
    w=np.asarray(d.weights,float);u=np.asarray(d.anticipated,float)
    if len(w)!=len(d.names) or w.shape!=u.shape or not np.isfinite(w).all() or not np.isfinite(u).all() or (w<=0).any() or (u<0).any() or (u>1).any() or not 0<d.target<1 or d.minimum<2:raise HTTPException(400,'Invalid planning inputs.')
    w=w/w.sum();s=np.sqrt(u*(1-u));a={'equal':np.ones(len(w)),'proportional':w,'neyman':w*s}.get(d.allocation)
    if a is None:raise HTTPException(400,'Unknown allocation')
    a=a/a.sum() if a.sum() else w;positive=a>0; total=np.sum((w[positive]*s[positive])**2/a[positive])/d.target**2;ni=np.maximum(d.minimum,np.ceil(total*a)).astype(int);se=np.sqrt(np.sum(w*w*s*s/ni));return clean({'allocation':ni,'total':ni.sum(),'se':se,'margin':1.96*se})
def compare(d:Records):
    rs=d.records
    if not rs or not 100<=d.reps<=5000 or any(not r.get('ref_class') or not r.get('map_class') for r in rs):raise HTTPException(400,'Import paired sample records first.')
    a=np.array([r['map_class']==r['ref_class'] for r in rs]); paired=all(r.get('model_b') for r in rs);b=np.array([r.get('model_b')==r['ref_class'] for r in rs]);blocks=all(r.get('block_id') for r in rs);rng=np.random.default_rng(42);out={'model_a':a.mean()};
    if paired:
        x=int((a&~b).sum());y=int((~a&b).sum());out.update(model_b=b.mean(),difference=a.mean()-b.mean(),mcnemar_p=binomtest(x,x+y,.5).pvalue if x+y else 1)
        names=sorted({r[k] for r in rs for k in ('map_class','ref_class','model_b')});lookup={k:i for i,k in enumerate(names)}
        for tag,key in [('A','map_class'),('B','model_b')]:
            m=np.zeros((len(names),len(names)),float)
            for r in rs:m[lookup[r[key]],lookup[r['ref_class']]]+=1
            _,_,_,_,g=metrics(m,None,'accuracy')
            for k in ['Kappa','MCC','Macro F1','Balanced accuracy','Mean IoU','Quantity','Exchange','Shift']:out[f'Model {tag} — {k}']=g[k]
    groups=[np.where(np.array([r['block_id'] for r in rs])==k)[0] for k in sorted({r['block_id'] for r in rs})] if blocks else [];draw=[];delta=[]
    if blocks and len(groups)<2:raise HTTPException(400,'At least two spatial blocks are required.')
    for _ in range(d.reps):
        idx=np.concatenate([groups[j] for j in rng.integers(len(groups),size=len(groups))]) if blocks else rng.integers(len(rs),size=len(rs));draw.append(a[idx].mean());delta.append(a[idx].mean()-b[idx].mean())
    out.update(method='Spatial block bootstrap' if blocks else 'Paired sample bootstrap',model_a_ci=np.percentile(draw,[2.5,97.5]),difference_ci=np.percentile(delta,[2.5,97.5]) if paired else None);return clean(out)
def draw_accuracy_profile(d, ax, colors, analysis=None):
    """Grouped estimates with optional exact CI endpoints at each bar's y position.

    CI whiskers are centred on the interval midpoint, not forced to include the
    estimate: a percentile interval need not contain the original F1 estimate.
    """
    if d.show_intervals:
        result=analysis if analysis is not None else compute(Data(**d.model_dump()))
        cls=result['class_metrics']; intervals=result['class_ci']
    else:
        m,w=validate(d); cls=analysis['class_metrics'] if analysis is not None else metrics(m,w,d.mode)[3]; intervals={}
    y=np.arange(len(d.names)); h=.25
    for j,key in enumerate(['User accuracy','Producer accuracy','F1']):
        values=np.asarray(cls[key],dtype=float)*100
        positions=y+(j-1)*h
        label=key if d.width>=5 else ['UA','PA','F1'][j]
        ax.barh(positions,values,height=h,label=label,color=colors[j%len(colors)])
        if key not in intervals: continue
        ci=np.asarray(intervals[key],dtype=float)*100
        finite=np.isfinite(values)&np.isfinite(ci).all(axis=1)
        if not finite.any(): continue
        low,high=ci[finite,0],ci[finite,1]; midpoint=(low+high)/2
        artist=ax.errorbar(midpoint,positions[finite],xerr=np.array([midpoint-low,high-midpoint]),fmt='none',ecolor='#35271f',elinewidth=1.2,capsize=3,capthick=1.2,zorder=4)
        for line in list(artist[1])+list(artist[2]):
            line.set_path_effects([patheffects.withStroke(linewidth=2.8,foreground='white')])
    ax.set_yticks(y); ax.set_yticklabels(d.names); ax.invert_yaxis(); ax.set_xlim(0,100)
    xlabel='Accuracy (%)'
    if d.show_intervals:
        if analysis is not None:
            xlabel+='\n95% CI: '+analysis.get('interval_method','sampling intervals') if analysis.get('class_ci') else '\nConfidence intervals unavailable for this sampling design.'
        elif d.reps:
            xlabel+='\n95% CI: UA/PA analytical; F1 bootstrap.' if d.width>=5 else '\n95% CI: UA/PA analytical;\nF1 bootstrap.'
        else:
            xlabel+='\n95% CI: UA/PA; F1 CI requires bootstrap.' if d.width>=5 else '\n95% CI: UA/PA.\nF1 CI requires bootstrap.'
    ax.set_xlabel(xlabel)
    ax.legend(loc='lower left',bbox_to_anchor=(0,1.02),ncol=3,frameon=False,fontsize=max(6,d.font-2))
    ax.grid(axis='x',alpha=.2); ax.set_axisbelow(True)

def plot(d:Plot, analysis=None):
    if d.fmt not in ['png','jpeg'] or not 3<=d.width<=16 or not 3<=d.height<=16 or not 6<=d.font<=24 or d.palette not in plt.colormaps():raise HTTPException(400,'Invalid plot settings.')
    m,w=validate(d);p,R,C,cl,g=metrics(m,w,d.mode);
    if analysis is not None:p=np.asarray(analysis['matrix'],float);R=p.sum(1);C=p.sum(0);cl=analysis['class_metrics'];g=analysis['overall']
    names=d.names;f=min(max(d.focus,0),len(names)-1);other=[i for i in range(len(names)) if i!=f];diag=p.diagonal();gain=C-diag;loss=R-diag;temporal=d.mode=='change';
    accuracy_only=['accuracy','intervals','area','sources','category_sources'];change_only=['gainloss','gain_uniform','loss_uniform','transition']
    if (temporal and d.chart in accuracy_only) or (not temporal and d.chart in change_only):raise HTTPException(400,'Chart incompatible with analysis mode.')
    with lock,plt.rc_context({'font.size':d.font,'axes.spines.top':False,'axes.spines.right':False,'figure.facecolor':'white'}):
        fig,ax=plt.subplots(figsize=(d.width,d.height),layout='constrained');cmap=plt.get_cmap(d.palette);colors=cmap(np.linspace(.08,.9,max(3,len(names))))
        def bars(labels,series,stack=False):
            y=np.arange(len(labels));left=np.zeros(len(labels));h=.75/max(1,len(series));
            for j,(label,v) in enumerate(series):
                v=np.asarray(v)*100;ax.barh(y if stack else y+(j-(len(series)-1)/2)*h,v,left=left if stack else None,height=.65 if stack else h,label=label,color=colors[j%len(colors)]);left+=np.nan_to_num(v) if stack else 0
            ax.set_yticks(y,labels);ax.invert_yaxis();ax.set_xlabel('Percent (%)');ax.legend(loc='best',fontsize='small',frameon=False);ax.grid(axis='x',alpha=.2);ax.set_axisbelow(True)
        key=d.chart
        if key=='heatmap':
            source=p if analysis is not None else m;a=np.divide(source,source.sum(1)[:,None],out=np.zeros_like(source),where=source.sum(1)[:,None]>0)*100;im=ax.imshow(a,cmap='viridis' if d.palette in ['tab10','tab20','Set2','Dark2','Paired','colorblind'] else d.palette,vmin=0,vmax=100);ax.set_xticks(range(len(names)),names,rotation=40,ha='right');ax.set_yticks(range(len(names)),names);ax.set_xlabel('Time 2' if temporal else 'Reference class');ax.set_ylabel('Time 1' if temporal else 'Mapped class');fig.colorbar(im,ax=ax,label='Row percentage (%)');
            if len(names)<=15:
                for i in range(len(names)):
                    for j in range(len(names)):ax.text(j,i,f'{a[i,j]:.1f}',ha='center',va='center',color='black' if np.dot(im.cmap(im.norm(a[i,j]))[:3],[.2126,.7152,.0722])>.48 else 'white',fontsize=max(6,d.font-1))
        elif key=='components':bars(['Overall'],[(k,[g[k]]) for k in ['Quantity','Exchange','Shift']],True)
        elif key=='category_components':bars(names,[(k,cl[k]) for k in ['Quantity','Exchange','Shift']],True)
        elif key=='component_intensity':bars(names,[(k,cl[k]) for k in ['Quantity intensity','Exchange intensity','Shift intensity']],True)
        elif key=='accuracy':draw_accuracy_profile(d,ax,colors,analysis)
        elif key=='area':bars(names,[('Mapped',R),('Adjusted',C)])
        elif key=='sources':bars(['Commission','Omission'],[(name,[loss[i],gain[i]]) for i,name in enumerate(names)],True)
        elif key=='category_sources':bars(names,[('Omission',gain),('Agreement',diag),('Commission',loss)],True)
        elif key=='category_intensity':bars(names,[('Loss' if temporal else 'Commission',div(loss,R)),('Gain' if temporal else 'Omission',div(gain,C))])
        elif key=='gainloss':bars(names,[('Persistence',diag),('Gross gain',gain),('Gross loss',loss)])
        elif key=='gain_uniform':bars([names[i] for i in other],[('Observed',p[other,f]),('Uniform gain',div(gain[f]*R[other],1-R[f]))])
        elif key=='loss_uniform':bars([names[i] for i in other],[('Observed',p[f,other]),('Uniform loss',div(loss[f]*C[other],1-C[f]))])
        elif key=='transition':bars([names[i] for i in other],[('Observed',div(p[other,f],R[other])),('Uniform',np.repeat(div(gain[f],1-R[f]),len(other)))])
        elif key=='intervals':
            result=analysis if analysis is not None else compute(Data(**{**d.model_dump(),'reps':0}));y=np.arange(len(names));
            for j,k in enumerate(['User accuracy','Producer accuracy']):
                v=np.array(cl[k],float);ci=np.array(result['class_ci'][k],float);ax.errorbar(v*100,y+(j-.5)*.22,xerr=np.maximum(0,np.array([v-ci[:,0],ci[:,1]-v])*100),fmt='o',capsize=3,label=k,color=colors[j]);
            ax.set_yticks(y,names);ax.invert_yaxis();ax.set_xlim(0,100);ax.set_xlabel('Accuracy (%) · 95% CI');ax.legend(frameon=False);ax.grid(axis='x',alpha=.2)
        else:plt.close(fig);raise HTTPException(400,'Unknown figure')
        ax.set_title(('Accuracy profile'+(' · 95% CI' if d.show_intervals and (analysis is None or analysis.get('class_ci')) else '') if key=='accuracy' else key.replace('_',' ').capitalize()) + (f' · {names[f]}' if key in ['transition','gain_uniform','loss_uniform'] else ''),loc='left',weight='bold',pad=32 if key=='accuracy' else 6);buf=io.BytesIO();fig.savefig(buf,format=d.fmt,dpi=300,facecolor='white');plt.close(fig);return Response(buf.getvalue(),media_type='image/png' if d.fmt=='png' else 'image/jpeg',headers={'Content-Disposition':f'inline; filename="{key}_300dpi.{"jpg" if d.fmt=="jpeg" else "png"}"'})
