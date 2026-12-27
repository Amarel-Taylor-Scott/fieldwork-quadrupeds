"""Create small, retargeted demonstration clips without original video or BVH."""
import argparse
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d
from tools.settings import ROOT, DATA, configure, read, encode, digest
from . import classify, forecast, support
from .ingest import load


def rounded(data,digits):
    if isinstance(data,(float,np.floating)):
        return round(float(data),digits)
    if isinstance(data,dict):
        return {k:rounded(v,digits) for k,v in data.items()}
    if isinstance(data,(list,tuple)):
        return [rounded(x,digits) for x in data]
    return data


def reports(root):
    frozen=read(root/'selection.json')
    hold=read(root/'holdout.json')
    if hold['freeze']!=digest(frozen):
        raise ValueError('The training and test records do not match')
    return frozen,hold


def demonstrations(settings):
    spec=settings['replay']['capture']
    root,rows,c,*_=forecast.init()
    frozen,hold=reports(root)
    row=next(r for r in rows if r['file']==spec['take'] and r['split']==spec['split'])
    data=load('trajectory',row)
    sequence=forecast.history(data,c)
    with np.load(root/'model.npz',allow_pickle=False) as model:
        prediction=forecast.apply(dict(model),sequence,frozen['selected'],c)
    observed=sequence['y']
    error=forecast.rmse(prediction,observed)
    if not np.isclose(error,hold['scores'][row['split']]['details'][row['file']]['current']):
        raise ValueError('Forecast disagrees with the score stored for this take')
    profile=spec['profile']
    gait=settings['profiles'][profile]['gait']
    flow=settings['dynamics']['flow']
    hz=c['rate']
    last=sequence['x'][:,-observed.shape[1]:]
    # Shared context ends at the last *observed* frame. Both the actual
    # and predicted limb tracks are rendered on the same delayed root.
    size=observed.shape[1]//2
    context=sequence['body']
    speed=np.clip(context[:,2]*spec['rootGain'],0,spec['maxSpeed'])
    energy=np.clip((speed-spec['minSpeed'])/(gait['step']*gait['trotHz']),0,1)
    distance=np.cumsum(speed)/hz
    baseline=np.quantile(last[:,size:],spec['quantile'],axis=0)
    step=gait['step']*flow['trotStep']
    height=np.clip((context[:,5]-np.median(context[:,5]))*spec['verticalGain'],-spec['verticalLimit'],spec['verticalLimit'])
    lag=round(c['horizon']*1000/hz)
    clips=[]
    for identifier,target,tag,name in [('recorded',observed,'Recorded','Motion capture'),('forecast',prediction,'Forecast',f'{lag} ms forecast')]:
        frames=[]
        for j,values in enumerate(target):
            lift=np.clip((values[size:]-baseline)*spec['lift'],0,c['max_lift'])
            offsets=np.clip((spec['rest']-values[:size])*spec['attenuation'],-spec['shift'],spec['shift'])
            limbs=[]
            for delta,h in zip(offsets,lift):
                down=bool(h<spec['contact'])
                limbs.append(dict(offset=delta,down=down,height=max(0,h-spec['contact'])))
            frames.append(dict(phase=distance[j]/step,speed=speed[j],step=step,distance=distance[j],energy=energy[j],
                 duty=flow['trotDuty'],limbs=limbs,neck=height[j]))
        clips.append(dict(id=identifier,title=name,short=tag,species=profile,fps=hz,action=spec['action'],url=spec['source'],
             run=root.name,frames=frames,take=spec['take'],start=c['history']+c['horizon']-1,
             detail=('Recorded paw coordinates.' if identifier=='recorded' else f'Paw coordinates forecast {lag} ms ahead using a six-frame history.')+
             ' Both use a shared root from the observed history, rig-specific reach limits and approximate contact heights. Switch between the two at the same time to compare.'))
    return clips,dict(run=root.name,take=spec['take'],windows=len(observed),rawError=error,
           test=hold['scores']['test']['rmse'],legacy=hold['scores']['legacy_review']['rmse'])


def events(settings,root):
    chosen,hold=reports(root)
    spec=settings['replay']['activity']
    profile=spec['profile']
    flow=settings['dynamics']['flow']
    gait=settings['profiles'][profile]['gait']
    clips=[]
    for order,(key,row) in enumerate(hold['preview'].items(),1):
        hz=row['fps']
        estimate=np.asarray(row['estimate'])
        # These are estimated action classes, not pose tracks. Filtering
        # uses neighboring labels on both sides, for offline playback only.
        probabilities=gaussian_filter1d(np.eye(len(spec['labels']))[estimate],sigma=spec['ease']*hz,axis=0,mode='nearest')
        frames=[]
        distance=phase=0.
        for i,(_,walk,fast) in enumerate(probabilities):
            energy=walk*spec['trotEnergy']+fast
            step=gait['step']*flow['trotStep']
            speed=gait['trotHz']*energy*step
            frames.append(dict(speed=speed,phase=phase,distance=distance,step=step,duty=flow['trotDuty'],energy=energy,
                          walk=walk,activity=spec['labels'][estimate[i]]))
            phase+=gait['trotHz']*max(energy,settings['replay']['retarget']['activity']['rateFloor'])/hz
            distance+=speed/hz
        clips.append(dict(id='track-'+str(order),title='Camera trap '+str(order),short='Track '+str(order),
                      species=profile,action=spec['action'],frames=frames,fps=hz,take=key,start=row['first'],run=root.name,
                      url=read(ROOT/'config/observations.json')['source'],
                      detail='Activity estimated from tracked fox rectangles in '+key+'. A smoothed signal animates an authored gait. The video provides no 3D joint positions. The head and front paw use the separate side-view study.'))
    return clips,dict(run=root.name,winner=hold['winner'],accuracy=hold['test'][hold['winner']['signal']]['accuracy'])


def stride(settings):
    clips=[]
    for key,c in settings['tracking']['marks'].items():
        lo,hi=c['fit'][0],c['check'][1]
        step=settings['profiles'][key]['gait']['step']*settings['dynamics']['flow']['trotStep']
        fps=c['fps']
        timing=read(ROOT/'studies/spacing.json')
        if timing['profile']!=key or timing['sha256']!=c['sha256'] or timing['framesRead'][-1]>=c['check'][0]:
            raise ValueError('Inconsistent alignment source or split')
        trial=read(ROOT/'studies/stride.json')
        if trial['sha256']!=c['sha256'] or trial['frames'][1]>=c['check'][0]:
            raise ValueError('Invalid travel result')
        path=trial['choice']['travel']
        for identifier,title,label,cycle,detail in [
            ('marked','Three marked strides','Film fit',c['cycle'],
             'The clock repeats every '+str(c['cycle'])+' frames. The first stride sets the front wrist, toes and muzzle curves.'),
            ('aligned','Stride timing from video','Timed trot',timing['cycle'],
             'The dark foreleg in two strides gives a spacing of '+str(round(timing['cycle'],2))+' video frames. On the third stride reach and angle improve while wrist height drifts.'),
            ('tuned','Foot placement from video','Foot placement',path['cycle'],
             'The front foot position and stride timing come from the first two strides. This setting kept the original stride length. '+
             'It reduced the last stride’s angle error, with a larger error in reach than Timed trot.')]:
            frames=[]
            for i in range(lo,hi+1):
                phase=1+(i-c['swingCenter'])/cycle
                frames.append(dict(phase=phase,distance=(i-lo)*step/cycle,step=step,duty=settings['dynamics']['flow']['trotDuty'],
                        speed=step*fps/cycle,energy=1,clock=phase/settings['profiles'][key]['gait']['trotHz'],activity='Source frame '+str(i)))
            clips.append(dict(id=identifier,title=title,short=label,species=key,action=c['action'],frames=frames,
                fps=fps,start=lo,url=c['source'],take=c['sha256'],detail=detail+
                ' The last stride comes from the same recording. Playback follows the source clock. Other limbs are procedural. Mechanics → Film fit controls the wrist and head correction.'))
            if identifier=='tuned':
                clips[-1]['travel']=path
                guide=read(ROOT/'config/coordination.json')[key]
                best=min([read(ROOT/'studies'/(label+'.json')) for label in ('tuning','refinement')],key=lambda r:r['score'])
                if best['fit'][1]>=c['check'][0] or guide['sha256']!=c['sha256']:
                    raise ValueError('Unexpected joint calibration')
                clips.append({**clips[-1],'id':'guided','short':'Full stride',
                    'title':'Back, hocks and forepaws','guide':{**guide,'gain':best['gain']},
                    'detail':'Side-view marks in the first two strides guide back inclination, the lower rear leg, and the front paw. '
                             'The opposite side mirrors the timing by half a cycle. Grass obscures some joints. '
                             'Compare with Foot placement on the same frame. All depths and joint lengths come from the model.'})
    return clips


def timed(settings):
    from .cadence import clocks, parameters
    spec,c,_,path=parameters()
    key=spec['profile']
    pairs=clocks()
    guide=read(ROOT/'config/coordination.json')[key]
    if guide['sha256']!=c['sha256']:
        raise ValueError('Take changed')
    hz=settings['profiles'][key]['gait']['trotHz']
    def samples(phases):
        frames=[]
        for i,phase in enumerate(phases):
            a=max(0,i-1)
            b=min(len(phases)-1,i+1)
            rate=c['fps']*(phases[b]-phases[a])/(b-a)
            frames.append(dict(phase=phase,rate=rate,energy=1,clock=phase/hz,activity='Source frame '+str(spec['first']+i)))
        return frames
    clips=[]
    for index,(clip,title,about) in enumerate([
        (spec['review']['baseline'],'Fixed pace','The same interval repeats for all five swings.'),
        (spec['review']['candidate'],'Image timing','Later swings are matched in the HD recording. Timing blends those matches with the initial interval. It uses footage during the measured strides.')]):
        frames=samples([p[index] for p in pairs])
        clips.append(dict(id=clip,title='Five swings · '+title,short=title,action=c['action'],species=key,
              travel=path,guide=guide,frames=frames,start=spec['first'],fps=c['fps'],take=c['sha256'],url=c['source'],
              detail=about+' Only the clock changes. Both replays keep the same wrist, back and hock curves. This take appears slowed.'))
    from .patches import controls
    values,driver=controls()
    original=next(v for v in clips if v['id']==driver['baseline'])
    frames=[{**v,**({'paw':values[k]} if k in values else {})} for k,v in enumerate(original['frames'],spec['first'])]
    clips.append({**original,'frames':frames,'id':driver['clip'],'driver':driver,
        'short':'Tracked paw','title':'Five swings · Tracked paw',
        'detail':'Image patches from the first two strides locate the near front wrist and toe in later swings. '
                 'The wrist follows the image only during swing. Loss of tracking returns control to the rig. '
                 'This is a reconstruction using later frames, with no measured depth.'})
    from .outline import controls as edge_controls
    phases,values,driver=edge_controls()
    # The first rate after fitting uses a new clock. At the boundary
    # keep the original derivative instead of averaging with that rate.
    count=spec['trainingThrough']-spec['first']+1
    source=clips[0]['frames'][:count]+samples(phases)[count:]
    frames=[{**v,**({'paw':values[k]} if k in values else {})} for k,v in enumerate(source,spec['first'])]
    clips.append({**original,'frames':frames,'id':driver['clip'],'driver':driver,
        'short':'Toe edge','title':'Five swings · Toe edge',
        'detail':'Experimental. Each swing uses the median timing from local paw matches. '
                 'A fan of rays follows the visible end of the toes. The last two swings informed the design. '
                 'Only the near forepaw uses these image measurements.'})
    from .axis import replay as orient
    from .coupling import replay as couple
    base=clips[-1]
    clips.extend((orient(base),couple(base)))
    from .lever import replay as distal
    clips.append(distal(clips[-1]))
    return clips


def crossings(settings):
    from .stripe import combine
    spec=configure('stripe')[1]['stripe']
    c,m=spec['take'],spec['model']
    selected=read(ROOT/'studies'/m['result'])
    guide=read(ROOT/'config/coordination.json')[c['profile']]
    early=[r for r in combine(spec) if r['frame']<=c['fitThrough']]
    if (selected['from']!=guide['sha256'] or selected['sha256']!=c['sha256']
        or selected['fitThrough']!=c['fitThrough'] or len(early)!=selected['fit']['count']
        or selected['sha256']==selected['from']):
        raise ValueError('Changed recording, fit or partition')
    clips=[]
    hz=settings['profiles'][c['profile']]['gait']['trotHz']
    for key,path,short,about in [
        (c['id'],selected['transfer'],'Transfer',
         'The first fox supplies the leg motion and stride length. The new clip supplies cadence and phase.'),
        (m['name'],selected['choice']['path'],'Local stride',
         'The distance that a front paw travels relative to the body during the first three visible crossings also sets the stride length.')]:
        frames=[]
        for i in range(c['first'],c['last']+1):
            phase=path['origin']+(i-c['first'])/path['cycle']
            frames.append(dict(phase=phase,energy=1,clock=phase/hz,activity='Source frame '+str(i)))
        clips.append(dict(id=key,title='Road · '+short,short=short,action=c['gait'],species=c['profile'],
            travel=path,guide=guide,frames=frames,start=c['first'],fps=c['fps'],take=c['sha256'],url=c['source'],
            detail=about+' A white line helps correct the camera angle. Only the near front paw has a measured position in this take.'))
    return clips


def walks(settings):
    spec=settings['footfalls']
    key=spec['profile']
    guide=settings['strides'][key]
    check=spec['check']
    timing=read(ROOT/'studies/landings.json')
    if guide['sha256']!=spec['fit']['sha256'] or check['sha256']==guide['sha256']:
        raise ValueError('Mismatched walk guide')
    if timing['crossing']['sha256']!=check['sha256']:
        raise ValueError('Different walking sequence')
    clips=[]
    def add(code,label,title,c,detail,clock=None,arrival=None):
        values=clock or c
        if 'first' in c:
            first,last=c['first'],c['last']
        else:
            first,last=[int(values['events'][i]['frame']) for i in (0,-1)]
        frames=[]
        for i in range(first,last+1):
            phase=(i-values['start'])/values['period']
            frames.append(dict(cycle=phase,speed=c['fps']/values['period'],distance=(i-first)/values['period'],
                               energy=1,clock=phase/settings['profiles'][key]['gait']['walkHz'],activity='Source frame '+str(i)))
        clips.append(dict(id=code,title=title,short=label,species=key,action=guide['action'],frames=frames,
                       fps=c['fps'],start=first,url=c['source'],take=c['sha256'],detail=detail,
                       **({'arrival':arrival} if arrival is not None else {})))
    add('profile','Side walk','One side-view walk',spec['fit'],
        'One cycle guides paw placement and lift. Later repeats do not count as additional samples. The opposite side mirrors the visible paws. The source plays slowly.')
    add('crossing','Crossing','A separate recording',check,
        'The original landing interval transfers poorly to the front paw. The camera is fixed. The observed hind contact and step period set the clock. Compare with Marked step on the same frame.')
    add('labeled','Marked step','Hand-marked front landing',check,
        'This replay uses the observed time between the two paw contacts on this recording. It tests a timing correction with the answer supplied.',
        arrival=(check['observed']['fore'][0]-check['start'])/check['period'])
    add('sampled','Timed step','Three planted toes',check,
        'The change in image brightness near three manually indicated planted toes sets the arrival times. This uses the current video to adjust the clock. All joint depths are procedural.',
        timing['crossing'],timing['crossing']['arrive'])
    slow=timing['slow']
    add('slow','Slow walk','A third walk in slow motion',slow,
        'Three planted toes in a different recording set the clock. The shot is in slow motion. Pose accuracy has not been scored on this clip.',
        slow,slow['arrive'])
    return clips


def export(research=False):
    from . import footsteps
    settings=configure('replay','tracking','dynamics','profiles','strides','footfalls')[1]
    recordings,model=demonstrations(settings)
    actions=[]
    summary={'forecast':model}
    if research:
        actions,summary['activity']=events(settings,classify.run())
        for clip in actions:
            support.solve(clip,settings,'activity')
    for clip in recordings:
        support.solve(clip,settings,'capture')
    return rounded(dict(clips=stride(settings)+actions+recordings+walks(settings)+crossings(settings)+timed(settings)+footsteps.clips(),summary=summary),settings['replay']['digits'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--verify',action='store_true')
    parser.add_argument('--research',action='store_true',help='Include the two local activity tracks')
    args=parser.parse_args()
    result=export(args.research)
    out=args.output or DATA/'runs'/'previews'/(digest(result)+'.json')
    if args.research and not out.resolve().is_relative_to(DATA):
        raise ValueError('Keep the activity previews in the private data folder')
    if args.verify:
        if read(out)!=result:
            raise ValueError('Stored motion studies differ from source runs')
    else:
        out.parent.mkdir(parents=True,exist_ok=True)
        with out.open('xb') as f:
            f.write(encode(result)+b'\n')
    print(out.name,digest(result),[(c['id'],len(c['frames'])) for c in result['clips']])
