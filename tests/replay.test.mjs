import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {localLibrary} from '../tools/local.mjs';
import {setup,projected} from '../src/score.mjs';
import {project,marks,spec} from '../tools/measure-walk.mjs';
import {walkPlan,advance} from '../src/footfall.mjs';
import {temporal,contact} from '../src/rhythm.mjs';
import {signalAt} from '../src/signals.mjs';
import {evaluate,measured} from '../tools/measure-pair.mjs';

const read=async name=>JSON.parse(await readFile(new URL('../'+name+'.json',import.meta.url)));
const [lib,settings,data,audit]=await Promise.all([localLibrary(),read('assets/landmarks'),read('assets/studies'),read('config/audit')]);
const eps=audit.face.epsilon;
const {clips}=data;

test('public clips exclude research-only tracks and agree on recording time',()=>{
 assert(!('activity' in data.summary));
 assert.equal(new Set(clips.map(x=>x.id)).size,clips.length);
 for(const clip of clips){
   assert(!clip.id.startsWith('track-')&&clip.support?.kind!=='activity');
   assert(clip.fps>0&&clip.frames.length>1);
   const end=(clip.frames.length-1)/clip.fps;
   for(const t of [0,end/2,end]){
     const s=signalAt(clip,t);
     assert(Number.isFinite(s.phase+s.energy+s.speed+s.distance));
   }
 }
});

test('measured walk lands at the supplied event, including negative source clocks',()=>{
 const key=spec.profile,s=lib.settings.profiles[key],{flow}=lib.settings.dynamics;
 const fit=lib.settings.strides[key],walk=walkPlan(lib.settings,key,spec.action);
 const shifted=clips.find(c=>c.id==='sampled').arrival;
 assert.equal(walk.step,fit.stride);
 for(const transfer of [0,.5,1])for(const arrival of [fit.arrive,shifted]){
   const phase=s.gait.walkPhase+(arrival-s.gait.walkPhase)*transfer;
   for(const [i,t] of [[spec.roles.fore,phase],[spec.roles.hind,0]]){
     const loaded=u=>{
       const signal={cycle:u,distance:u,speed:1,energy:1,arrival};
       const state=temporal(s,lib.settings,u,spec.action,{profile:key,signal,transfer});
       return contact(i,state,s,flow).loaded;
     };
     assert(!loaded(t-eps)&&loaded(t+eps));
   }
 }
 for(const bias of spec.fitGrid.swing){
   assert.equal(advance(0,bias),0);
   assert.equal(advance(1,bias),1);
   let prev=0;
   for(let i=1;i<=audit.contact.samples;i++){
     const value=advance(i/audit.contact.samples,bias);assert(value>=prev);prev=value;
   }
 }
});

test('the comparison is scored on displayed poses and agrees with the offline measurements',async()=>{
 const fox=await lib.create('fox',{quality:'compact'}),cat=await lib.create('cat',{quality:'compact'});
 try{
   for(const [id,seq] of Object.entries(settings.sequences)){
     const actor=seq.species===spec.profile?cat:fox;
     for(const i of seq.variants.keys()){
       const study=setup(settings,clips,id,i);
       const {curves}=study.sample(actor);
       for(const frame of [study.start,seq.at,study.end])for(const j of [0,1]){
         const pose=actor.poseAt(...study.input(frame,j));
         const measured=projected(pose,actor.s,study.c);
         assert.deepEqual(measured.metrics,curves[frame-study.start].values[j]);
       }
     }
   }
   const r=setup(settings,clips,'red').sample(fox).rows[0];
   const sample=evaluate(fox,await measured(),lib.settings.coordination.fox).result.check.metrics.bend;
   assert.equal(r.count,sample.pairs);
   assert(Math.abs(r.errors[1]-sample.mae)<settings.view.heightLimit);
   const rows=await marks('check'),study=setup(settings,clips,'crossing',1);
   for(const row of rows){
     const v=project(cat,row);
     const p=cat.rig.sample(...study.input(row.frame,1));
     const m=projected(p,cat.s,study.c).metrics;
     assert(Math.abs(v.fore.x-m.front)<eps&&Math.abs(v.hind.y-m.liftHind)<eps);
   }
 }finally{fox.dispose();cat.dispose()}
});

test('a clip cannot silently attach to marks from another take',()=>{
 const copy=structuredClone(clips);
 copy.find(r=>r.id==='guided').take=spec.fit.sha256;
 assert.throws(()=>setup(settings,copy,'red'));
});
