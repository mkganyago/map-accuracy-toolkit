"""Accuracy estimates from paired observations and their ORIGINAL sampling strata."""
import numpy as np
from collections import Counter
from . import engine
from .resampling import groups_for_bootstrap,draw_weights
class RecordInput(engine.Data):
    required = engine.Data.required + ('records','populations')
    defaults = dict(engine.Data.defaults, design='record-strat', stratum_field='stratum', block_field='', seed=42)
class RecordPlot(RecordInput):
    required = RecordInput.required
    defaults = dict(engine.Plot.defaults, **RecordInput.defaults)

def compute(d):
    raw,_=engine.validate(engine.Data(**{**d.model_dump(),'design':'srs'}))
    if d.mode=='change':raise engine.HTTPException(400,'Original-stratum validation is for accuracy assessment, not two-map temporal comparison.')
    if not d.records or len(d.records)>100000:raise engine.HTTPException(400,'Import 1–100,000 paired observations for this sampling design.')
    lookup={s:i for i,s in enumerate(d.names)};codes=[];strata=[];counts=np.zeros_like(raw)
    for r in d.records:
        if r.get('map_class') not in lookup or r.get('ref_class') not in lookup:raise engine.HTTPException(400,'Paired labels do not match the matrix classes. Reimport the observations.')
        pair=(lookup[r['map_class']],lookup[r['ref_class']]);codes.append(pair);counts[pair]+=1
        value=r.get(d.stratum_field)
        if value is None or str(value).strip()=='':raise engine.HTTPException(400,'Every paired observation needs its original sampling-stratum ID.')
        strata.append(str(value).strip())
    if not np.array_equal(counts,raw):raise engine.HTTPException(400,'The matrix differs from the paired observations. Restore or reimport the original observations before using their sampling strata.')
    if set(strata)!=set(d.populations):raise engine.HTTPException(400,'Provide a population size for every original sampling stratum. Unsampled population strata cannot be estimated; no extra strata are allowed.')
    populations={s:float(v) for s,v in d.populations.items()}
    if not all(np.isfinite(v) and v>0 for v in populations.values()):raise engine.HTTPException(400,'Sampling-stratum population sizes must be finite and positive, in consistent units.')
    total=sum(populations.values())
    if not np.isfinite(total):raise engine.HTTPException(400,'Rescale the population sizes.')
    sizes=Counter(strata);weights=np.array([populations[s]/sizes[s] for s in strata]);codes=np.array(codes);shape=raw.shape
    def evaluate(w):
        joint=np.zeros(shape);np.add.at(joint,(codes[:,0],codes[:,1]),w/total)
        p,R,C,cl,g=engine.metrics(joint,None,d.mode)
        if d.area:cl['Adjusted area']=C*d.area
        return p,R,C,cl,g
    p,R,C,cl,g=evaluate(weights);ci={};gc={};warnings=['Point estimates combine within-stratum paired counts using the ORIGINAL sampling-stratum population sizes. The strata need not equal the mapped classes.','The sampling design must be a probability design with suitable independent reference labels. No finite-population correction is applied.']
    if d.reps:
        if not 100<=d.reps<=1000:raise engine.HTTPException(400,'Use 100–1,000 bootstrap replicates for original-stratum estimates.')
        blocks=[str(r.get(d.block_field,'')).strip() for r in d.records] if d.block_field else None
        groups=groups_for_bootstrap(strata,blocks);rng=np.random.default_rng(d.seed);gg={k:[] for k in g};cc={k:[] for k in cl}
        for _ in range(d.reps):
            _,_,_,bc,bg=evaluate(draw_weights(rng,groups,populations,len(strata)))
            for k in gg:gg[k].append(bg[k])
            for k in cc:cc[k].append(bc[k])
        for k,a in gg.items():gc[k]=np.nanpercentile(a,[2.5,97.5])
        for k,a in cc.items():ci[k]=np.nanpercentile(a,[2.5,97.5],axis=0).T
        warnings.append('95% percentile intervals resample '+('spatial blocks' if blocks is not None else 'paired observations')+' within each original stratum, retaining population sizes; seed '+str(d.seed)+'. Cluster intervals are an approximation for within-block dependence, not a substitute for a full complex-survey estimator.')
    else:warnings.append('Enable bootstrap to obtain uncertainty intervals for this original-stratum analysis.')
    return engine.clean(dict(samples=len(strata),matrix=p,row_proportion=R,column_proportion=C,class_metrics=cl,overall=g,class_ci=ci,overall_ci=gc,warnings=warnings,sampling_strata=[dict(name=s,population=populations[s],samples=sizes[s],weight=populations[s]/sizes[s]) for s in populations],interval_method='within-stratum bootstrap'))

def plot(d):return engine.plot(engine.Plot(**{**d.model_dump(),'design':'srs'}),compute(d))

def descriptive_plot(d):
    base=engine.Data(**{**d.model_dump(),'reps':0})
    result=engine.compute(base);result['class_ci']={};result['overall_ci']={};result['interval_method']='not available for the declared design'
    return engine.plot(d,result)
