import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {freeze} from '../tools/freeze-cadence.mjs';
import {localLibrary} from '../tools/local.mjs';
import {signalAt} from '../src/signals.mjs';
const read=async name=>JSON.parse(await readFile(new URL('../'+name+'.json',import.meta.url)));

test('each pre-annotation estimate still matches its original signature',async()=>{
 assert.deepEqual(await freeze(),await read('studies/clock-freeze'));
});

test('the direct image correction switches off on contact and only targets the observed leg',async()=>{
 const [lib,{clips},limits]=await Promise.all([localLibrary(),read('assets/studies'),read('config/audit')]);
 for(const clip of clips.filter(c=>c.driver)){
   const animal=await lib.create(clip.species,{quality:'compact'});
   try{
     const seen=clip.frames.findIndex(f=>f.paw?.weight>0);
     assert(seen>=0);
     const observed=signalAt(clip,seen/clip.fps).paw;
     let active=0,contacts=0;
     for(let k=0;k<clip.frames.length;k++){
       const t=k/clip.fps,signal=signalAt(clip,t);
       const pose=animal.rig.sample(t,clip.action,{signal,transfer:1,guide:false});
       for(const link of pose.links){
         if(link.phase.track){
           assert.equal(link.id,clip.driver.leg);
           assert(!link.phase.loaded);
           assert(signal.paw?.weight>0);
           active++;
         }
       }
       const leg=pose.links[clip.driver.leg];
       if(leg.phase.loaded){
         // Replay an actual swing observation during stance to exercise
         // the contact guard even if no tracked frames overlap stance.
         const free=animal.rig.sample(t,clip.action,{signal:{...signal,paw:undefined},transfer:1,guide:false});
         const planted=free.links[clip.driver.leg];
         const wrist=planted.wrist.clone(),foot=planted.foot.clone();
         const forced=animal.rig.sample(t,clip.action,{signal:{...signal,paw:observed},transfer:1,guide:false});
         const other=forced.links[clip.driver.leg];
         assert(wrist.distanceTo(other.wrist)<=limits.kinematic.chainTolerance);
         assert(foot.distanceTo(other.foot)<=limits.kinematic.chainTolerance);
         contacts++;
       }
     }
     assert(active>0);
     assert(contacts>0);
   }finally{animal.dispose()}
 }
});
