"""Constrained, offline retargeting. Never use the output to score a forecast."""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.sparse import diags, csr_matrix
from scipy.sparse.linalg import spsolve


def intervals(bits):
    # Half-open, contiguous runs of a boolean signal.
    return np.flatnonzero(np.diff(np.pad(np.asarray(bits,dtype=int),(1,1)))).reshape(-1,2)


def constrain(x,d,down,p,eps):
    """Assign one world anchor per run, plus one unknown for each free sample.

    Minimize squared deviation from desired relative positions plus squared
    second differences. Reconstruct each loaded offset as world + root.
    A stationary point then stays fixed through acceleration and stopping.
    """
    n=len(x)
    if not (len(d)==len(down)==n and n>2 and np.isfinite(x).all() and
            np.isfinite(d).all() and (np.diff(d)>=0).all()):
        raise ValueError('The root trajectory must be ordered and finite')
    bound=p['reach']
    mapping=np.arange(n)
    base=np.zeros(n)
    for start,stop in intervals(down):
        mapping[start:stop]=start
        base[start:stop]=d[start:stop]-(d[start]+d[stop-1])/2
    _,column=np.unique(mapping,return_inverse=True)
    size=1+column.max()
    A=csr_matrix((np.ones(n),(np.arange(n),column)),shape=(n,size))
    diff=diags([1.,-2.,1.],[0,1,2],shape=(n-2,n),format='csr')
    curvature=diff@A
    Q=(A.T@A+p['curvature']*curvature.T@curvature).tocsc()
    b=A.T@(x-base)-p['curvature']*curvature.T@(diff@base)
    # A shared variable must stay in the intersection of all member bounds.
    low,high=np.full(size,-np.inf),np.full(size,np.inf)
    np.maximum.at(low,column,-bound-base)
    np.minimum.at(high,column,bound-base)
    if np.any(low>high+eps):
        raise ValueError('Planted interval exceeds the allowed reach')
    free=np.ones(size,dtype=bool)
    z=np.zeros(size)
    while free.any():
        ids=np.flatnonzero(free)
        v=spsolve(Q[ids,:][:,ids],(b-Q@z)[ids])
        active=(v<low[ids])|(v>high[ids])
        if not active.any():
            z[ids]=v
            break
        lock=ids[active]
        z[lock]=np.clip(v[active],low[lock],high[lock])
        free[lock]=False
    result=A@z+base
    if not np.isfinite(result).all() or np.max(np.abs(result))>bound+eps:
        raise ValueError('Constraint solve failed')
    for start,stop in intervals(down):
        if np.ptp(result[start:stop]-d[start:stop])>eps:
            raise ValueError('Contact drift')
    return result


def projected(frames,s,p,settings):
    """Contact proposals from a varying gait clock and observed action mix."""
    g=s['gait']
    flow=settings['dynamics']['flow']
    count=settings['replay']['retarget']['sides']
    pack=[]
    for f in frames:
        slow=f['walk']
        duty=flow['trotDuty']+slow*(flow['walkDuty']-flow['trotDuty'])
        left=[]
        for i in range(count*2):
            offset=(.5+slow*(g['walkPhase']-.5) if i<count else 0)+(i%count)/count
            phase=(f['phase']-offset+duty/2)%1
            u=np.clip((phase-duty)/(1-duty),0,1)
            ramp=u**3*(10+u*(-15+6*u))
            x=(phase-duty/2-ramp)*f['step']
            y=p['clearance']*g['clearance']*np.sin(u*np.pi)**2
            left.append([x*f['energy'],y*f['energy'],phase<duty or f['energy']<p['minEnergy']])
        pack.append(left)
    return np.asarray(pack)


def solve(clip,settings,kind):
    cfg=settings['replay']['retarget']
    p=cfg[kind]
    frames=clip['frames']
    d=np.array([f['distance'] for f in frames])
    profile=settings['profiles'][clip['species']]
    if kind=='capture':
        raw=np.array([[[v['offset'],v['height'],v['down']] for v in f['limbs']] for f in frames])
    else:
        raw=projected(frames,profile,p,settings)
    out=[[] for f in frames]
    labels=[]
    for leg in range(raw.shape[1]):
        x,y,down=raw[:,leg,:].T
        down=down.astype(bool)
        initial=down.copy()
        for start,stop in intervals(~down):
            if stop-start<p['minSwing']:
                down[start:stop]=True
        for start,stop in intervals(down):
            if stop-start<p['minContact']:
                down[start:stop]=False
                continue
            # Never extend a leg to follow an implausibly long tracked stance.
            while d[stop-1]-d[start]>2*p['reach']:
                if x[start]<-x[stop-1]:
                    down[start]=False
                    start+=1
                else:
                    stop-=1
                    down[stop]=False
        offset=constrain(x,d,down,p,cfg['limit'])
        height=gaussian_filter1d(y,p['smooth'],mode='nearest')
        height[down]=0
        height[~down]=np.maximum(height[~down],p['gap'])
        progress=np.zeros(len(d))
        for state in (down,~down):
            for start,stop in intervals(state):
                progress[start:stop]=(np.arange(stop-start)+.5)/(stop-start)
        labels.append({'observedDown':int(initial.sum()),'retainedDown':int(down.sum()),
          'changes':int((initial!=down).sum()),'rmsOffsetChange':float(np.sqrt(np.mean((x-offset)**2)))})
        for i,targets in enumerate(out):
            targets.append(dict(offset=offset[i],down=bool(down[i]),height=height[i],progress=progress[i]))
    for f,limbs in zip(frames,out):
        f['limbs']=limbs
    clip['support']=dict(kind=kind,adjustments=labels)
    clip['detail']+=' Contact intervals share fixed ground points. The offline animation uses neighboring frames to smooth them.'
    return clip
