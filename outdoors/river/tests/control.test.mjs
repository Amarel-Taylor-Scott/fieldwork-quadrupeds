import test from 'node:test';
import assert from 'node:assert/strict';
import {train,result,setup,target,read,advance,crossings,sample,wrap} from '../src/control.mjs';
import {fitProfile,fromHash,validate,example} from '../src/preference.mjs';
const close=(a,b)=>assert.ok(Math.abs(a-b)<1e-10);
test('fitting repeats exactly and all retained steps improve both grids',()=>{
 assert.deepEqual(train(),result);
 let prev=result.start;
 for(const step of result.log){
  if(!step.retained) continue;
  for(const name of ['fit','check']){
   const m=step.metrics[name];assert.ok(m.rms<prev[name].rms&&m.worst<=prev[name].worst&&m.maxHeight<=setup.halfHeight)
  }
  prev=step.metrics
 }
 assert.deepEqual(prev,result.selected);assert.ok(result.log.some(x=>!x.retained))
});
test('fitted loop crosses all gates, preserves endpoints and has a repeating tail phase',()=>{
 const n=setup.course.length, start=sample(0,result.weights),end=sample(1,result.weights);
 for(const key of ['y','slope','amplitude','bend','yaw','roll','x'])close(start[key],end[key]);
 close(Math.cos(start.phase),Math.cos(end.phase));
 for(let j=0;j<n;j++){
  close(target(j/n),setup.course[j]);
  assert.ok(Math.abs(setup.course[j]-read(j/n,result.weights))<setup.crossing);
 }
});
test('a slow frame counts each crossing once and steering is bounded',()=>{
 const n=setup.course.length;
 assert.deepEqual([...crossings(0,.5,0,0),...crossings(.5,1,0,0)].map(v=>v.i),Array.from({length:n},(_,i)=>i+1));
 assert.equal(crossings(0,0,0,0).length,0);
 const y=advance(0,10,.01);assert.ok(y>0&&y<=setup.playerMax*.01);assert.ok(advance(0,-20,10)>=-setup.halfHeight);
 close(wrap(-.25),.75)
});
test('opposite preferences change only known scene axes',()=>{
 assert.equal(fitProfile(example).variant,'river');
 for(const [votes,out] of [['simple:right','simple'],['rigid:right','rigid'],['flat:right,rigid:left','flat'],['rigid:left,flat:left','river']])
  assert.equal(fitProfile(fromHash('#review='+votes)).variant,out);
 const neutral={id:'simple',left:'river.mp4',right:'simple.mp4',pull:null,push:null};
 assert.equal(fitProfile({version:1,reviews:[neutral]}).pairs,0);
 const data=fromHash('#review=simple:right,flat:left');
 assert.ok(fitProfile(data).conflicts[1]);
 assert.throws(()=>validate({version:1,reviews:[neutral,neutral]}));
 assert.throws(()=>fitProfile(fromHash('#review=bad:right')));
 assert.throws(()=>fitProfile(fromHash('#review=rigid:bad')));
 assert.throws(()=>fitProfile({version:1,reviews:[{...neutral,right:'other.mp4'}]}));
});
