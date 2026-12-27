import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {vec} from '../src/common.mjs';
import {signalAt,smoothInterval} from '../src/signals.mjs';
import {localLibrary} from '../tools/local.mjs';
import {triangleTest,limbPairs} from '../tools/crossings.mjs';
import {inspect} from '../tools/audit-passage.mjs';
import {freeze} from '../tools/freeze-trail.mjs';
import {score} from '../tools/audit-trail.mjs';
import {median} from '../src/prints.mjs';

const read=async name=>JSON.parse(await readFile(new URL('../'+name+'.json',import.meta.url)));
const [source,{clips}]=await Promise.all([read('config/trail'),read('assets/studies')]);
const clip=key=>clips.find(c=>c.id===source[key].clip);
const release=clip('recovery'),moving=clip('pawTrack'),prior=clip('passage');
const tolerance=source.pawTrack.motion.error;

test('the four comparisons sealed before marking later swings still agree',async()=>{
 assert.deepEqual(await freeze(),await read('studies/snow-freeze'));
});

test('separate coplanar faces, count touches and reject degenerate faces',()=>{
 const testPair=triangleTest();
 const a=[vec(),vec(2,0,0),vec(0,2,0)];
 const edge=[a[1],vec(1,1,0),vec(2,2,0)];
 const far=[vec(1,2,0),vec(2,1,0),vec(2,2,0)];
 const through=[vec(.3,.5,-1),vec(.3,.5,1),vec(1.5,2,1)];
 for(const [shape,expected] of [[a,true],[edge,true],[far,false],[through,true],[a.map(p=>p.clone().setZ(1)),false]]){
   assert.equal(testPair(a,shape),expected);
   assert.equal(testPair(shape,a),expected);
   assert.equal(testPair(a,[...shape].reverse()),expected);
 }
 assert.throws(()=>testPair(a,[a[0],a[0],a[2]]),/Degenerate/);
});

test('the new take is supported between adjacent sightings and clears a previous intersection',async()=>{
 const opts={start:41,end:42,steps:4};
 const old=await inspect(release,opts);
 assert.deepEqual(old.unsupported,[41.25,41.5,41.75]);
 assert.equal(old.passed,false);
 const next=await inspect(moving,opts);
 assert.equal(next.passed,true);
 const span={start:source.take.first,end:source.take.first+1,proximal:true};
 const before=await inspect(release,span),after=await inspect(moving,span);
 assert(before.checks.skin.hits>0&&before.checks.envelope.hits>0);
 assert(after.passed);
});

test('a pressure limit can clear the inner fold without moving skin or contact',async()=>{
 const lib=await localLibrary();
 const a=await lib.create(moving.species,{quality:'compact'});
 try{
   const {solver:s}=a;
   const check=limbPairs(a.asset,s.feet,{proximal:true,within:true});
   let repaired=0;
   for(const frame of [38,114.5,115,116,117,148]){
     const t=(frame-moving.start)/moving.fps;
     a.reset();
     a.step(t,moving.action,{signal:signalAt(moving,t)},false);
     const skin=s.skin.slice(),inner=s.inner.slice();
     assert(s.layers.stats.compressed>0);
     for(const layer of [skin,s.fat,inner])assert.deepEqual(check.query(layer),[]);
     s.layers.step(false);
     if(check.query(s.inner).some(({legs})=>legs[0]===legs[1]))repaired++;
     assert.deepEqual(s.skin,skin);
     s.layers.step(true);
     assert.deepEqual(s.inner,inner);
     for(let i=0;i<s.layers.scale.length;i++){
       const depth=s.layers.scale[i];
       assert(depth>0&&depth<=s.layers.factor[i]);
     }
   }
   assert(repaired>0);
 }finally{a.dispose()}
});

test('subframes stay between the two recorded values and preserve planted sites',()=>{
 for(const [a,b,c,d] of [[2,0,1,5],[7,3,-1,8],[2,2,2,3],[0,0,1,1]]){
   for(let i=0;i<=32;i++){
     const v=smoothInterval(a,b,c,d,i/32);
     assert(v>=Math.min(b,c)&&v<=Math.max(b,c));
   }
 }
 let changed=0;
 for(const [i,a] of moving.frames.slice(0,-1).entries()){
   const b=moving.frames[i+1];
   for(const q of [0,.25,.5,.75]){
     const s=signalAt(moving,(i+q)/moving.fps);
     assert(s.limbs.some(l=>l.down));
     const previous=signalAt(prior,(i+q)/moving.fps);
     for(const [j,l] of s.limbs.entries()){
       assert.equal(previous.limbs[j].down,l.down);
       const u=a.limbs[j],v=b.limbs[j];
       const check=(x,y,z)=>assert(x>=Math.min(y,z)-tolerance&&x<=Math.max(y,z)+tolerance);
       check(l.height,u.height,v.height);
       const point=s.distance-l.offset;
       check(point,a.distance-u.offset,b.distance-v.offset);
       if(l.down){
         assert(Math.abs(l.offset-previous.limbs[j].offset)<tolerance);
         assert(Math.abs(l.height)<tolerance);
         if(u.down&&v.down)assert(Math.abs(point-(a.distance-u.offset))<tolerance);
       }else if(Math.abs(l.offset-previous.limbs[j].offset)>tolerance)changed++;
     }
   }
 }
 assert(changed>0);
});

test('error summaries distinguish improvements, ties and regressions',()=>{
 assert.throws(()=>score([]));
 assert.throws(()=>score([[1,NaN]]));
 const row=score([[1,2],[-2,1],[3,-3]]);
 assert.deepEqual([row.count,row.closer,row.tied,row.farther],[3,1,1,1]);
 assert.equal(row.results[0].meanAbsolute,2);
 assert.equal(median([4,-2,1,9]),2.5);
 assert.throws(()=>median([]));
});
