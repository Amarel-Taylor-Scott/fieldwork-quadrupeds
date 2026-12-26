import {readFile} from 'node:fs/promises';
import {setup} from '../src/score.mjs';
import {localLibrary} from './local.mjs';
import {freeze} from './freeze-cadence.mjs';
const read=async name=>JSON.parse(await readFile(new URL('../'+name+'.json',import.meta.url)));
const [lib,obs,records,spec,seal]=await Promise.all([localLibrary(),read('assets/landmarks'),
 read('assets/studies'),read('config/axis'),read('studies/axis-freeze')]);
if(JSON.stringify(await freeze(spec))!==JSON.stringify(seal))throw Error('The sealed posture samples differ');
const seq=obs.sequences[spec.compare];
const arg=process.argv.indexOf('--clip');
const desired=arg>=0?process.argv[arg+1]:seq.variants[0].clip;
const study=setup(obs,records.clips,spec.compare,seq.variants.findIndex(v=>v.clip===desired));
const actor=await lib.create(study.sequence.species,{quality:'compact'});
try{
 const {curves,rows}=study.sample(actor);
 const later=curves.filter(r=>r.frame>=study.c.start);
 const coverage=rows.map(({key,count,errors})=>{
   const differences=later.filter(r=>r.observed[key]!=null).map(r=>{
     const err=r.values.map(v=>Math.abs(v[key]-r.observed[key]));
     return err[1]-err[0];
   });
   const tolerance=obs.view.heightLimit;
   const better=differences.filter(v=>v< -tolerance).length,worse=differences.filter(v=>v>tolerance).length;
   return {key,count,errors,better,worse};
 });
 console.log(JSON.stringify({targets:study.targets.map(x=>x.clip),start:study.c.start,summary:coverage,
   ...(process.argv.includes('--detail')?{curves}:{})},null,2));
}finally{actor.dispose()}
