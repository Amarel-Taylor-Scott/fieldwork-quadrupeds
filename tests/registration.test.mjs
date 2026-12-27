import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {estimate} from '../tools/fit-stripe.mjs';
import {localLibrary} from '../tools/local.mjs';
import {register} from '../src/registration.mjs';
import {recorded,projected,setup,along,toeKey,heightKey,tracks,bearingParts} from '../src/score.mjs';
import {vec} from '../src/common.mjs';

const read=async name=>JSON.parse(await readFile(new URL('../'+name+'.json',import.meta.url)));
const [lib,data,{clips},spec]=await Promise.all([localLibrary(),read('assets/landmarks'),read('assets/studies'),read('config/stripe')]);
const near=(a,b)=>assert(Math.abs(a-b)<data.view.heightLimit,a+' differs from '+b);
const take=data.sets[spec.take.id];

test('the second side view uses a separate source and only the early crossings for fitting',async()=>{
 const selected=await read('studies/'+spec.model.result.replace(/\.json$/,''));
 const early=take.marks.filter(r=>r.frame<=spec.take.fitThrough);
 assert.notEqual(selected.sha256,selected.from);
 const current=estimate(early,take,spec);
 for(const name of Object.keys(current))near(current[name],selected.fit[name]);
 assert.throws(()=>estimate(take.marks,take,spec));
 assert.throws(()=>estimate(early.filter((_,i)=>i!==1),take,spec),/Incomplete|Too few/);
 assert.throws(()=>along({...early[0],nose_x:early[0].tail_x},take));
});

test('a roll correction is invariant to common camera translation and a mirrored direction',()=>{
 for(const r of take.marks){
   const value=along(r,take).position;
   const offset={...r},mirror={...r,slope:-r.slope};
   for(const k of ['nose','tail','fore']){
     offset[k+'_x']+=spec.take.width;offset[k+'_y']-=spec.take.height;
     mirror[k+'_x']=spec.take.width-r[k+'_x'];
   }
   near(value,along(offset,take).position);
   near(value,along(mirror,{...take,carry:-take.carry}).position);
 }
});

test('observed rings reproduce recorded positions at model scale, and occluded points stay absent',async()=>{
 const actors=new Map();
 try{
  for(const [id,v] of Object.entries(data.sequences)){
   if(!actors.has(v.species))actors.set(v.species,await lib.create(v.species,{quality:'compact'}));
   const actor=actors.get(v.species),s=actor.s;
   const study=setup(data,clips,id),c=study.c;
   for(const r of c.marks){
     const p=actor.rig.sample(...study.input(r.frame,1));
     const {points}=projected(p,s,c),obs=recorded(r,c);
     const nose=vec(...s.neck.origin).add(vec(...s.nose.center)).applyMatrix4(p.drive.head);
     const tail=p.tail[0],span=tail.z-nose.z,center=(tail.z+nose.z)/2;
     const fore=register(p,s,c,r,'fore',points.fore);
     assert.deepEqual(register(p,s,c,undefined,'fore',points.fore),[]);
     if(c.kind==='angle'){
       if(obs.reach==null){assert.equal(fore.length,0);continue}
       const collar=points.head[0];
       near((collar.z-fore[1].z)/span,obs.reach);
       near((collar.y-fore[0].y)/span,obs.wristHeight);
     }else if(tracks(c)){
       if(c.kind==='walk')for(const [part,key] of Object.entries(bearingParts)){
         const measured=register(p,s,c,r,part,points[part]);
         if(obs[key]==null){assert.deepEqual(measured,[]);continue}
         const [a,b]=measured;
         if(part==='upper')near(Math.atan2(b.y-a.y,a.z-b.z)*180/Math.PI,obs[key]);
         else if(part==='skull'){
           near(Math.atan2(a.y-b.y,a.z-b.z)*180/Math.PI,obs[key]);
           const [u,v]=points[part];
           near(Math.hypot(a.y-b.y,a.z-b.z),Math.hypot(u.y-v.y,u.z-v.z));
           near(a.x,u.x);near(b.x,v.x);
         }else if(part==='tail')near(a.y/c.span,obs[key]);
         else near((tail.y-a.y)/c.span,obs[key]);
       }
       for(const part of c.parts){
         const list=register(p,s,c,r,part,points[part]);
         const value=obs[toeKey(part)];
         if(value==null){assert.deepEqual(list,[]);continue}
         assert.equal(list.length,1);
         near(-list[0].z/c.span,value);
         near(list[0].x,points[part][0].x);
         if(c.kind==='flight')near((list[0].y-c.neutral)/c.span,obs[heightKey(part)]);
         else near(list[0].y,points[part][0].y);
       }
     }else if(c.kind==='stripe'){
       near((center-fore[0].z)/span,obs.crossing);
       near(fore[0].y,points.fore[0].y);
     }else if(obs.front!=null){
       near((center-fore[0].z)/span,obs.front);
       near(fore[0].y/span,obs.liftFront);
     }
   }
  }
 }finally{for(const a of actors.values())a.dispose()}
});
