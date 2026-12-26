// Compare the same landmark on two poses at one source time. The local
// fit is frozen before this report is requested.
import {readFile} from 'node:fs/promises';
import {setup,recorded} from '../src/score.mjs';
import {localLibrary} from './local.mjs';
const read=async name=>JSON.parse(await readFile(new URL('../'+name+'.json',import.meta.url)));
const [lib,data,{clips},spec]=await Promise.all([localLibrary(),read('assets/landmarks'),read('assets/studies'),read('config/stripe')]);
const actor=await lib.create(spec.take.profile,{quality:'compact'});
const study=setup(data,clips,spec.take.id);
const chart=study.sample(actor);
const mean=v=>v.reduce((s,x)=>s+x,0)/v.length;
const rows=study.c.marks.map(r=>{
 const f=chart.curves[r.frame-study.start];
 const target=f.observed.crossing;
 const values=f.values.map(v=>v.crossing);
 const errors=values.map(x=>Math.abs(x-target));
 const picked=recorded({...r,fore_x:r.gap_x},study.c).crossing;
 const check=values.map(x=>Math.abs(x-picked));
 const flat=recorded({...r,slope:0},study.c).crossing;
 return {frame:r.frame,event:r.event,observed:target,values,errors,check,tilt:Math.abs(target-flat)};
});
function group(points){
 if(!points.length)throw Error('Empty comparison');
 const measure=k=>study.targets.map((_,j)=>mean(points.map(r=>r[k][j])));
 return {pairs:points.length,mae:measure('errors'),manualX:measure('check'),tilt:mean(points.map(r=>r.tilt))};
}
const fit=group(rows.filter(r=>r.frame<study.c.start));
const later=group(rows.filter(r=>r.frame>=study.c.start));
const events=Array.from(new Set(rows.map(r=>r.event)),id=>group(rows.filter(r=>r.event===id)));
console.log(JSON.stringify({fit,later,events,...(process.argv.includes('--detail')?{rows}:{})},null,2));
actor.dispose();
