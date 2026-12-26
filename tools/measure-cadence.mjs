// Compare the same source frames for all clocks and the paw tracker.
import {readFile} from 'node:fs/promises';
import {localLibrary} from './local.mjs';
import {setup} from '../src/score.mjs';
import {freeze} from './freeze-cadence.mjs';

const read=async name=>JSON.parse(await readFile(new URL('../'+name+'.json',import.meta.url)));
const [lib,data,{clips},c,seal]=await Promise.all([localLibrary(),read('assets/landmarks'),read('assets/studies'),
 read('config/cadence'),read('studies/clock-freeze')]);
if(JSON.stringify(await freeze())!==JSON.stringify(seal))throw Error('Pose estimates changed since marking');
const actor=await lib.create(c.profile,{quality:'compact'});
const id=c.review.comparison;
const modes=data.sequences[id].variants.map((_,i)=>setup(data,clips,id,i));
const curves=modes.map(m=>m.sample(actor).curves);
const names=[modes[0].targets[0].clip,...modes.map(m=>m.targets[1].clip)];
const points=curves[0].flatMap((r,i)=>r.observed.frontAngle==null?[]:
  [{frame:r.frame,marks:r.observed,values:[r.values[0],...curves.map(v=>v[i].values[1])]}]);
const average=rows=>rows.reduce((s,x)=>s+x,0)/rows.length;
function report(from,to){
 const rows=points.filter(r=>r.frame>=from&&r.frame<=to);
 if(!rows.length)throw Error('No visible limb');
 const errors={};
 for(const k of seal.metrics){
   errors[k]=names.map((_,i)=>average(rows.map(r=>Math.abs(r.marks[k]-r.values[i][k]))));
 }
 return {from,to,pairs:rows.length,errors};
}
const early=report(c.trainingThrough+1,c.developmentThrough);
const later=report(...c.review.window);
const chunks=[];
for(const row of points.filter(r=>r.frame>=later.from)){
 if(!chunks.length||row.frame-chunks.at(-1).at(-1)>c.review.spacing)chunks.push([]);
 chunks.at(-1).push(row.frame);
}
const swings=chunks.map(v=>report(v[0],v.at(-1)));
console.log(JSON.stringify({names,early,later,swings,...(process.argv.includes('--detail')?{points}:{})},null,2));
actor.dispose();
