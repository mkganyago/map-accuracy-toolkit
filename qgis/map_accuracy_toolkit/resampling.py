"""Paired, within-stratum or within-stratum cluster bootstrap counts."""
import numpy as np
from .engine import HTTPException

def groups_for_bootstrap(strata, blocks=None):
    strata=np.asarray(strata,dtype=str)
    groups=[]
    if blocks is not None:
        blocks=np.asarray(blocks,dtype=str)
        if np.any(blocks==''):raise HTTPException(400,'Every observation needs a nonempty spatial block ID.')
        membership={}
        for s,b in zip(strata,blocks):
            if b in membership and membership[b]!=s:raise HTTPException(400,'A spatial block spans several sampling strata. Supply block IDs nested within strata or use a suitable external survey estimator.')
            membership[b]=s
    for s in dict.fromkeys(strata):
        ids=np.flatnonzero(strata==s)
        units=ids.reshape(-1,1) if blocks is None else [ids[blocks[ids]==b] for b in dict.fromkeys(blocks[ids])]
        if len(units)<2:raise HTTPException(400,'Confidence intervals need at least two observations (or spatial blocks) in every sampling stratum. Disable bootstrap for point estimates only.')
        groups.append((s,ids,units))
    return groups

def draw_weights(rng,groups,populations,n):
    weights=np.zeros(n)
    for s,ids,units in groups:
        draw=rng.multinomial(len(units),np.full(len(units),1/len(units)))
        if len(units)==len(ids):weights[ids]=draw
        else:
            for k,unit in zip(draw,units):
                if k:weights[unit]=k
        weights[ids]*=populations[s]/weights[ids].sum()
    return weights
