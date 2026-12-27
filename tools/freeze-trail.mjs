// This snapshot reads the saved motion tracks and the rig, without any swing
// comparison rows. Earlier contact labels and all frames of the body track have
// already been used. This is a within-take diagnostic, never a new animal.
import {readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {signalAt} from '../src/signals.mjs';

const root=new URL('../',import.meta.url);
const file=path=>new URL(path,root);
const read=async path=>JSON.parse(await readFile(file(path)));
const digest=item=>createHash('sha256').update(JSON.stringify(item)).digest('hex');
const sum=async path=>createHash('sha256').update(await readFile(file(path))).digest('hex');
const target='studies/snow-freeze.json';

export async function freeze(){
 const [lib,source,{clips}]=await Promise.all([localLibrary(),read('config/trail.json'),read('assets/studies.json')]);
 const {take,drive,foreSight,swing}=source;
 const actor=await lib.create(take.profile,{quality:'compact'});
 const files=['studies/'+swing.model,'studies/'+take.detected,
              ...[drive.calibration,drive.scaleLabels,take.marks,swing.inputs].map(n=>'studies/marks/'+n)];
 const inputs=Object.fromEntries(await Promise.all(files.map(async name=>[name,await sum(name)])));
 const records=[];
 try{
   for(const name of [drive.original,drive.direct,foreSight.clip,swing.clip]){
     const clip=clips.find(k=>k.id===name);
     if(!clip||clip.take!==take.sha256||clip.start!==take.first||clip.fps!==take.rate||
        clip.frames.length!==take.last-take.first+1)throw Error('Unexpected recording for '+name);
     const output=clip.frames.map((_,k)=>{
       const t=k/clip.fps;
       const pose=actor.rig.sample(t,clip.action,{signal:signalAt(clip,t),transfer:1,guide:false});
       return pose.links.flatMap(l=>{
         const d=l.paw.digits,tip=d[Math.floor(d.length/2)].tip;
         return [tip.z,tip.y,l.wrist.z,l.wrist.y,l.phase.ankle].map(v=>{
           if(!Number.isFinite(v))throw Error('Missing coordinate');
           return Number(v.toFixed(swing.digits));
         });
       });
     });
     records.push({name,clip:digest(clip),frames:output.length,positions:digest(output)});
   }
 }finally{actor.dispose()}
 return {shot:take.sha256,fitThrough:take.fitEnd,inspection:[take.first,take.last],
         later:[take.reviewStart,take.last],inputs,records};
}

if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){
 const result=await freeze();
 if(process.argv.includes('--save'))await writeFile(file(target),JSON.stringify(result,null,2)+'\n',{flag:'wx'});
 else if(digest(await read(target))!==digest(result))throw Error('Stored positions changed');
 console.log(digest(result),result.records.map(r=>[r.name,r.frames]));
}
