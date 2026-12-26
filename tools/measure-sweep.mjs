// Compare only measured stations reached by both projected tails.
import {readFile} from 'node:fs/promises';
import {localLibrary} from './local.mjs';
import {profile,trial,posture} from './measure-pair.mjs';
import {withTravel} from '../src/signals.mjs';
import {vec,lerp} from '../src/common.mjs';
const data=JSON.parse(await readFile(new URL('../studies/outline.json',import.meta.url)));
if(data.sha256!==profile.sha256)throw Error('Unknown recording');
const lib=await localLibrary();
const a=await lib.create(posture.profile,{quality:'compact'});
const guide=lib.settings.coordination[posture.profile];
function lines(frame,g){
 const phase=1+(frame-profile.swingCenter)/trial.cycle;
 const p=a.rig.sample(phase/a.s.gait.trotHz,profile.action,{signal:withTravel({phase,energy:1,guide:g},trial)});
 const {tail,drive}=p;
 const nose=vec(...a.s.neck.origin).add(vec(...a.s.nose.center)).applyMatrix4(drive.head);
 const span=tail[0].z-nose.z;
 return data.stations.map(s=>{
   const z=tail[0].z+span*s;
   const j=tail.findIndex(v=>v.z>=z);
   if(j<=0)return null;
   const [u,v]=[tail[j-1],tail[j]],mix=(z-u.z)/(v.z-u.z);
   return (tail[0].y-lerp(u.y,v.y,mix))/span;
 });
}
const result={};
for(const name of ['fit','review','check']){
 const [first,end]=profile[name];
 const samples=data.samples.filter(r=>r.frame>=first&&r.frame<=end);
 let before=0,after=0,total=0,visible=0,past=0;
 for(const {frame,depth} of samples){
   const orig=lines(frame,null),fitted=lines(frame,guide);
   for(let i=0;i<depth.length;i++){
     if(depth[i]==null)continue;
     visible++;
     if(orig[i]==null||fitted[i]==null)continue;
     before+=Math.abs(orig[i]-depth[i]);
     after+=Math.abs(fitted[i]-depth[i]);
     if(data.stations[i]>guide.sweep.limit)past++;
     total++;
   }
 }
 if(!total)throw Error('No overlapping projections');
 result[name]={frames:samples.length,visible,compared:total,beyondFit:past,before:before/total,after:after/total};
}
a.dispose();
console.log(JSON.stringify(result,null,2));
