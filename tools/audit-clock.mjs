// Compare derivatives and surface positions only at common timestamps.
import {readFile} from 'node:fs/promises';
import {localLibrary} from './local.mjs';

const cfg=JSON.parse(await readFile(new URL('../config/audit.json',import.meta.url))).sampling;
const lib=await localLibrary();
const a=await lib.create(cfg.profile,{quality:'compact'});
const fields=cfg.fields;
function run(fps,phases){
 let rows=[];
 a.reset();
 for(let i=0;i<cfg.duration*fps;i++)for(let phase of phases){
   const p=a.rig.sample(cfg.start+(i+phase)/fps,cfg.mode);
   a.solver.step(p);
   if(phase===0&&i*cfg.common%fps===0&&i>=cfg.skip*fps)rows.push(Object.fromEntries(fields.map(k=>[k,a.solver[k].slice()])));
 }
 return rows;
}
const reference=run(cfg.reference,[0]);
const results={};
for(const [label,fps,phases] of cfg.variants){
 const data=run(fps,phases),out=results[label]={};
 if(data.length!==reference.length)throw Error('Timeline');
 for(const key of fields){
   let n=0,s=0,t=0,worst=0;
   data.forEach((row,i)=>{
    for(let j=0;j<row[key].length;j++){
     let x=row[key][j],y=reference[i][key][j];
     n++;s+=(x-y)**2;t+=y*y;worst=Math.max(worst,Math.abs(x-y));
    }
   });
   out[key]={n,rmse:Math.sqrt(s/n),rmsReference:Math.sqrt(t/n),worst};
 }
}
const pass=Object.values(results).every(row=>row.skin.n>0&&row.skin.rmse<cfg.skinLimit&&
 Object.values(row).every(field=>Number.isFinite(field.worst+field.rmse+field.rmsReference)));
console.log(JSON.stringify({cfg,commonFrames:reference.length,results,pass},null,2));
a.dispose();
if(!pass)process.exitCode=1;
