import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {freeze} from '../tools/freeze-cadence.mjs';
import {localLibrary} from '../tools/local.mjs';
import {setup,projected} from '../src/score.mjs';
import {trackWindow} from '../src/detail.mjs';
import {register} from '../src/registration.mjs';
import {TAU} from '../src/common.mjs';
const read=async name=>JSON.parse(await readFile(new URL('../'+name+'.json',import.meta.url)));
const [lib,settings,{clips},axis,cfg,limits]=await Promise.all([localLibrary(),read('assets/landmarks'),
  read('assets/studies'),read('config/axis'),read('config/lever'),read('config/audit')]);
const study=setup(settings,clips,axis.compare,settings.sequences[axis.compare].variants.findIndex(s=>s.clip===cfg.clip));
const near=(a,b)=>assert(Math.abs(a-b)<settings.view.heightLimit,[a,b].join(' vs '));

test('head and spine estimates still have the pre-annotation signatures',async()=>{
 assert.deepEqual(await freeze(axis),await read('studies/axis-freeze'));
});

test('rear markers reproduce the visible measures and keep partial segments blank',async()=>{
 const actor=await lib.create(study.sequence.species,{quality:'compact'});
 const {c}=study;
 let hocks=0,legs=0;
 try{
   for(const r of c.marks){
     const pose=actor.rig.sample(...study.input(r.frame,1));
     const {points}=projected(pose,actor.s,c);
     const span=pose.tail[0].z-points.head[1].z;
     const obs=study.marks.get(r.frame);
     const rings=part=>register(pose,actor.s,c,r,part,points[part]);
     const [hock,end]=rings('hind'),[base,tail]=rings('extension'),[joint,back]=rings('drop');
     if(obs.hock!=null){
       hocks++;
       near((base.z-tail.z)/span,obs.hock);
       near((back.y-joint.y)/span,obs.hockHeight);
     }else assert(!base&&!joint);
     if(obs.rearAngle!=null){
       legs++;
       near(Math.atan2(hock.z-end.z,hock.y-end.y)*360/TAU,obs.rearAngle);
     }else assert(!hock&&!end);
   }
   assert(legs>0&&hocks>legs);
 }finally{actor.dispose()}
});

test('hind rotation keeps the stance pivot fixed and switching off the transfer removes the corrections',async()=>{
 const actor=await lib.create(study.sequence.species,{quality:'compact'});
 const epsilon=limits.kinematic.chainTolerance;
 let loaded=0,rotated=0,swings=0;
 try{
   for(let f=study.start;f<=study.end;f++){
     const [t,mode,input]=study.input(f,1);
     const base=study.input(f,0)[2];
     const sample=(data)=>actor.rig.sample(t,mode,data);
     const raw=input=>projected(sample({...input,transfer:0}),actor.s,study.c).metrics;
     const a=raw(input),b=raw(base);
     for(const key of Object.keys(a))near(a[key],b[key]);
     if(!input.signal.hind)continue;
     const id=input.signal.hind.driver.leg;
     const pole=sample({...input,signal:{...input.signal,hind:undefined}}).links[id];
     const anchor=pole.foot.clone(),wrist=pole.wrist.clone();
     const joint=sample(input).links[id];
     if(joint.phase.loaded){
       loaded++;
       assert(joint.foot.distanceTo(anchor)<=epsilon);
       if(joint.wrist.distanceTo(wrist)>epsilon)rotated++;
     }else if(joint.foot.distanceTo(anchor)>epsilon)swings++;
   }
   assert(loaded&&rotated&&swings);
 }finally{actor.dispose()}
});

test('the shared lens keeps its scale when the shot is played backward',()=>{
 const v=settings.view,c=v.detail;
 const series=study.c.marks.map(r=>({left:Math.min(r.nose_x,r.tail_x),right:Math.max(r.nose_x,r.tail_x),
       top:Math.min(r.back_y,r.nose_y),bottom:Math.max(r.tail_y,r.withers_y,r.nose_y)}));
 const frame=(rows,options=c)=>trackWindow(rows,v.width,v.width/v.height,options);
 const forward=frame(series);
 const reversed=frame(series.toReversed()).reverse();
 for(const [i,r] of forward.entries()){
   near(r.width,forward[0].width);
   for(const k of ['x','y','width'])near(r[k],reversed[i][k]);
 }
 assert.throws(()=>frame([]),/Invalid lens/);
 assert.throws(()=>frame(series,{...c,smooth:[1,1]}),/Invalid lens/);
 assert.throws(()=>frame(series,{...c,padding:1}),/Invalid lens/);
});
