// Deformation and support are checked independently. A positive face normal
// by itself says nothing about contact with a different leg.
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {signalAt} from '../src/signals.mjs';
import {refine,refineLayers} from '../src/refine.mjs';
import {limbPairs} from './crossings.mjs';

const file=path=>new URL('../'+path,import.meta.url);
const read=async p=>JSON.parse(await readFile(p));
export async function inspect(clip,{steps=1,detail=false,start=clip.start,end=clip.start+clip.frames.length-1,staticPose=false,proximal=false,within=false,sections=false}={}){
 if(!Number.isInteger(steps)||steps<1||start<clip.start||end>=clip.start+clip.frames.length||
    !Number.isInteger(start)||!Number.isInteger(end)||start>=end)throw Error('Invalid interval');
 const lib=await localLibrary();
 const a=await lib.create(clip.species,{quality:'compact'});
 const {solver,asset}=a;
 const high=detail?refine(asset,solver.graph,lib.settings.finish.detail,a.accel):null;
 const highLayers=high?refineLayers(high,lib.settings):null;
 const layers=sections?['envelope','skin','fat','inner']:['envelope','skin'];
 const plane=high?.surface??asset;
 const targets=limbPairs(plane,solver.feet,{proximal,within});
 const out=high?new Float32Array(plane.positions.length):null;
 const count=()=>({hits:0,contacts:[]});
 const result={clip:clip.id,steps,detail,start,end,staticPose,proximal,within,sections,rate:clip.fps*steps,faces:targets.faces,poses:0,
    unsupported:[],supports:Array(solver.feet.length+1).fill(0),drop:0,adjustment:0,checks:Object.fromEntries(layers.map(k=>[k,count()]))};
 try{
   a.reset();
   for(let k=0;k<=(end-start)*steps;k++){
     const frame=start+k/steps,t=(frame-clip.start)/clip.fps;
     if(staticPose)a.reset();
     const p=a.step(t,clip.action,{signal:signalAt(clip,t)},false);
     if(high)highLayers.update(solver.norm,a.revision);
     const load=p.links.filter(l=>l.phase.loaded).length;
     result.supports[load]=(result.supports[load]??0)+1;
     if(!load)result.unsupported.push(frame);
     result.drop=Math.max(result.drop,-p.support);
     result.adjustment=Math.max(result.adjustment,p.overlay.correction);
     for(const layer of layers){
       if(out)highLayers.layer(solver[layer],out);
       const hits=targets.query(out??solver[layer]);
       if(hits.length){
          const check=result.checks[layer];
          check.hits++;
          check.contacts.push({frame,hits});
       }
     }
     result.poses++;
   }
 }finally{a.dispose()}
 result.passed=result.unsupported.length===0&&result.drop===0&&result.adjustment===0&&
   layers.every(k=>!result.checks[k].hits);
 return result;
}
if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){
 const [name,params='{}',from]=process.argv.slice(2);
 const clips=(await read(from??file('assets/studies.json'))).clips;
 const clip=clips.find(c=>c.id===name);
 if(!clip)throw Error('Missing motion');
 const result=await inspect(clip,JSON.parse(params));
 console.log(JSON.stringify(result));
 if(!result.passed)process.exitCode=1;
}
