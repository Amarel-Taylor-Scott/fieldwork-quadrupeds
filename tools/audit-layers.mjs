// Exercise the layers on the actual recorded clock, including the vertices
// introduced for rendering. Normals are transported from the bind pose.
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {meshCheck} from './audit-story.mjs';
import {signalAt} from '../src/signals.mjs';
import {refine,refineLayers} from '../src/refine.mjs';
import {topology} from '../src/tissue.mjs';

const read=async f=>JSON.parse(await readFile(f));
const file=n=>new URL('../'+n,import.meta.url);
const stat=()=>({surfaces:0,triangles:0,reversed:0,badFrames:0,byDriver:{},min:Infinity,first:[]});
const bands=['envelope','skin','fat','inner'];

export async function checkLayers(clip,{steps=1,high=true,start=clip.start,end=clip.start+clip.frames.length-1,staticPose=false}={},sample=null){
 if(!Number.isInteger(steps)||steps<1||!Number.isInteger(start)||!Number.isInteger(end)||start<clip.start||
    end<start||end>=clip.start+clip.frames.length)throw Error('Invalid source range');
 const lib=await localLibrary();
 const a=await lib.create(clip.species,{quality:'compact'});
 const {solver,asset}=a;
 const h=high?refine(asset,solver.graph,lib.settings.finish.detail,a.accel):null;
 const layer=()=>Object.fromEntries(bands.map(k=>[k,stat()]));
 const coarse=layer(),detail=h?layer():null;
 const geo=h?topology(h.surface):null;
 const refined=h?refineLayers(h,lib.settings):null;
 const buffers=h?Object.fromEntries([...bands,'norm'].map(k=>[k,new Float32Array(h.surface.vertices*3)])):null;
 const depth=()=>({min:[Infinity,Infinity],crossed:[0,0]});
 const separation=depth(),subdivision=h?depth():null;
 const out={clip:clip.id,start,end,rate:clip.fps*steps,poses:0,staticPose,coarse,detail,separation,subdivision,drop:0};
 function check(target,values,surface,graph,record,t){
   for(const k of bands)meshCheck({asset:surface,solver:{skin:values[k],norm:values.norm,graph}},target[k],t);
   const n=values.norm;
   for(const k of [0,1]){
     const top=values[bands[k+1]],under=values[bands[k+2]];
     for(let j=0;j<n.length;j+=3){
       const width=(top[j]-under[j])*n[j]+(top[j+1]-under[j+1])*n[j+1]+(top[j+2]-under[j+2])*n[j+2];
       if(!(width>0))record.crossed[k]++;
       record.min[k]=Math.min(record.min[k],width);
     }
   }
 }
 try{
   a.reset();
   for(let i=0;i<=(end-start)*steps;i++){
     const t=(start-clip.start+i/steps)/clip.fps;
     if(staticPose)a.reset();
     const cue=sample?.(start+i/steps)??{time:t,input:{signal:signalAt(clip,t)}};
     const p=a.step(cue.time,clip.action,cue.input,false);
     out.drop=Math.max(out.drop,-p.support);
     check(coarse,solver,asset,solver.graph,separation,t);
     if(h){
       refined.update(solver.norm,a.revision);
       buffers.norm=refined.norm;
       for(const k of bands)refined.layer(solver[k],buffers[k]);
       check(detail,buffers,h.surface,geo,subdivision,t);
     }
     out.poses++;
   }
 }finally{a.dispose()}
 out.passed=[...Object.values(coarse),...Object.values(detail??{})].every(r=>r.surfaces===out.poses&&r.reversed===0&&r.min>0)&&
   [separation,subdivision].filter(Boolean).every(r=>r.crossed.every(v=>v===0));
 return out;
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const [id,params='{}',from]=process.argv.slice(2);
 const clip=(await read(from??file('assets/studies.json'))).clips.find(r=>r.id===id);
 if(!clip)throw Error('Unknown replay');
 const result=await checkLayers(clip,JSON.parse(params));
 console.log(JSON.stringify(result));
 if(!result.passed)process.exitCode=1;
}
