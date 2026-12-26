"""Array-only format for the fitted activity classifier. No pickle or remote code."""
import numpy as np
from scipy.special import softmax
from scipy.ndimage import uniform_filter1d


def pack(model,setting,c):
    if setting['model']=='rule':
        return {'thresholds':np.asarray(c['baseline_speeds'])}
    out={'classes':model.classes_}
    if setting['model']=='logit':
        scale,regression=model.steps[0][1],model.steps[1][1]
        out.update(mean=scale.mean_,scale=scale.scale_,map=regression.coef_,intercept=regression.intercept_)
        return out
    if setting['model']!='trees':
        raise ValueError('Unknown classifier')
    offsets=[]
    features=[]
    values=[]
    thresholds=[]
    low=[]
    high=[]
    depth=0
    for estimator in model.estimators_:
        tree=estimator.tree_
        depth=max(depth,tree.max_depth)
        offset=len(features)
        offsets.append(offset)
        features.extend(tree.feature)
        thresholds.extend(tree.threshold)
        low.extend(np.where(tree.children_left>=0,tree.children_left+offset,-1))
        high.extend(np.where(tree.children_right>=0,tree.children_right+offset,-1))
        hist=tree.value[:,0,:]
        values.append(hist/hist.sum(axis=1,keepdims=True))
    out.update(roots=np.asarray(offsets),depth=np.array(depth),feature=np.asarray(features),
               threshold=np.asarray(thresholds),left=np.asarray(low),right=np.asarray(high),votes=np.vstack(values))
    return out


def estimate(model,x,width):
    if not (np.isfinite(x).all() and len(x)):
        raise ValueError('A nonempty finite signal is required')
    if 'thresholds' in model:
        return np.digitize(x,model['thresholds'])
    if 'map' in model:
        z=(x-model['mean'])/model['scale']
        logits=z@model['map'].T+model['intercept']
        if logits.shape[1]==1:
            logits=np.column_stack((np.zeros(len(x)),logits))
        probabilities=softmax(logits,axis=1)
    else:
        signals=np.asarray(x,dtype=np.float32)
        node=np.broadcast_to(model['roots'],(len(x),len(model['roots']))).copy()
        for _ in range(int(model['depth'])):
            sample,tree=np.nonzero(model['left'][node]>=0)
            if not len(sample):
                break
            active=node[sample,tree]
            test=signals[sample,model['feature'][active]]<=model['threshold'][active]
            node[sample,tree]=np.where(test,model['left'][active],model['right'][active])
        if np.any(model['left'][node]>=0):
            raise ValueError('Truncated tree')
        probabilities=model['votes'][node].mean(axis=1)
    probs=uniform_filter1d(probabilities,width,axis=0,mode='nearest')
    return model['classes'][np.argmax(probs,axis=1)]


def validate(model,items,setting,c,reference):
    matched=0
    for item in items:
        x=item['signals'][setting['signal']]
        got=estimate(model,x,c['smooth'])
        if not np.array_equal(reference(item),got):
            raise ValueError('Changed decisions after export in '+item['name'])
        matched+=len(got)
    return matched
