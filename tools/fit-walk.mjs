// Coordinate search on the first video only. Fit a stride independently
// from frame rate, then ask the solver how much the body must crouch.
import {writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {spec,read,marks,evaluate} from './measure-walk.mjs';
import {localLibrary} from './local.mjs';
const lib=await localLibrary(),key=spec.profile;
const a=await lib.create(key,{quality:'compact'}),gait=a.s.gait;
const rows=await marks('fit');
const c=spec.fit,grid=spec.fitGrid,p=grid.penalty;
const identity=createHash('sha256').update(await read('studies/marks/'+c.marks)).digest('hex');
const lag=(c.observed.fore[0]-c.start)/c.period;
function support(role){
 const [start,end]=c.observed[role];
 return (end-start)/c.period;
}
const initial=role=>({support:support(role),swing:0,bias:0,lift:1});
let trials=0;
function score(guide){
 trials++;
 lib.settings.strides[key]=guide;
 const {minimum,errors}=evaluate(a,rows);
 let value=Math.abs(guide.arrive-lag)*p.landing+
   Math.abs(guide.stride/gait.step-1)*p.step+Math.max(0,p.limit-minimum)*p.shortage;
 for(const role in spec.roles){
   const e=errors[role],params=guide[role];
   value+=e.horizontal+p.height*e.vertical+Math.abs(params.bias)*p.placement+
          Math.abs(params.support-support(role))*p.landing;
 }
 if(!Number.isFinite(value))throw Error('Invalid score');
 return {guide,value,minimum,errors};
}
let best=score({action:spec.action,source:c.source,sha256:c.sha256,marks:identity,
  stride:gait.step,arrive:lag,fore:initial('fore'),hind:initial('hind')});
const stages=[];
function select(axes){
 const start=best;
 function explore(n,g){
   if(n===axes.length){
     const r=score(g);
     if(r.value<best.value)best=r;
     return;
   }
   const [key,sub]=axes[n].split('.');
   for(const value of grid[sub??key]){
     const next=sub?{...g,[key]:{...g[key],[sub]:value}}:{...g,[key]:value};
     explore(n+1,next);
   }
 }
 explore(0,start.guide);
 stages.push({trials,axes,value:best.value});
}
for(const axes of grid.stages)select(axes);
const data={key,fit:[c.first,c.last],marks:rows.length,period:c.period,trials,stages,best};
const clean=JSON.stringify(data,(k,v)=>typeof v==='number'?+v.toFixed(grid.round):v,2)+'\n';
const parsed=JSON.parse(clean);
if(process.argv.includes('--verify')){
 const expected=JSON.parse(await read('config/strides.json'))[key];
 if(clean!==await read('studies/placement.json')||JSON.stringify(expected)!==JSON.stringify(parsed.best.guide))
   throw Error('Selected walk differs');
}else if(process.argv.includes('--save')){
 await writeFile(new URL('../studies/placement.json',import.meta.url),clean,{flag:'wx'});
}else process.stdout.write(clean);
console.error(parsed.trials,parsed.best);
a.dispose();
