// The sealed values come from the live rig. This step reads no landmarks
// for the evaluation interval, and uses no fitting or prediction code.
import {readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {projected} from '../src/score.mjs';
import {signalAt} from '../src/signals.mjs';

const path=name=>new URL('../'+name,import.meta.url);
const read=async name=>JSON.parse(await readFile(path(name)));
const digest=item=>createHash('sha256').update(JSON.stringify(item)).digest('hex');
const target='studies/clock-freeze.json';

export async function freeze(axes=null){
 const [lib,data,spec,patches,tracking,posture]=await Promise.all([localLibrary(),read('assets/studies.json'),
  read('config/cadence.json'),read('config/patches.json'),read('config/tracking.json'),read('config/posture.json')]);
 const animal=await lib.create(spec.profile,{quality:'compact'});
 const reference=tracking.marks[spec.profile],params={kind:'angle',withers:reference.withers,
   neck:reference.driver,back:posture.back,spine:posture.driver};
 const id=axes?[axes.baseline,axes.clip]:[spec.review.baseline,spec.review.candidate,patches.driver.clip];
 const metrics=axes?['back','muzzle','hock','hockHeight','rearAngle','frontAngle','reach','wristHeight']:
                    ['frontAngle','reach','wristHeight'];
 const records=[];
 try{
   for(const name of id){
     const clip=data.clips.find(k=>k.id===name);
     if(!clip||clip.take!==reference.sha256||clip.start!==spec.first||
         clip.frames.length!==spec.last-spec.first+1)throw Error('Unexpected sample coverage');
     const estimates=clip.frames.map((_,i)=>{
       const time=i/clip.fps,signal=signalAt(clip,time);
       const pose=animal.rig.sample(time,clip.action,{signal,transfer:1,guide:false});
       const {metrics:q}=projected(pose,animal.s,params);
       return metrics.map(k=>Number(q[k].toFixed(spec.fit.digits)));
     });
     if(!estimates.every(r=>r.every(Number.isFinite)))throw Error('Missing estimate');
     records.push({name,input:digest(clip),output:digest(estimates),samples:estimates.length});
   }
 }finally{animal.dispose()}
 return {take:reference.sha256,hd:spec.image.sha256,through:spec.developmentThrough,fitThrough:spec.trainingThrough,
         review:spec.review.window,step:spec.review.spacing,metrics,records};
}

if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){
 const axes=process.argv.includes('--axis')?await read('config/axis.json'):null;
 const result=await freeze(axes);
 const output=axes?'studies/axis-freeze.json':target;
 if(process.argv.includes('--save'))await writeFile(path(output),JSON.stringify(result,null,2)+'\n',{flag:'wx'});
 else if(digest(await read(output))!==digest(result))throw Error('A frozen pose estimate changed');
 console.log(digest(result),result.records.map(r=>[r.name,r.samples]));
}
