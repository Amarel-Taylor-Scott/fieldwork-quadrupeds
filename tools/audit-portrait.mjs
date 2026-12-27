// Same geometric checks as a gait. Change only the pose source.
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {checkLayers} from './audit-layers.mjs';
import {performanceAt} from '../src/encounter.mjs';

export async function audit(options={}){
 const lib=await localLibrary(),s=lib.settings,study=s.blinks;
 const result={};
 for(const [name,event] of Object.entries(study.events)){
   const clip={id:name,species:'fox',start:event.first,frames:{length:event.last-event.first+1},
     fps:study.rate[0]/study.rate[1],action:'look'};
   const cue=f=>performanceAt(s,s.lids.fox,name,f);
   const record=await checkLayers(clip,{staticPose:true,...options},cue);
   result[name]=record;
   console.error(name,record.poses,Object.values(record.coarse).map(v=>v.reversed),
     Object.values(record.detail??{}).map(v=>v.reversed),record.passed);
 }
 return result;
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const result=await audit(JSON.parse(process.argv[2]??'{}'));
 console.log(JSON.stringify(result,null,2));
 if(!Object.values(result).every(v=>v.passed))process.exitCode=1;
}
