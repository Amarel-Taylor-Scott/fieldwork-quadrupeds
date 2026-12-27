import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {localLibrary} from '../tools/local.mjs';
import {meshCheck} from '../tools/audit-story.mjs';
import {vec} from '../src/common.mjs';

const load=async name=>JSON.parse(await readFile(new URL('../config/'+name+'.json',import.meta.url)));
const swim=await load('paddling'),limits=await load('audit');
const lib=await localLibrary(),a=await lib.create(swim.profile,{quality:limits.runtime.resolution});
const {samples,chainTolerance}=limits.kinematic;
const pairs=[[1,0],[1,1],[0,0],[swim.sidePhase,swim.sidePhase]];
test.after(()=>a.dispose());

test('Surface paddle alternates strokes, clears the nostrils and preserves all link lengths',()=>{
 for(let i=0;i<samples;i++){
   const p=a.rig.sample(i/(samples*swim.rateHz),'walk',{swim});
   const nose=vec(...a.s.neck.origin).add(vec(...a.s.nose.center)).applyMatrix4(p.drive.head);
   assert.ok(nose.y-a.s.nose.radii[1]>swim.waterline);
   assert.ok(p.overlay.chainError<chainTolerance);
   assert.equal(p.overlay.correction,0);
   for(const l of p.links){
     assert.equal(l.phase.loaded,false);
     assert.equal(l.phase.pressure,0);
     assert.ok(l.paw.digits.every(d=>d.tip.y<swim.waterline));
   }
   for(const name of ['fore','hind']){
     const [left,right]=p.links.filter(l=>l.name===name);
     assert.ok(left.phase.drive*right.phase.drive<chainTolerance);
     assert.ok(left.phase.fold*right.phase.fold<chainTolerance);
   }
   for(const [j,pt] of p.tail.entries())if(j){
     const length=p.tail[j-1].distanceTo(pt);
     assert.ok(Math.abs(length-a.s.tail.length/a.asset.tailCount)<chainTolerance);
   }
 }
});

test('A dive pairs the hind strokes and increases vertical tail travel. Glide unloads every blade',()=>{
 const heights=[],foreTravel=[];
 for(const [paddle,dive] of pairs){
   const ys=[],zs=[];
   for(let i=0;i<samples;i++){
     const p=a.rig.sample(i/(samples*swim.rateHz),'walk',{swim,paddle,dive});
     assert.ok(p.overlay.chainError<chainTolerance);
     assert.equal(p.overlay.correction,0);
     const [l,r]=p.links.filter(leg=>!leg.fore);
     if(dive===1)assert.equal(l.phase.drive,r.phase.drive);
     if(!paddle)assert.ok(p.links.every(leg=>!leg.phase.drive&&!leg.phase.fold));
     ys.push(p.tail.at(-1).y);
     zs.push(p.links[0].foot.z);
   }
   heights.push(Math.max(...ys)-Math.min(...ys));
   foreTravel.push(Math.max(...zs)-Math.min(...zs));
 }
 const [surface,dive,glide]=heights;
 assert.ok(dive>surface&&surface>glide);
 const [a0,a1,a2]=foreTravel;
 assert.ok(a0>a1&&a1>a2);
});

test('Submerged feet can cross the dry floor. Oriented skin, fat and muscle triangles survive a cycle',()=>{
 const stats={surfaces:0,triangles:0,reversed:0,badFrames:0,byDriver:{},min:Infinity,first:[]};
 let below=false;
 for(const [paddle,dive] of pairs){
   a.reset();
   const count=swim.fore.stroke.length+swim.hind.stroke.length;
   for(let i=0;i<count;i++){
     const t=i/(count*swim.rateHz);
     const p=a.step(t,'walk',{swim,paddle,dive});
     assert.equal(p.balance.hull.length,0);
     assert.equal(a.solver.metric.push,0);
     if(p.overlay.padClearance<0)below=true;
     const {solver,asset}=a;
     for(const layer of ['skin','fat','inner']){
       meshCheck({asset,solver:{skin:solver[layer],graph:solver.graph,norm:solver.norm}},stats,t);
     }
   }
 }
 assert.ok(below);
 assert.equal(stats.reversed,0,JSON.stringify(stats.first));
});

test('Swimming is deterministic on seek and leaves the dry solve unchanged',()=>{
 const t=limits.face.clock;
 const sample=options=>{
   const p=a.poseAt(t,'walk',options);
   return {bindings:p.bindings.map(m=>m.elements.slice()),skin:a.solver.skin.slice()};
 };
 const dry=sample({});
 const wet=sample({swim});
 assert.notDeepEqual(dry.bindings,wet.bindings);
 assert.deepEqual(sample({}),dry);
 assert.deepEqual(sample({swim,swimPhase:t*swim.rateHz}),wet);
 assert.throws(()=>a.rig.sample(t,'walk',{swim,swimPhase:NaN}),/finite/);
 assert.throws(()=>a.rig.sample(t,'walk',{swim:{...swim,profile:'mismatch'}}),/profile/);
});
