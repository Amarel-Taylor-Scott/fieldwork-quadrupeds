// Sagittal projections of the visible lower hind leg and dorsal landmarks.
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {pairs,observed} from './measure.mjs';
import {withTravel} from '../src/signals.mjs';
import {vec,TAU} from '../src/common.mjs';
const text=path=>readFile(new URL('../'+path,import.meta.url),'utf8');
const read=async path=>JSON.parse(await text(path+'.json'));
export const posture=await read('config/posture');
export const profile=(await read('config/tracking')).marks[posture.profile];
export const trial=(await read('studies/stride')).choice.travel;
const degrees=360/TAU;
const angular=(x,y)=>Math.atan2(y,x)*degrees;

export async function measured(names=['fit','review','check']){
 const c=profile;
 const raw=pairs(await text('studies/marks/'+posture.profile+'.csv'));
 const extra=pairs(await text('studies/marks/posterior.csv'));
 if(extra.length!==raw.length)throw Error('Missing samples');
 return raw.flatMap((row,i)=>{
   const rear=extra[i],frame=row.frame;
   if(frame!==rear.frame)throw Error('Frame clocks differ');
   const segment=names.find(k=>frame>=c[k][0]&&frame<=c[k][1]);
   if(!segment)return [];
   const span=c.heading*(row.nose_x-row.tail_x),markers=observed(row,c);
   const data={
     extension:-c.heading*(rear.hock_x-row.tail_x)/span,
     hockDrop:(rear.hock_y-rear.back_y)/span,
     tilt:angular(-c.heading*(rear.back_x-row.withers_x),row.withers_y-rear.back_y),
     ...markers
   };
   if(rear.end_x!==null&&rear.end_y!==null)
     data.bend=angular(c.heading*(rear.end_x-rear.hock_x),rear.end_y-rear.hock_y);
   if(!Object.values(data).every(Number.isFinite))throw Error('Invalid marker');
   return [{frame,segment,data}];
 });
}

export function projection(a,frame,guide=null){
 const {s,rig}=a,c=profile;
 const phase=1+(frame-c.swingCenter)/trial.cycle;
 const p=rig.sample(phase/s.gait.trotHz,c.action,{signal:withTravel({phase,energy:1,guide},trial)});
 const rear=p.links[posture.leg],h=rear.wrist,e=rear.foot;
 const fore=p.links[c.leg],w=fore.wrist,d=fore.paw.digits,tip=d[Math.floor(d.length/2)].tip;
 const tail=p.tail[0],nose=vec(...s.nose.center).add(vec(...s.neck.origin)).applyMatrix4(p.drive.head);
 const back=vec(...posture.back).applyMatrix4(p.drive[posture.driver]);
 const front=vec(...c.withers).applyMatrix4(p.drive[c.driver]);
 const span=tail.z-nose.z;
 if(!(span>0))throw Error('Body faces the wrong way');
 return {phase,extension:(h.z-tail.z)/span,hockDrop:(back.y-h.y)/span,
   tilt:angular(back.z-front.z,back.y-front.y),bend:angular(h.z-e.z,h.y-e.y),
   noseDrop:(front.y-nose.y)/span,reach:(tip.z-front.z)/span,wristDrop:(front.y-w.y)/span,
   angle:angular(w.z-tip.z,w.y-tip.y),shift:p.support,
   loaded:rear.phase.loaded,q:rear.phase.swing,height:h.y,fore:front.y,
   z:h.z,base:tail.z,top:back.y,span};
}
export function evaluate(a,rows,guide=null){
 const scores=rows.map(row=>({...row,pose:projection(a,row.frame,guide)}));
 const result={};
 for(const segment of new Set(rows.map(row=>row.segment))){
   const included=scores.filter(row=>row.segment===segment),metrics={};
   for(const key of new Set(included.flatMap(row=>Object.keys(row.data)))){
     const valid=included.filter(row=>row.data[key]!=null);
     const errors=valid.map(row=>Math.abs(row.data[key]-row.pose[key]));
     metrics[key]={pairs:errors.length,mae:errors.reduce((a,b)=>a+b)/errors.length};
   }
   result[segment]={metrics};
 }
 return {result,scores};
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const lib=await localLibrary(),a=await lib.create(posture.profile,{quality:'compact'});
 const rows=await measured(process.argv.includes('--development')?['fit','review']:undefined);
 const before=evaluate(a,rows);
 const report={before};
 if(process.argv.includes('--guide')){
   const g=(await read('config/coordination'))[posture.profile];
   const selection=(await Promise.all(['tuning','refinement'].map(k=>read('studies/'+k)))).sort((a,b)=>a.score-b.score)[0];
   if(selection.fit[1]>=profile.check[0]||g.sha256!==profile.sha256)throw Error('Bad guide source');
   report.after=evaluate(a,rows,{...g,gain:selection.gain});
 }
 if(!process.argv.includes('--detail'))for(const value of Object.values(report))delete value.scores;
 console.log(JSON.stringify(report,null,2));a.dispose();
}
