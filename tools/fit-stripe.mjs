// Reuse the gait from a different fox. Estimate one clock, placement and
// distance from early crossings. Only the reporting step sees later poses.
import {readFile,writeFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {along,projected,recorded} from '../src/score.mjs';
import {withTravel} from '../src/signals.mjs';
import {vec,lerp,clamp} from '../src/common.mjs';

const file=name=>new URL('../'+name,import.meta.url);
const read=async name=>JSON.parse(await readFile(file(name)));
const average=v=>v.reduce((x,y)=>x+y,0)/v.length;
function median(v){
 const a=[...v].sort((x,y)=>x-y);
 return (a[Math.floor((a.length-1)/2)]+a[Math.floor(a.length/2)])/2;
}
function slopes(points){
 return points.flatMap(([u,x],k)=>points.slice(k+1).map(([v,y])=>(y-x)/(v-u)));
}
export function estimate(marks,setup,spec){
 const {take,event,model}=spec;
 const groups=new Map();
 let last=-1;
 for(const row of marks){
   if(row.frame<=last||row.frame<take.first||row.frame>take.fitThrough)throw Error('Fitting interval crossed');
   last=row.frame;
   if(!groups.has(row.event))groups.set(row.event,[]);
   groups.get(row.event).push([row.frame,along(row,setup).position]);
 }
 const examples=[...groups.entries()];
 if(examples.length<event.minCycles)throw Error('Too few early strides');
 const starts=examples.map(([key,rows],n)=>{
   if(key!==n||rows.length<event.samples||rows.at(-1)[0]-rows[0][0]+1!==rows.length)
     throw Error('Incomplete crossing');
   return [key,rows[0][0]];
 });
 const period=median(slopes(starts));
 if(!(period>=event.clockLimits[0]&&period<=event.clockLimits[1]))throw Error('Unknown pace');
 const center=median(examples.map(([key,rows])=>(rows.at(-1)[0]+rows[0][0])/2-key*period));
 const span=median(examples.map(([,rows])=>-period*median(slopes(rows))));
 if(!Number.isFinite(span)||span<=0)throw Error('Check leading side');
 return {center,period,span,count:marks.length,runs:groups.size,phase:model.supportPhase};
}

export function fit(animal,guide,base,spec,setup,train){
 const {take,model:m}=spec;
 if(guide.sha256===take.sha256||setup.sha256!==take.sha256)throw Error('Expected two different recordings');
 const fit=estimate(train,setup,spec);
 const {s,rig}=animal;
 const rate=take.fps/fit.period;
 const phaseAt=frame=>fit.phase+(frame-fit.center)/fit.period;
 const sample=(phase,path)=>rig.sample(phase/s.gait.trotHz,take.gait,{signal:withTravel({phase,energy:1,guide},path)});
 // Convert the observed dimensionless travel into this animal's rig units.
 const width=median(train.map(row=>{
   const p=sample(phaseAt(row.frame),base);
   const nose=vec(...s.neck.origin).add(vec(...s.nose.center)).applyMatrix4(p.drive.head);
   return p.tail[0].z-nose.z;
 }));
 const target=clamp(width*fit.span,m.minStride,m.maxStride);
 const transfer={...base,cycle:fit.period,rate,origin:phaseAt(take.first)};
 const trials=[];
 for(const weight of m.blend)for(const shift of m.anchorOffsets){
   const step=lerp(base.a,target,weight),anchor=base.anchor+shift;
   if(Math.abs(anchor)>m.maxOffset)continue;
   const path={...transfer,a:step,b:step,anchor};
   const errors=train.map(row=>{
     const p=sample(phaseAt(row.frame),path);
     return Math.abs(recorded(row,setup).crossing-projected(p,s,setup).metrics.crossing);
   });
   const mae=average(errors);
   let low=Infinity;
   for(let i=0;i<m.probes;i++){
     const p=sample(fit.phase+i/m.probes,path);
     low=Math.min(low,p.support);
   }
   const score=mae+Math.abs(shift)*m.anchorPenalty+Math.abs(step-base.a)*m.spanPenalty;
   if(![mae,score,low].every(Number.isFinite))throw Error('Non-finite candidate');
   trials.push({weight,shift,score,mae,low,path});
 }
 const accepted=trials.filter(r=>r.low>=m.minSupport).sort((a,b)=>a.score-b.score);
 if(!accepted.length)throw Error('No supported candidate');
 const choice=accepted[0];
 const selected={sha256:take.sha256,source:take.source,fitThrough:take.fitThrough,
  from:guide.sha256,fit,width,target,transfer,choice,trials:trials.length,accepted:accepted.length};
 return {selected,trials};
}

async function main(){
 const spec=await read('config/stripe.json'),{take,model}=spec;
 const {sets}=await read('assets/landmarks.json'),{marks,...setup}=sets[take.id];
 const lib=await localLibrary(),actor=await lib.create(take.profile,{quality:'compact'});
 const guide=lib.settings.coordination[take.profile];
 const baseline=await read('studies/stride.json');
 if(baseline.sha256!==guide.sha256)throw Error('Changed baseline');
 const train=marks.filter(r=>r.frame<=take.fitThrough);
 const {selected,trials}=fit(actor,guide,baseline.choice.travel,spec,setup,train);
 actor.dispose();
 const output='studies/'+model.result;
 const rounded=JSON.parse(JSON.stringify(selected,(k,v)=>typeof v==='number'?Number(v.toFixed(spec.event.digits)):v));
 if(process.argv.includes('--save'))
   await writeFile(file(output),JSON.stringify(rounded,null,2)+'\n',{flag:'wx'});
 if(process.argv.includes('--verify')&&JSON.stringify(rounded)!==JSON.stringify(await read(output)))
   throw Error('Stored placement differs');
 console.log(JSON.stringify({selected:rounded,...(process.argv.includes('--detail')?{trials}:{})},null,2));
}
if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url)await main();
