// Exercise every source sample and audit each deforming surface. Report
// slip for the same lowest vertex when it remains in contact on two frames.
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {meshCheck} from './audit-story.mjs';
import {signalAt} from '../src/signals.mjs';

const file=name=>new URL('../'+name,import.meta.url);
const limits=JSON.parse(await readFile(file('config/audit.json')));
const inputs=file('assets/studies.json');

export function examine(animal,clip,{surface=true,substeps=1}={}){
 const row={frames:0,surfaces:0,triangles:0,reversed:0,badFrames:0,first:[],byDriver:{},min:null,
   chain:0,adjustment:0,slip:0,travel:0,loadPairs:0,minHeight:0,gap:0,maxMove:0,peakTime:null};
 if(surface)row.min=Infinity;
 const {solver}=animal;
 const prev=new Map();
 const {snap}=limits.contact;
 animal.reset();
 let last=null,lastTravel;
 for(let k=0;k<=(clip.frames.length-1)*substeps;k++){
   const t=k/(clip.fps*substeps),signal=signalAt(clip,t);
   const p=animal.step(t,clip.action,{signal},false);
   const {overlay,state}=p;
   if(!Number.isFinite(state.distance)||p.bindings.some(m=>m.elements.some(x=>!Number.isFinite(x))))throw Error('Invalid sample');
   row.chain=Math.max(row.chain,overlay.chainError);
   row.adjustment=Math.max(row.adjustment,overlay.correction);
   if(surface)meshCheck(animal,row,t);
   row.frames++;
   const joints=p.links.flatMap(l=>l.chain);
   if(last){
     const m=Math.max(...joints.map((v,i)=>v.distanceTo(last[i])));
     if(m>row.maxMove){row.maxMove=m;row.peakTime=t}
   }
   last=joints.map(v=>v.clone());
   for(const link of p.links){
     const {id}=link;
     const gap=solver.metric.gaps[id];
     row.minHeight=Math.min(row.minHeight,gap.after);
     if(!gap.loaded){prev.delete(id);continue}
     row.gap=Math.max(row.gap,gap.after);
     const old=prev.get(id),q=solver.skin,d=state.distance;
     if(old && old.y<snap && q[old.index+1]<snap){
       row.slip+=Math.abs(q[old.index+2]-d-old.world);
       row.travel+=Math.abs(d-lastTravel);
       row.loadPairs++;
     }
     let index=-1,y=Infinity;
     for(const i of solver.feet[id])if(q[3*i+1]<y){y=q[3*i+1];index=3*i}
     if(index<0)throw Error('Missing sole');
     prev.set(id,{world:q[index+2]-d,y,index});
   }
   lastTravel=state.distance;
 }
 row.slipFraction=row.travel?row.slip/row.travel:null;
 row.gates={surface:surface?row.surfaces===row.frames&&row.reversed===0:null,
  linked:row.chain<limits.kinematic.chainTolerance&&row.adjustment<limits.kinematic.lengthTolerance,
  floor:row.minHeight>=-limits.contact.floor&&row.gap<=limits.contact.tolerance,
  transition:row.maxMove<limits.story.jump,
  slip:row.slipFraction==null?null:row.slipFraction<limits.replay.maxSlip};
 return row;
}
export async function audit(which=[],options={}){
 const lib=await localLibrary(),result={},animals=new Map();
 const samples=JSON.parse(await readFile(options.from??inputs)).clips;
 for(const clip of samples){
   if(which.length&&!which.includes(clip.id))continue;
   if(!animals.has(clip.species))animals.set(clip.species,await lib.create(clip.species,{quality:'compact'}));
   const row=examine(animals.get(clip.species),clip,options);
   result[clip.id]=row;
   console.error(clip.id,row.frames,row.reversed,row.gates,row.slipFraction,row.maxMove);
 }
 for(const animal of animals.values())animal.dispose();
 if(!Object.keys(result).length||which.some(name=>!Object.hasOwn(result,name)))throw Error('Unknown study');
 return result;
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const args=process.argv.slice(2),at=args.indexOf('--from');
 const from=at>=0?args.splice(at,2)[1]:inputs;
 if(!from)throw Error('Missing --from path');
 const report=await audit(args.filter(v=>v!=='--dense'),{from,substeps:args.includes('--dense')?limits.replay.repeats:1});
 console.log(JSON.stringify(report,null,2));
 if(Object.values(report).some(x=>Object.values(x.gates).includes(false)))process.exitCode=1;
}
