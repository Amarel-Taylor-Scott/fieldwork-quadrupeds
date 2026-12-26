// Compare sagittal projections at fixed source frame numbers. All pose
// positions come from the exact same articulated rig used by the renderer.
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {withTravel} from '../src/signals.mjs';
import {localLibrary} from './local.mjs';
import {vec,TAU} from '../src/common.mjs';

const read=p=>readFile(new URL('../'+p,import.meta.url),'utf8');
const radians=360/TAU;
export function pairs(csv){
 const [header,...lines]=csv.trim().split(/\r?\n/),keys=header.split(',');
 return lines.map(line=>{
   const row=line.trim().split(',');
   if(row.length!==keys.length)throw Error('Incomplete marks');
   return Object.fromEntries(keys.map((key,i)=>[key,row[i]===''?null:Number(row[i])]));
 });
}

export function position(animal,c,f,transfer=1,travel=null){
 const {s,rig}=animal;
 const phase=1+(f-c.swingCenter)/c.cycle;
 const t=phase/s.gait.trotHz;
 const signal=travel?withTravel({phase,energy:1},travel):null;
 const p=rig.sample(t,c.action,{transfer,signal,guide:false});
 const w=p.links[c.leg].wrist,d=p.links[c.leg].paw.digits;
 const tip=d[Math.floor(d.length/2)].tip;
 const nose=vec(...s.nose.center).add(vec(...s.neck.origin)).applyMatrix4(p.drive.head);
 const rear=p.tail[0],back=vec(...c.withers).applyMatrix4(p.drive[c.driver]);
 const span=rear.z-nose.z;
 if(!(span>0))throw Error('Body faces the wrong way');
 return {time:t, phase, wrist:[w.z,w.y],toe:[tip.z,tip.y],tip:[nose.z,nose.y],
   noseDrop:(back.y-nose.y)/span, reach:(tip.z-back.z)/span,
   wristDrop:(back.y-w.y)/span,angle:Math.atan2(w.y-tip.y,w.z-tip.z)*radians};
}

export function observed(r,c){
 const h=c.heading,span=h*(r.nose_x-r.tail_x);
 if(!(span>0))throw Error('Invalid image projection');
 const data={noseDrop:(r.nose_y-r.withers_y)/span};
 if(r.carpus_x===null)return data;
 data.angle=Math.atan2(r.toe_y-r.carpus_y,h*(r.toe_x-r.carpus_x))*radians;
 data.reach=-h*(r.toe_x-r.withers_x)/span;
 data.wristDrop=(r.carpus_y-r.withers_y)/span;
 return data;
}

const avg=values=>values.reduce((x,y)=>x+y,0)/values.length;
export async function check(options={}){
 const lib=await localLibrary();
 const settings=JSON.parse(await read('config/tracking.json'));
 const spacing=JSON.parse(await read('studies/spacing.json'));
 const best=JSON.parse(await read('studies/stride.json'));
 const result={};
 for(const [key,c] of Object.entries(settings.marks)){
   const a=await lib.create(key,{quality:'compact'});
   const rows=pairs(await read('studies/marks/'+key+'.csv'));
   if(spacing.sha256!==c.sha256||spacing.framesRead[1]>=c.check[0])throw Error('Timing includes reserved data');
   if(best.sha256!==c.sha256||best.frames[1]>=c.check[0])throw Error('Tuning includes reserved data');
   const chosen=best.choice.travel;
   result[key]={};
   for(const split of options.segments??['fit','review','check']){
     const [start,end]=c[split];
     const section=rows.filter(r=>r.frame>=start&&r.frame<=end);
     const scores=section.map(r=>({frame:r.frame,observed:observed(r,c),
       original:position(a,c,r.frame,0),fitted:position(a,c,r.frame,1),
       aligned:position(a,{...c,cycle:spacing.cycle},r.frame,1),
       tuned:position(a,{...c,cycle:chosen.cycle},r.frame,1,chosen)}));
     const errors={};
     for(const metric of ['angle','wristDrop','reach','noseDrop']){
       const measured=scores.filter(r=>metric in r.observed);
       if(!measured.length)throw Error('No measurements for '+metric);
       const score=type=>avg(measured.map(r=>Math.abs(r[type][metric]-r.observed[metric])));
       errors[metric]={pairs:measured.length,original:score('original'),fitted:score('fitted'),aligned:score('aligned'),tuned:score('tuned')};
     }
     result[key][split]={errors,...(options.detail?{scores}:{})};
   }
   a.dispose();
 }
 return result;
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const segments=process.argv.includes('--development')?['fit','review']:undefined;
 console.log(JSON.stringify(await check({segments,detail:process.argv.includes('--detail')}),null,2));
}
