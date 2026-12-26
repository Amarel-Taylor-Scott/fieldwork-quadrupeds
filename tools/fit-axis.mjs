// A damped two-observation pose solve. The adjustable axes share the
// displacement according to their individual bending costs. No later
// hand marks are read by this solver.
import {readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {signalAt} from '../src/signals.mjs';
import {projected} from '../src/score.mjs';
import {TAU,clamp,lerp} from '../src/common.mjs';

const root=new URL('../',import.meta.url);
const load=file=>readFile(new URL(file,root));
const read=async file=>JSON.parse(await load(file));
const hash=input=>createHash('sha256').update(input).digest('hex');
const dot=(u,v)=>u.reduce((s,x,j)=>s+x*v[j],0);

export function solve(profile,forward,goal){
 const g=profile,keys=Object.keys(g.bounds);
 const inv=keys.map(k=>1/g.regularize[k]);
 const sum=f=>keys.reduce((s,k,i)=>s+f(i)*inv[i],0);
 const record=values=>Object.fromEntries(keys.map((k,i)=>[k,values[i]]));
 let q=keys.map(()=>0);
 for(let step=0;step<g.iterations;step++){
   const center=forward(record(q));
   const derivatives=keys.map((_,i)=>{
     const p=forward(record(q.map((v,j)=>i===j?v+g.step:v)));
     return p.map((x,j)=>(x-center[j])/g.step);
   });
   const [u,v]=center.map((_,j)=>derivatives.map(x=>x[j]));
   // Solve the two by two system in observation space, then distribute
   // the limited displacement to the spine, cervical chain and skull.
   const a=sum(i=>u[i]*u[i])+1/g.back;
   const b=sum(i=>u[i]*v[i]);
   const d=sum(i=>v[i]*v[i])+1/g.muzzle;
   const det=a*d-b*b;
   if(!(det>g.tolerance))throw Error('Underconstrained pose');
   const x=goal[0]-center[0]+dot(u,q),y=goal[1]-center[1]+dot(v,q);
   const α=(x*d-y*b)/det,β=(y*a-x*b)/det;
   const next=keys.map((k,i)=>lerp(q[i],clamp((α*u[i]+β*v[i])*inv[i],...g.bounds[k]),g.damping));
   const error=Math.max(...q.map((a,i)=>Math.abs(a-next[i])));
   q=next;
   if(error<g.tolerance)break;
 }
 if(!q.every(Number.isFinite))throw Error('Invalid joint rotation');
 return record(q);
}

function follow(clip,data,c){
 return {...clip,axial:true,rear:c.hind,driver:{...clip.driver,...c.driver},
   frames:clip.frames.map((row,i)=>data.rows[i].hind?{...row,hind:data.rows[i].hind}:row)};
}

// Correct height only when a measured limb supplies leverage. Penalize
// large shifts and commands that would pull a planted foot off the ground.
function vertical(g,query,frame,axes){
 let cost=Infinity,winner=0;
 for(let k=0;k<=g.steps;k++){
   const bob=lerp(g.min,g.max,k/g.steps);
   const {metrics:q,response}=query({...axes,bob});
   let v=g.retention*bob**2+g.reaction*response**2;
   if(frame.hind)v+=frame.hind.weight*(q.hockHeight-frame.hind.drop)**2;
   if(frame.paw)v+=frame.paw.weight*g.weight*(q.wristHeight-frame.paw.drop)**2;
   if(v<cost){cost=v;winner=bob}
 }
 return winner;
}

export async function fit(coupled=false){
 const [lib,c,{clips},pose,tracking]=await Promise.all([localLibrary(),read('config/axis.json'),
    read('assets/studies.json'),read('config/posture.json'),read('config/tracking.json')]);
 const extra=coupled?await read('config/coupling.json'):null;
 const cfg=extra??c;
 const file='studies/'+cfg.measurement,bytes=await load(file),data=JSON.parse(bytes);
 const source=clips.find(v=>v.id===cfg.baseline);
 const clip=coupled?follow(source,data,extra):source;
 const g=c.estimate,spec=tracking.marks[pose.profile];
 if(!clip||clip.species!==pose.profile||data.evidence.video!==clip.take||
    data.evidence.begin!==clip.start||clip.frames.length!==data.rows.length)throw Error('Check the source');
 const m={kind:'angle',withers:spec.withers,neck:spec.driver,back:pose.back,spine:pose.driver};
 const actor=await lib.create(pose.profile,{quality:'compact'});
 const kernels=g.smooth,half=Math.floor(kernels.length/2),total=kernels.reduce((a,b)=>a+b,0);
 if(kernels.length!==half*2+1||!(total>0)||Math.min(...kernels)<0)throw Error('Invalid temporal filter');
 const fields=Object.keys(g.bounds);
 const result={input:hash(bytes),base:clip.id,source:clip.take,settings:hash(await load('config/axis.json'))};
 try{
   const query=(i,x,all=false)=>{
     const t=i/clip.fps,signal={...signalAt(clip,t),...x};
     const p=actor.rig.sample(t,clip.action,{signal,transfer:1,guide:false});
     const q=projected(p,actor.s,m).metrics;
     return all?{metrics:q,response:p.support}:[q.back*TAU/360,q.muzzle];
   };
   const corrections=data.rows.map(({frame,tilt,drop},i)=>{
     if(frame!==i+clip.start)throw Error('Missing silhouette');
     const axes=solve(g,x=>query(i,x),[tilt,drop]);
     if(coupled)axes.bob=vertical(extra.heave,x=>query(i,x,true),clip.frames[i],axes);
     return axes;
   });
   if(coupled){
     result.preset=hash(await load('config/coupling.json'));
     fields.push('bob');
   }
   result.controls=corrections.map((_,i)=>Object.fromEntries(fields.map(k=>{
     const value=kernels.reduce((s,w,j)=>s+w*corrections[clamp(i+j-half,0,corrections.length-1)][k],0)/total;
     return [k,Number(value.toFixed(g.digits))];
   })));
   result.limits=Object.fromEntries(fields.map(k=>{
     const seq=result.controls.map(q=>q[k]);
     return [k,[Math.min(...seq),Math.max(...seq)]];
   }));
 }finally{actor.dispose()}
 return result;
}
if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){
 const coupled=process.argv.includes('--coupled');
 const cfg=await read(coupled?'config/coupling.json':'config/axis.json');
 const result=await fit(coupled),file='studies/'+cfg.fit;
 if(process.argv.includes('--verify')){
   if(JSON.stringify(await read(file))!==JSON.stringify(result))throw Error('Posture solve changed');
 }else{
   const i=process.argv.indexOf('--output');
   await writeFile(i===-1?new URL(file,root):process.argv[i+1],JSON.stringify(result)+'\n',{flag:'wx'});
 }
 console.log(result.controls.length,result.limits);
}
