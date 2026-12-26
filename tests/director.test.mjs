import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile} from 'node:fs/promises';
import {castPerformance,timeline,validate,view} from '../src/sequence.mjs';
import {copy,changeShots,editHistory,initialStory,cameraEnds,addMove,addActor,cueAt,inspect} from '../src/edits.mjs';
import {localLibrary} from '../tools/local.mjs';

const story=JSON.parse(await readFile(new URL('../stories/a-small-return.json',import.meta.url)));
const lib=await localLibrary(),cfg=lib.settings,opts=cfg.acting.edit,eps=cfg.acting.limits.snap;
const matches=(x,y)=>assert(Math.abs(x-y)<eps,x+' differs from '+y);
const actors=new Map();
test.before(async()=>{
 for(const a of story.cast)actors.set(a.id,await lib.create(a.species,{quality:'compact'}));
});
test.after(()=>{for(const a of actors.values())a.dispose()});

test('all seven species can take part without editing the original cast',()=>{
 const doc=initialStory(cfg);
 for(const species in cfg.profiles)if(species!==doc.cast[0].species)addActor(doc,species,cfg);
 assert.equal(doc.cast.length,Object.keys(cfg.profiles).length);
 const fox=doc.cast[0];
 cueAt(fox,opts.direct.cueSpan,cfg,{jaw:1});
 const move=copy(story.cast.find(a=>a.moves.length).moves[0]);
 addMove(fox,move,cfg);
 assert.throws(()=>addMove(fox,copy(move),cfg),/already/);
 assert(inspect(doc,cfg).duration>0);
 for(const change of [
  d=>d.cast[0].species='constructor',
  d=>d.shots[0].target={follow:'missing',offset:[0,0,0]},
  d=>d.shots[0].duration=Infinity,
  d=>d.shots[0].trim=[1,0],
  d=>d.props[0].pass.by='unknown',
  d=>d.cast[1].id=d.cast[0].id,
  d=>d.cast[0].gestures[0].jaw=NaN,
 ]){
   const rejected=copy(story);
   change(rejected);assert.throws(()=>validate(rejected,cfg));
 }
});

test('adjacent edits and undo leave the original take intact',()=>{
 const first=initialStory(cfg),history=editHistory(cfg),next=copy(first);
 const frame=timeline(next).sample(opts.intro.time);
 const t=changeShots(next,frame,'duplicate',cfg);
 history.commit(first,frame.t);
 const item=history.back(next,t);assert.deepEqual(item.doc,first);
 assert.deepEqual(history.forward(first,item.at).doc,next);
 assert.notEqual(next.shots[0].id,next.shots[1].id);
 changeShots(next,timeline(next).sample(t),'delete',cfg);
 assert.deepEqual(next,first);
 assert.throws(()=>changeShots(next,frame,'delete',cfg));
});

test('splitting every shot preserves duration, time, lens, camera and changing focus',()=>{
 const original=castPerformance(story,cfg,actors),copyDoc=copy(story);
 const cut=opts.sampleAt;
 for(const {start,shot} of original.clock.shots){
   const when=start+shot.duration*cut;
   const f=timeline(copyDoc).sample(when);
   const at=changeShots(copyDoc,f,'split',cfg,original.locateAt);
   matches(when,at);
 }
 const edited=inspect(copyDoc,cfg);
 matches(edited.duration,original.clock.duration);
 assert.equal(edited.shots.length,2*original.clock.shots.length);
 const compare=(a,b)=>{
   matches(a.eye.distanceTo(b.eye),0);matches(a.target.distanceTo(b.target),0);
   matches(a.focus,b.focus);matches(a.lens,b.lens);
 };
 for(const {start,shot} of original.clock.shots){
   for(const u of [0,cut/2,cut-opts.epsilon,cut,cut+opts.epsilon,(cut+1)/2,1-opts.epsilon]){
     const t=start+shot.duration*u;
     const frame=original.sample(t),after=edited.sample(t);
     matches(frame.time,after.time);
     compare(frame.camera,view(after,frame.locate));
   }
 }
 for(const item of edited.shots){
   const local=cameraEnds(item.shot,original.locateAt);
   assert(!local.trim);
   const solo=timeline({shots:[local]}),trim=timeline({shots:[item.shot]});
   for(const t of [0,item.shot.duration]){
     const f=trim.sample(t);
     const lookup=(key,damp)=>original.locateAt(f.time,key,damp);
     compare(view(f,lookup),view(solo.sample(t),lookup));
   }
 }
});

test('seeking through the handoff preserves an object pose after a later cut',()=>{
 const film=castPerformance(story,cfg,actors);
 const picked=story.props.find(p=>p.take);
 const stamp=film.clock.shots.find(row=>row.shot.from<=picked.take.at&&row.shot.to>picked.take.at);
 const t=stamp.start+stamp.shot.duration*(picked.take.at-stamp.shot.from)/(stamp.shot.to-stamp.shot.from);
 const p=film.sample(t,'seek').objects.get(picked.id);
 film.sample(film.clock.duration,'seek');
 const q=film.sample(t,'seek').objects.get(picked.id);
 matches(p.position.distanceTo(q.position),0);
 matches(1-Math.abs(p.rotation.dot(q.rotation)),0);
});
