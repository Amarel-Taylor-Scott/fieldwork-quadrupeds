import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {localLibrary} from '../tools/local.mjs';
import {checkMouth,mouthStats} from '../tools/audit-face.mjs';
import {mat} from '../src/common.mjs';
import {ocular,margins,heights,reflex,eventTime,response} from '../src/palpebral.mjs';
import {performanceAt} from '../src/encounter.mjs';
import {attention,eyelids} from '../src/attention.mjs';
import {observation,census,clocks} from '../src/opening.mjs';
import {session} from '../src/headshot.mjs';
import {block} from '../src/acting.mjs';
import {validate} from '../src/sequence.mjs';

const lib=await localLibrary(),s=lib.settings;
const cfg=s.gaze.audit,data=s.blinks,prior=s.lids.fox.prior;
const near=(a,b)=>assert(Math.abs(a-b)<cfg.epsilon,a+' versus '+b);
const read=async path=>JSON.parse(await readFile(new URL('../'+path,import.meta.url)));
const audit=(await read('config/audit.json')).browser.portrait;

test('the public curves reproduce the measured errors without scoring hidden frames',()=>{
 const csv=census(s).trimEnd().split('\r\n').slice(1).map(line=>line.split(','));
 assert.equal(csv.length,audit.rows);
 assert.equal(csv.filter(r=>!r[7]).length,audit.missing);
 for(const key of Object.keys(data.events)){
   const q=observation(s,key);
   const eligible=q.rows.filter(r=>r.observed!==null);
   assert.equal(eligible.length,q.samples.length);
   for(const [f,why] of q.record.excluded){
     const r=q.point(f);
     assert.equal(r.state,why);assert.equal(r.mark,undefined);
     assert.equal(r.observed,null);
     const line=csv.find(v=>v[0]===q.name&&+v[1]===f);
     assert.deepEqual(line.slice(4,8),['','','','']);
   }
   for(const name of clocks){
     const mae=eligible.reduce((a,r)=>a+Math.abs(r.predicted[name]-r.observed),0)/eligible.length;
     near(mae,q.scores[name]);
   }
   assert.throws(()=>q.point(q.last+1));
 }
 assert(observation(s,'shift').scores.turn>observation(s,'shift').scores.prior);
 assert.throws(()=>response({...data,prior},'turn',audit.open,'invalid'));
});

test('the seam closes exactly, heights never cross and clocks use the input frame rate',()=>{
 const binding=ocular(s,'fox');
 const {margin}=margins(s.profiles.fox,s.display.detail,'fox',binding);
 for(const [x,a,b] of binding.outline.samples){
   near(margin(x,1,0),a*binding.design.height);
   near(margin(x,-1,0),b*binding.design.height);
 }
 const span=binding.design.samples*cfg.steps;
 for(let i=0;i<=span;i++){
   const x=2*i/span-1;
   // The analytic paths use separate double-precision interpolations.
   // The rendered seam below uses one shared point, down to the last bit.
   assert(Math.abs(margin(x,1,1)-margin(x,-1,1))<=Number.EPSILON);
   for(const closure of cfg.contacts)if(closure<1)assert(margin(x,1,closure)>=margin(x,-1,closure));
 }
 assert.throws(()=>heights([[0,1],[1,2]],1));
 for(const [name,e] of Object.entries(data.events)){
   for(let i=e.first*cfg.steps;i<=e.last*cfg.steps;i++){
     const f=i/cfg.steps,t=eventTime(data,e,f);
     const expected=response({...data,prior},name,f,'fitted');
     const drive=performanceAt(s,s.lids.fox,name,f);
     near(drive.blink,expected);
     near(reflex(drive.time,'look',s,{profile:'fox',blinkEvent:{name,at:drive.time-t}}),expected);
     assert(drive.blink>=0&&drive.blink<=1);
   }
 }
 assert.throws(()=>reflex(0,'look',s,{profile:'fox',blinkEvent:{name:'none',at:0}}));
 assert.throws(()=>ocular({...s,blinks:{...data,source:''}},'fox'));
});

test('independent eyelids, pinnae and head cues retain their anatomical side',async()=>{
 assert.equal(session(s,'shift'),session(s,'rest'));
 const a=performanceAt(s,s.lids.fox,'rest',audit.one);
 const off=performanceAt(s,s.lids.fox,'rest',audit.one,'fitted',true,false);
 assert.equal(a.input.single,1);
 assert.deepEqual(off.input.headPose,{yaw:0,pitch:0});
 assert.deepEqual(attention(s,'rest',audit.one,false),{});
 const state={face:{blink:a.blink}};
 eyelids(state,a.input);assert.deepEqual(state.face.lids,[0,1]);
 eyelids(state,off.input);assert.deepEqual(state.face.lids,[1,1]);
 assert.throws(()=>eyelids(state,{single:2}));
 assert.throws(()=>eyelids(state,{performance:{foldRight:NaN}}));
 const doc=await read('stories/a-small-return.json'),actor=doc.cast[0];
 actor.gestures=[{at:0,closeRight:1,foldLeft:1},{at:1,closeLeft:1,closeRight:0,foldLeft:0,foldRight:1}];
 validate(doc,s);
 const cue=block(actor,s);state.face.blink=0;
 eyelids(state,cue(0).input);
 assert.deepEqual(state.face.lids,[0,1]);assert.deepEqual(state.fold,[1,0]);
 eyelids(state,cue(1).input);
 assert.deepEqual(state.face.lids,[1,0]);assert.deepEqual(state.fold,[0,1]);
 actor.gestures[0].closeRight=-1;
 assert.throws(()=>validate(doc,s));
});

test('a reverse seek restores actual skin, canthus fibers, lip edges and asymmetric lids',async()=>{
 const a=await lib.create('fox',{quality:'compact'});
 try{
   function draw(take,f){
     const cue=performanceAt(s,s.lids.fox,take,f);
     const pose=a.poseAt(cue.time,'look',cue.input);
     return [pose.state.face.lids.slice(),pose.state.fold.slice(),a.solver.skin.slice(),
       ...a.face.seam.strips.map(g=>g.edge.pos.slice()),
       ...a.face.eyes.eyes.flatMap(eye=>eye.lashes.filter(row=>row.endOfLid).map(row=>row.mesh.geometry.attributes.position.array.slice()))];
   }
   const first=draw('rest',audit.one);
   assert.deepEqual(first[0],[0,1]);
   const shut=a.face.eyes.eyes.find(eye=>eye.sign===1).globe;
   const stride=3*(s.gaze.cast.fox.samples+1);
   assert.deepEqual(shut.pos.slice(0,stride),shut.pos.slice(-stride));
   assert.equal(shut.mesh.visible,false);
   assert.equal(first.length,9);
   assert.deepEqual(draw('turn',audit.open)[0],[0,0]);
   assert.deepEqual(draw('rest',audit.one),first);
   const {strips}=a.face.seam,skin=a.fur.velvetMesh.geometry.attributes.position.array;
   const inverse=mat().copy(a.pose.drive.head).invert();
   function inspect(){
     const r=mouthStats();
     checkMouth(strips,skin,inverse,r);
     return r;
   }
   const live=inspect();
   assert(live.least>0&&live.flips===0&&live.unpainted===0&&live.join<cfg.epsilon);
   // Reproduce the empty-buffer failure without touching the skin anchors.
   strips[0].edge.pos.fill(0);strips[0].edge.color.fill(0);
   const broken=inspect();
   assert(broken.flips>0&&broken.unpainted>0&&broken.edge>cfg.epsilon);
 }finally{a.dispose()}
});
