// Rank candidates on the first two strides. This program never requests
// a pose or a mark for the last interval, which remains a diagnostic.
import {readFile,writeFile} from 'node:fs/promises';
import {localLibrary} from './local.mjs';
import {pairs,observed,position} from './measure.mjs';
import {lerp} from '../src/common.mjs';
import {withTravel} from '../src/signals.mjs';
const text=name=>readFile(new URL('../'+name,import.meta.url),'utf8');
const json=async name=>JSON.parse(await text(name+'.json'));
const lib=await localLibrary();
const survey=await json('studies/travel');
const {profile:key}=await json('studies/spacing');
const original=(await json('config/tracking')).marks[key];
const spec=(await json('config/travel'))[key].search;
if(original.sha256!==survey.sha256||survey.measurements.some(r=>r.end>=original.check[0]))
  throw Error('The motion source or the partition changed');
const train=pairs(await text('studies/marks/'+key+'.csv'))
  .filter(row=>row.frame>=original.fit[0]&&row.frame<=original.review[1])
  .map(row=>({frame:row.frame,target:observed(row,original)}));
const a=await lib.create(key,{quality:'compact'});
const hz=a.s.gait.trotHz;
const base=a.s.gait.step*lib.settings.dynamics.flow.trotStep;
const [first,last]=survey.segments.map(row=>row.projectedLength);
const average=a=>a.reduce((s,v)=>s+v,0)/a.length;
function path({gain,blend,duty,anchor}){
 const cycle=lerp(original.cycle,survey.cycle,blend);
 const origin=1+(original.fit[0]-original.swingCenter)/cycle;
 return {cycle,anchor,origin,duty,start:1,end:2,rate:original.fps/cycle,
    a:lerp(base,first,gain),b:lerp(base,last,gain)};
}
function loss(travel){
 const config={...original,cycle:travel.cycle};
 const samples=train.map(row=>({...row,fit:position(a,config,row.frame,1,travel)}));
 const error=metric=>average(samples.filter(row=>row.target[metric]!=null)
   .map(row=>Math.abs(row.fit[metric]-row.target[metric])));
 const angle=error('angle'),reach=error('reach'),height=error('wristDrop'),head=error('noseDrop');
 const total=angle*spec.anglePenalty+reach*spec.distancePenalty+height*spec.verticalPenalty+
   head*spec.nosePenalty+Math.abs(travel.a/base-1)*spec.stepPenalty;
 return {angle,reach,height,head,total};
}

function quality(path){
 let min=Infinity,max=0,change=0,prev=null,previousSpeed=null;
 for(let i=0;i<=spec.probes;i++){
   const phase=path.origin+hz*spec.testSeconds*i/spec.probes;
   const p=a.rig.sample(phase/hz,original.action,{signal:withTravel({phase,energy:1},path)});
   min=Math.min(min,p.support);
   const digits=p.links[original.leg].paw.digits;
   const toe=digits[Math.floor(digits.length/2)].tip;
   if(prev){
     const speed=prev.distanceTo(toe)*spec.probes/spec.testSeconds;
     max=Math.max(max,speed);
     if(previousSpeed!==null)change=Math.max(change,Math.abs(speed-previousSpeed));
     previousSpeed=speed;
   }
   prev=toe.clone();
 }
 const total=spec.motionPenalty*(Math.max(0,max-spec.speedLimit)+Math.max(0,spec.minHeight-min))+
   spec.changePenalty*change;
 return {min,max,change,total};
}
const grid=[];
for(const gain of spec.gain)for(const anchor of spec.anchor)for(const duty of spec.duty)for(const blend of spec.blend){
 const params={gain,anchor,duty,blend},travel=path(params),errors=loss(travel);
 grid.push({params,travel,errors});
}
grid.sort((a,b)=>a.errors.total-b.errors.total);
const candidates=grid.slice(0,spec.shortlist);
for(const trial of candidates){
 trial.motion=quality(trial.travel);
 trial.score=trial.errors.total+trial.motion.total;
}
candidates.sort((a,b)=>a.score-b.score);
const selected={key,source:original.source,sha256:survey.sha256,
   frames:[original.fit[0],original.review[1]],trials:grid.length,shortlist:candidates.length,choice:candidates[0]};
if(!Number.isFinite(selected.choice.score))throw Error('Invalid result');
a.dispose();
if(process.argv.includes('--verify')){
 const installed=await json('studies/stride');
 if(JSON.stringify(installed)!==JSON.stringify(selected))throw Error('Mismatch in selected trial');
}
if(process.argv.includes('--save'))
 await writeFile(new URL('../studies/stride.json',import.meta.url),JSON.stringify(selected,null,2)+'\n',{flag:'wx'});
console.log(JSON.stringify({selected,...(process.argv.includes('--detail')?{grid}:{})},null,2));
