"""Project paired support sites while preserving the measured body clock.

The two principal variants share the same center track, contact schedule,
swing heights and head pose. Only the world targets of the feet change.
A foot in stance has a constant longitudinal anchor. The guided swing
uses the shortest smooth interpolation with zero endpoint acceleration.
"""
from collections import defaultdict
from statistics import median
from math import sin, pi
from . import trail
from tools.settings import configure, ROOT, read
from tools.marks import load


def clamp(v,a=0.,b=1.):
    return max(a,min(b,v))


def ease(q):
    q=clamp(q)
    return q**3*(10+q*(6*q-15))


def window(i,edges):
    return ease((i-edges[0])/(edges[1]-edges[0]))


def calibrate(t,c,profile,track,rows):
    """Estimate one camera scale and registration distance from the early pass."""
    labels=load(c['calibration'])
    if not labels or any(not t['first']<=r['frame']<=t['fitEnd'] for r in labels):
        raise ValueError('The body calibration requires only the first pass')
    z=profile['tail']['base'][2]
    span=z-profile['neck']['origin'][2]-profile['nose']['center'][2]
    widths=[r['nose_x']-r['tail_x'] for r in labels]
    if min(widths)<=0 or span<=0 or t['heading']!=1:
        raise ValueError('Check the source direction')
    scale=median(widths)/span
    reference=median(r['tail_x']+w*z/span-track[r['frame']]['center'][0] for r,w in zip(labels,widths,strict=True))
    early=trail.compare([r for r in rows if r['last']<=t['fitEnd']])
    if any(r['interval']!='early' for r in early):
        raise ValueError('Unexpected calibration interval')
    gap=median(r['pan'] for r in early)/scale
    return dict(span=span,scale=scale,bias=reference,gap=gap,pairs=[r['pair'] for r in early])


def value(points,i):
    keys=sorted(points)
    a=max((j for j in keys if j<=i),default=keys[0])
    b=min((j for j in keys if j>=i),default=keys[-1])
    return points[a] if a==b else points[a]+(points[b]-points[a])*(i-a)/(b-a)


def geometry(t,c,profile,track,cal):
    # Body marks are covariates throughout. Do not estimate magnification
    # from the gap between toes or from the foreshortened face at the stop.
    labels=load(c['calibration'])+load(c['scaleLabels'])
    if labels[0]['frame']!=t['first'] or labels[-1]['frame']!=t['last']:
        raise ValueError('The full pass must have a position fix at each end')
    widths={r['frame']:(r['nose_x']-r['tail_x'])/cal['span'] for r in labels
            if r['frame']<=t['fitEnd'] and r['nose_x'] is not None or r['frame']>=c['restart']}
    times=sorted(widths)
    w=c['scaleRadius']
    filtered={i:median(widths[k] for k in times[max(0,j-w):j+w+1]) for j,i in enumerate(times)}
    scale={i:value(filtered,i) for i in track}
    base=profile['tail']['base'][2]
    marks={r['frame']:r['tail_x']-track[r['frame']]['pan'][0]+base*scale[r['frame']] for r in labels}
    origin={i:value(marks,i) for i in track}
    return origin,scale


def body_path(t,c,track,profile,cal):
    lo,hi=t['first'],t['last']
    a,b=t['pause']
    kernel=c['smooth']
    if not sum(kernel) or len(kernel)%2!=1 or min(kernel)<0:
        raise ValueError('Invalid path kernel')
    # The reference point lives in the same panning-camera frame as the toes.
    x,scales=geometry(t,c,profile,track,cal)
    width=len(kernel)//2
    for _ in range(c['repeats']):
        def extend(i):
            edge=clamp(i,lo,hi)
            return x[edge] if i==edge else 2*x[edge]-x[2*edge-i]
        x={i:sum(w*extend(i+j-width) for j,w in enumerate(kernel))/sum(kernel) for i in x}
    stop=median(x[i] for i in range(a,b+1))
    for i in range(a,b+1):
        x[i]=stop
    for i in range(a-1,lo-1,-1):
        x[i]=min(x[i],x[i+1])
    for i in range(b+1,hi+1):
        x[i]=max(x[i],x[i-1])
    if not x[lo]<stop<x[hi]:
        raise ValueError('Expected a halt and a restart')
    cal['origin'],cal['scales']=x,scales
    distance={lo:0.}
    for i in range(lo+1,hi+1):
        distance[i]=distance[i-1]+2*(x[i]-x[i-1])/(scales[i]+scales[i-1])
    return distance


def schedule(t,c,profile,x,cal,labels):
    lo,hi=t['first'],t['last']
    anchors=[profile[name][-1][2] for name in ['fore','hind']]
    slots=[[] for _ in range(4)]
    sites=defaultdict(list)

    def distance(at):
        a=clamp(int(at),lo,hi-1)
        return x[a]+(at-a)*(x[a+1]-x[a])

    def add(leg,start,end,pair=None,kind='visible'):
        # Partial windows at the edge of the shot receive an estimated midpoint.
        role=leg//2
        n=c['stance'][role]
        if start==lo:
            start=min(start,end+1-n)
        if end==hi:
            end=max(end,start+n-1)
        p=distance(start+(end-start)*c['midstance'])-anchors[role]
        forward,rear=c['bounds'][role]
        low=distance(end)-anchors[role]-rear
        high=distance(start)-anchors[role]+forward
        if low>high:
            low=high=(low+high)/2
        target=clamp(p,low,high)
        r=dict(start=start,end=end,leg=leg,preferred=target,goal=target,pair=pair,kind=kind,low=low,high=high)
        slots[leg].append(r)
        if pair is not None and pair>0:
            sites[pair].append(r)

    for r in labels:
        add(r['leg'],r['first'],r['last'],r['pair'])
    for r in c['virtual']:
        add(r['leg'],r['first'],r['last'],kind='pause')
    for j,rows in enumerate(slots):
        rows.sort(key=lambda r:r['start'])
        a,b=rows[0],rows[-1]
        if a['start']>lo:
            stop=min(lo-1,a['end']-c['length'])
            add(j,stop-c['stance'][j//2]+1,stop,kind='entry')
        if b['end']<hi:
            start=max(hi+1,b['start']+c['length'])
            add(j,start,start+c['stance'][j//2]-1,kind='exit')
        rows.sort(key=lambda r:r['start'])
        if any(y['start']<=z['end']+1 for z,y in zip(rows,rows[1:])):
            raise ValueError('No free interval for limb '+str(j))
        for r in rows:
            for instant in [r['start'],r['end']]:
                if lo<=instant<=hi and abs(distance(instant)-anchors[j//2]-r['goal'])>c['stepLimit']:
                    raise ValueError('Support exceeds the limb limit at '+str(instant))

    # A shared position minimizes the sum of squared displacements from
    # the two independent anchors. Project it into both feasible intervals.
    gap=cal['gap']
    for key,pair in sites.items():
        if len(pair)<2:
            continue
        front,hind=sorted(pair,key=lambda r:r['leg'])
        if len(pair)!=2 or front['leg']+2!=hind['leg'] or front['end']>=hind['start']:
            raise ValueError('Unpaired interval '+str(key))
        left=max(front['low'],hind['low']-gap)
        right=min(front['high'],hind['high']-gap)
        if left<=right:
            shared=clamp((front['preferred']+hind['preferred']-gap)/2,left,right)
            goal=[shared,shared+gap]
        elif hind['low']-gap>front['high']:
            goal=[front['high'],hind['low']]
        else:
            goal=[front['low'],hind['high']]
        for r,g in zip([front,hind],goal,strict=True):
            r['goal']=r['preferred']+c['blend']*(g-r['preferred'])
    return slots


def samples(i,rows,key,c,profile,distance,models=None):
    j=rows[0]['leg']//2
    pivot=profile['fore' if not j else 'hind'][-1][2]
    row=next(k for k in reversed(rows) if k['start']<=i)
    down=i<=row['end']
    if down:
        u=clamp((i-row['start'])/max(1,row['end']-row['start']))
        goal=row[key]
        height=0.
    else:
        other=next(k for k in rows if k['start']>i)
        u=(i-row['end'])/(other['start']-row['end'])
        if models:
            from .flight import curve
            advance,lift=curve(u,models[j])
        else:
            advance,lift=ease(u),c['lift'][j]*sin(pi*u)**2
        goal=row[key]+(other[key]-row[key])*advance
        height=profile['gait']['clearance']*lift
    return dict(offset=distance-goal-pivot,height=height,down=down,progress=u)


def detect_front(t,settings,track,origin,scale,events):
    """Read a forward window while the planted forepaw is still ahead of the chest.

    The support windows and body track are supplied. No probe, foot coordinates
    or measurements in the following hind support window enter this vote.
    """
    a,b=settings['forward']
    lo,hi=settings['height']
    sites={}
    for event in events:
        if event['leg']>=2 or event['pair']<=0:
            continue
        first=event['first']
        stop=min(event['last']+1,first+settings['maxFrames'])
        candidates=[]
        for i in range(first,stop):
            ref=track[i]
            for u,v in ref['feet']:
                x=u-ref['pan'][0]
                if (a<=(x-origin[i])/scale[i]<=b and lo<=(v-ref['center'][1])/scale[i]<=hi):
                    candidates.append((i,x))
        if not candidates:
            continue
        def votes(p):
            near={}
            for i,x in candidates:
                if abs(p-x)>settings['radius']*scale[i]:
                    continue
                if i not in near or abs(x-p)<abs(near[i]-p):
                    near[i]=x
            return near
        def score(group):
            mid=median(group.values())
            return len(group),-sum(abs(x-mid) for x in group.values()),-min(group)
        best=max((votes(x) for _,x in candidates),key=score)
        if len(best)>=settings['samples']:
            sites[event['pair']]=dict(estimate=median(best.values()),frames=sorted(best))
    return sites


def infer(t,c,profile,slots,cal,track,events,early,x):
    # Learn the trail on the same type of imperfect forepaw reading we will
    # have at inference time. The input view is shared with the two controls.
    sites=detect_front(t,c,track,cal['origin'],cal['scales'],events)
    bypair={r['pair']:r for r in early if r['leg']>=2}
    fits=[bypair[i]['pan']-sites[i]['estimate'] for i in cal['pairs'] if i in sites]
    if len(fits)<len(cal['pairs']):
        raise ValueError('Missing early front prints')
    gap=median(fits)
    front={r['pair']:r for r in early if r['leg']<2}
    fore=median(front[i]['pan']-sites[i]['estimate'] for i in cal['pairs'])
    # Convert projected toe to the neutral pad pivot. The rolling skin solver
    # has the final say on the position of a toe during contact.
    m=configure('mechanics','material')[1]
    d=profile['pads']
    side=(d['digits']//2-(d['digits']-1)/2)/(d['digits']/2)
    toe=d['length']*(1-m['material']['mesh']['rollOff']*side*side)*m['mechanics']['paw']['tip']
    for steps in slots:
        for r in steps:
            r['trace']=r['goal']
            site=sites.get(r['pair'])
            if not site:
                continue
            ahead=site['estimate']+(gap if r['leg']>=2 else fore)
            low=max(t['first'],r['start'])
            high=min(t['last'],r['end'])
            target=median(x[i]+(ahead-cal['origin'][i])/cal['scales'][i] for i in range(low,high+1))-toe
            r['trace']=clamp(target,r['low'],r['high'])
    cal['toe'],cal['votes'],cal['lead'],cal['fore']=toe,sites,gap,fore


def fit(track,events,early):
    """Inputs are camera observations, event times and early marked toes."""
    t,config,_=trail.settings()
    c=config['drive']
    profile=configure('profiles')[1]['profiles'][t['profile']]
    if any(r['last']>t['fitEnd'] for r in early):
        raise ValueError('Later observations reached calibration')
    cal=calibrate(t,c,profile,track,early)
    x=body_path(t,c,track,profile,cal)
    slots=schedule(t,c,profile,x,cal,events)
    infer(t,config['foreSight'],profile,slots,cal,track,events,early,x)
    return profile,cal,x,slots


def timing(t):
    return [{k:r[k] for k in ('first','last','leg','pair')} for r in trail.events(t)]


def plan(report=True):
    t,config,_=trail.settings()
    c=config['drive']
    track=trail.tracks()
    profile,cal,x,slots=fit(track,timing(t),trail.positions(through=t['fitEnd']))
    rows=trail.positions() if report else []
    return t,c,profile,track,rows,cal,x,slots


def release_schedule(t,c,profile,x,cal,slots):
    """Estimate when a toe departs within the gap between visible contacts.

    The current clock estimates a landing reliably. The previous visible
    interval may end before the foot actually takes off. Work backwards from
    the landing at the median recovery speed measured on earlier swings.
    """
    from .flight import inputs
    labels=inputs()[-1]
    early=trail.positions(through=t['fitEnd'],truncate=True)
    measured={(r['leg'],r['pair']):r for r in early}
    periods=[{},{}]
    for r in labels:
        j=r['leg']
        prev=next(s for s in early if s['leg']==j and s['last']==r['previous'])
        end=measured[j,r['swing']]
        duration=r['next']-r['previous']
        prior=next(s for s in slots[j] if s['end']==r['previous'])
        pivot=profile['fore' if j<2 else 'hind'][-1][2]
        offset=x[prior['end']]-pivot-prior['trace']
        periods[j//2][j,r['swing']]=((end['pan']-prev['pan'])/(cal['scale']*duration),duration,offset)
    out=[[dict(row) for row in rows] for rows in slots]
    cfg=trail.settings()[1]['recovery']
    details=[]
    for j,steps in enumerate(out):
        role=j//2
        pivot=profile['fore' if not role else 'hind'][-1][2]
        ref=periods[role]
        if len(ref)<cfg['minimum']:
            raise ValueError('Insufficient recovery examples')
        speed=median(a for a,_,_ in ref.values())
        shortest=min(b for _,b,_ in ref.values())
        ordinary=median(b for _,b,_ in ref.values())+cfg['uncertainty']
        reaches=median(r for _,_,r in ref.values())
        if speed<=0:
            raise ValueError('Nonpositive recovery speed')
        for prior,new in zip(steps,steps[1:]):
            if prior['kind']!='visible' or new['kind']!='visible':
                continue
            a,b=prior['end'],new['start']
            # Within the uncertainty of two frame edges, keep the recorded
            # release. A strong slowdown also invalidates recovery speeds.
            if b-a<=ordinary or min(x[i+1]-x[i] for i in range(a,b))*t['rate']<cfg['speedFloor']*c['normalSpeed']:
                continue
            gap=new['trace']-prior['trace']
            wanted=b-max(shortest,gap/speed)
            # Among reachable delays, prefer the earlier median trailing
            # distance. An earlier foot site must stay fixed in world space.
            departure=a
            for i in range(a+1,min(b-1,round(wanted)+1)):
                offset=x[i]-pivot-prior['trace']
                if offset>c['bounds'][role][1] or abs(offset-reaches)>=abs(x[departure]-pivot-prior['trace']-reaches):
                    break
                departure=i
            prior['end']=departure
            if departure!=a:
                details.append(dict(leg=j,first=a,release=departure,arrive=b,rate=speed))
    return out,details


def support_schedule(t,c,profile,x,slots,cfg):
    """Fill an unsupported handover by extending one reachable contact.

    Gaps between sightings are open intervals. At each handover, the best
    candidate is the leg with the most unused rearward reach.
    """
    out=[[dict(r) for r in rows] for rows in slots]
    changes=[]
    for i in range(t['first'],t['last']):
        if any(r['start']<=i and r['end']>=i+1 for rows in out for r in rows):
            continue
        available=[]
        for j,rows in enumerate(out):
            pivot=profile['fore' if j<2 else 'hind'][-1][2]
            for r,next_step in zip(rows,rows[1:]):
                if r['end']!=i or next_step['start']<i+1+cfg['minimumSwing']:
                    continue
                offset=x[i+1]-pivot-r['trace']
                slack=c['bounds'][j//2][1]-offset
                if slack>=0:
                    available.append((slack,j,r))
        if not available:
            raise ValueError('Unresolved support between sightings at '+str(i))
        slack,j,r=max(available,key=lambda item:item[0])
        r['end']=i+1
        changes.append(dict(leg=j,first=i,release=i+1,slack=slack))
    return out,changes


def clips():
    t,c,profile,_,_,cal,x,slots=plan(report=False)
    lo,hi=t['first'],t['last']
    swing=trail.settings()[1]['swing']
    models=read(ROOT/'studies'/swing['model'])['models']

    recovery=trail.settings()[1]['recovery']
    extended,_=release_schedule(t,c,profile,x,cal,slots)

    cfg=trail.settings()[1]['passage']
    continuous,_=support_schedule(t,c,profile,x,extended,cfg)
    pose=trail.settings()[1]['profileFit']
    shape=read(ROOT/'studies'/pose['result'])
    ctrl=pose['controls']
    control={k:v for k,v in ctrl.items() if k in ('angle','brushBlend','extension','taper','tip','sway','tracking','bendShare',
        'lower','passes','skullGain','supportGain')}
    control['skull']=shape['pitch']
    control['brush']=shape['brush']

    def make(key,name,title,detail,flight=None,path=slots,passage=False):
        enter,leave=shape['turn'] if passage else (c['pauseApproach'],c['return'])
        def hold_at(i):
            return window(i,enter)*(1-window(i,leave))

        def turn_at(i):
            h=hold_at(i)
            if not passage or i<leave[0]:
                return h
            r=shape['frames'][min(hi,i)-lo]['residual']
            return h+(1-h)*r

        frames=[]
        for i in range(lo,hi+1):
            a,b=max(lo,i-c['speedRadius']),min(hi,i+c['speedRadius'])
            speed=(x[b]-x[a])*t['rate']/(b-a)
            hold=hold_at(i)
            yaw=turn_at(i)
            ears=turn_at(i+c['earLead'])
            weight=clamp((speed-c['idleSpeed'])/(c['normalSpeed']-c['idleSpeed']))
            distance=x[i]-x[lo]
            limbs=[samples(i,r,key,c,profile,x[i],flight) for r in path]
            frames.append(dict(speed=speed,step=c['stride'],distance=distance,phase=distance/c['stride'],
                duty=configure('dynamics')[1]['dynamics']['flow']['walkDuty'],energy=weight,
                pitch=c['pitch']*hold+c['pitchLow']*(1-hold),neck=c['neck']*hold+c['neckLow']*(1-hold),
                spine=c['backLow']*weight,bob=c['weight']*weight,
                turn=c['turn']*yaw+c['facing']*(1-yaw),
                eyes=c['turn']*(turn_at(i+c['eyeLead'])-yaw),
                earTurn=c['listen']*ears,prick=c['prick']*ears,
                limbs=limbs,activity='Source frame '+str(i)))
            if passage:
                frame=frames[-1]
                data=shape['frames'][i-lo]
                if i!=data['frame']:
                    raise ValueError('Missing back observation')
                delta=clamp(data['back']-frame['spine'],-ctrl['vertical'],ctrl['vertical'])*ctrl['weight']
                frame['spine']+=delta
                frame['bob']-=abs(delta)*ctrl['sink']
                frame['drop']=data['drop']
                frame['ridge']=data['ridge']
                # Look ahead by the eye lead as the head comes back into
                # view. The driver blends into the first reliable height.
                # The observation table stays empty until a real match.
                lead=c['eyeLead'] if i>sum(t['pause'])/len(t['pause']) else 0
                frame['seen']=shape['frames'][min(hi,i+lead)-lo]['weight']
        return dict(id=name,title='Snow · '+title,short=title,species=t['profile'],action='walk',
            start=lo,frames=frames,fps=t['rate'],take=t['sha256'],support={'kind':'trail',**({'swing':True} if flight else {}),
                **({'passage':{k:cfg[k] for k in ('fore','hind','widths','stanceWidths','clearance')},
                    'bearing':control} if passage else {})},
            url=t['source'],detail=detail)
    versions=[
        make('preferred',c['original'],'Timed steps',
             'A walk, pause and restart share a body path and observed support intervals. Each foot picks its own resting place. The pose during the turn is inferred.'),
        make('goal',c['direct'],'Paired steps',
             'The hind pad approaches the earlier front print where the leg can reach. Four early pairs set the target separation. The timing and camera motion come from the shot. The gaze and hidden feet are inferred.'),
        make('trace',configure('trail')[1]['trail']['foreSight']['clip'],'Front print',
             'The camera tracks a planted front toe. Four early pairs teach a small offset for the rear toe. The rig infers later hind positions from the earlier front prints, body path and timing.'),
        make('trace',swing['clip'],'Swing fit',
             'Each foot returns to the same print. The path above the ground uses the timing and height of ten earlier swings. The front and rear paws move on different arcs.',models),
        make('trace',recovery['clip'],'Toe release',
             'A toe can stay planted after its last clear sighting. The next step and earlier swing speeds set the departure, within the reach of the leg. This version was developed after reviewing the later swings.',models,extended),
        make('trace',cfg['clip'],'Snow walk',
             'The fox slows, looks away and walks on. The back follows the coat edge. Muzzle matches fade during the turn. Early brush marks set the tail slope. A front paw lifts inside the incoming rear foot. The turn and lateral motion are inferred.',models,continuous,True)]
    from .pawtrack import refine
    return [*versions,refine(versions[-1])]
