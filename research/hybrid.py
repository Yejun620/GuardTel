"""Truth-free storage selection for a generator and private-input summaries."""
import io,json
import numpy as np
from research.marginals import answer_marginals


def serialize_summary(summary):
    out=io.BytesIO();np.savez_compressed(out,counts=summary['counts'],sums=summary['sums']);return out.getvalue()


def metadata_bytes(base,selected,candidates):
    meta=dict(base)
    meta['summaries']={k:{'file':k+'.npz','fields':candidates[k]['fields']} for k in sorted(selected)}
    return (json.dumps(meta,sort_keys=True,indent=2)+'\n').encode()


def select_summaries(candidates,blobs,edges,queries,generator_answers,base,model_bytes,cap,strategy,seed):
    keys=sorted(candidates);scores={}
    for key in keys:
        discrepancy=0.
        for q,pred in zip(queries,generator_answers):
            ref=answer_marginals({key:candidates[key]},edges,q)['value']
            if ref is not None:
                scale=base['archive_rows_public']*(base['continuous_caps'][0] if q['aggregate']=='sum_bytes' else 1)
                discrepancy+=abs(ref-pred)/scale
        scores[key]=discrepancy/len(blobs[key])
    if strategy=='generator_only':order=[]
    elif strategy=='uniform':order=list(np.random.default_rng(seed).permutation(keys))
    elif strategy=='discrepancy':order=sorted(keys,key=lambda k:(-scores[k],k))
    else:raise ValueError('Unknown strategy')
    chosen=[]
    def size(selection):return model_bytes+len(metadata_bytes(base,selection,candidates))+sum(len(blobs[k]) for k in selection)
    if size([])>cap:return None,scores
    for key in order:
        if size(chosen+[key])<=cap:chosen.append(key)
    return chosen,scores


def predict_hybrid(selected,candidates,edges,queries,generator_answers):
    retained={k:candidates[k] for k in selected};answers=[];routes=[]
    for q,estimate in zip(queries,generator_answers):
        result=answer_marginals(retained,edges,q)
        answers.append(estimate if result['value'] is None else result['value'])
        routes.append('generator' if result['value'] is None else result['summary'])
    return answers,routes
