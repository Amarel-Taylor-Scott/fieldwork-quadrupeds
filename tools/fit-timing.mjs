// Search the fitting interval only. Speeds are rig units per second at
// the rig's nominal playback rate. These costs are animation preferences.
import {readFile} from 'node:fs/promises';
import {localLibrary} from './local.mjs';
import {pairs,observed,position} from './measure.mjs';
const read=p=>readFile(new URL('../'+p,import.meta.url),'utf8');
const lib=await localLibrary();
const {fitOptions:g,marks}=JSON.parse(await read('config/tracking.json'));
const result={};
for(const [key,c] of Object.entries(marks)){
 const a=await lib.create(key,{quality:'compact'});
 const rows=pairs(await read('studies/marks/'+key+'.csv'));
 const train=rows.filter(r=>r.frame>=c.fit[0]&&r.frame<=c.fit[1]&&r.carpus_x!==null)
     .map(r=>({frame:r.frame,observed:observed(r,c)}));
 const fit=lib.settings.transfer[key],selected=[fit.advance,fit.enter],results=[];
 for(const advance of g.advance)for(const enter of g.entry){
   Object.assign(fit,{advance,enter});
   const samples=train.map(r=>({...r,value:position(a,c,r.frame)}));
   const error=key=>samples.reduce((v,r)=>v+Math.abs(r.value[key]-r.observed[key]),0)/samples.length;
   let prev=null,prevWrist=null;
   const speeds=[],wrist=[],change=[];
   for(let i=0;i<g.samples;i++){
     const limb=a.rig.sample(i/g.rate,c.action,{guide:false}).links[c.leg];
     const v=limb.paw.digits[Math.floor((limb.paw.digits.length-1)/2)].tip,w=limb.wrist;
     if(prev){speeds.push(v.distanceTo(prev)*g.rate);wrist.push(w.distanceTo(prevWrist)*g.rate)}
     if(speeds.length>1)change.push(Math.abs(speeds.at(-1)-speeds.at(-2)));
     prev=v.clone();prevWrist=w.clone();
   }
   const toePeak=Math.max(...speeds),wristPeak=Math.max(...wrist),delta=Math.max(...change);
   const angle=error('angle'),reach=error('reach');
   const score=angle+g.toePenalty*Math.max(0,toePeak-g.toeLimit)+g.carpusPenalty*Math.max(0,wristPeak-g.carpusLimit)+
     g.changeWeight*delta+g.reachWeight*reach;
   results.push({advance,enter,toePeak,wristPeak,delta,angle,reach,score});
 }
 results.sort((a,b)=>a.score-b.score);
 const best=results[0];
 result[key]={best,results,installed:best.advance===selected[0]&&best.enter===selected[1]};
 a.dispose();
}
console.log(JSON.stringify(result,null,2));
