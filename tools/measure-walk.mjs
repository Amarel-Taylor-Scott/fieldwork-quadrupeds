// Score visible toe centers in body lengths. Durations are in source frames.
// Score each video on its own hind contact and observed cycle interval.
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {pairs} from './measure.mjs';
import {vec} from '../src/common.mjs';

export const read=name=>readFile(new URL('../'+name,import.meta.url),'utf8');
export const spec=JSON.parse(await read('config/footfalls.json'));
export const mean=a=>a.reduce((s,v)=>s+v,0)/a.length;

export async function marks(part){
 const c=spec[part];
 const rows=pairs(await read('studies/marks/'+c.marks));
 if(rows[0].frame!==c.first||rows.at(-1).frame!==c.last)throw Error('Wrong footage range');
 return rows.map((r,i)=>{
   if(!Number.isInteger(r.frame)||i&&r.frame<=rows[i-1].frame)throw Error('Invalid mark order');
   const span=c.heading*(r.nose_x-r.tail_x),center=(r.nose_x+r.tail_x)/2;
   if(!(span>0))throw Error('Invalid body length');
   const source={};
   for(const role in spec.roles){
     const x=r[role+'_x'],y=r[role+'_y'];
     if(x==null&&y==null)continue;
     if(![x,y].every(Number.isFinite))throw Error('Incomplete observation');
     source[role]={x:(x-center)*c.heading/span,y:(c.floor+c.gradient*x-y)/span};
   }
   return {frame:r.frame,cycle:(r.frame-c.start)/c.period,source};
 });
}

export function project(animal,row,transfer=1){
 const {s,rig}=animal;
 const {cycle}=row;
 const p=rig.sample(cycle/s.gait.walkHz,spec.action,{transfer,signal:{cycle,energy:1,speed:1,distance:cycle,arrival:row.arrival}});
 const nose=vec(...s.neck.origin).add(vec(...s.nose.center)).applyMatrix4(p.drive.head);
 const tail=p.tail[0],span=tail.z-nose.z,center=(tail.z+nose.z)/2;
 if(!(span>0&&Number.isFinite(p.support)))throw Error('Invalid pose');
 const pose={support:p.support};
 for(const [role,i] of Object.entries(spec.roles)){
   const link=p.links[i],d=link.paw.digits;
   const toe=d[Math.floor(d.length/2)].tip;
   pose[role]={x:(center-toe.z)/span,y:toe.y/span,loaded:link.phase.loaded};
 }
 return pose;
}

export function evaluate(animal,rows,transfer=1){
 const samples=rows.map(r=>({...r,pose:project(animal,r,transfer)}));
 const errors={};
 for(const role in spec.roles){
   const data=samples.filter(r=>r.source[role]);
   const dx=data.map(r=>Math.abs(r.source[role].x-r.pose[role].x));
   const dy=data.map(r=>Math.abs(r.source[role].y-r.pose[role].y));
   errors[role]={pairs:data.length,horizontal:mean(dx),vertical:mean(dy),distance:mean(dx.map((x,i)=>Math.hypot(x,dy[i])))};
 }
 const minimum=Math.min(...samples.map(r=>r.pose.support));
 return {samples,minimum,errors};
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const lib=await localLibrary(),a=await lib.create(spec.profile,{quality:'compact'});
 const guide=lib.settings.strides[spec.profile];
 if(guide.sha256!==spec.fit.sha256||spec.check.sha256===guide.sha256)throw Error('Split changed');
 const result={};
 for(const part of ['fit','check']){
   const rows=await marks(part);
   const prior=evaluate(a,rows,0),fitted=evaluate(a,rows);
   const values=result[part]={prior,fitted};
   if(part==='check'){
     const c=spec.check;
     const timing=JSON.parse(await read('studies/landings.json')).crossing;
     if(timing.sha256!==c.sha256)throw Error('Timing comes from a different source');
     values.labeled=evaluate(a,rows.map(r=>({...r,arrival:(c.observed.fore[0]-c.start)/c.period})));
     values.sampled=evaluate(a,rows.map(r=>({...r,arrival:timing.arrive,cycle:(r.frame-timing.start)/timing.period})));
   }
   for(const row of Object.values(values)){
     if(!process.argv.includes('--detail'))delete row.samples;
     const metrics=Object.values(row.errors);
     row.meanDistance=metrics.reduce((s,r)=>s+r.distance*r.pairs,0)/metrics.reduce((s,r)=>s+r.pairs,0);
   }
 }
 console.log(JSON.stringify(result,null,2));
 a.dispose();
}
