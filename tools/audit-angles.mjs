// Reproject the actual model's eye and nose anchors with the same camera
// used for the portrait. Include frames omitted from both angle fits.
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {T,vec,eyeBasis} from '../src/common.mjs';
import {performanceAt} from '../src/encounter.mjs';
import {align,windowAt} from '../src/headshot.mjs';

const read=f=>readFile(new URL('../'+f,import.meta.url),'utf8');
async function observations(file){
 const rows=(await read('studies/marks/'+file)).trim().split(/\r?\n/).slice(1);
 return new Map(rows.map(row=>{
   const [frame,x,y]=row.split(',').map(Number);
   return [frame,{x,y}];
 }));
}
const mean=list=>list.reduce((a,b)=>a+b,0)/list.length;
export async function audit(){
 const lib=await localLibrary(),s=lib.settings;
 const cfg=JSON.parse(await read('config/orientation-study.json'));
 const a=await lib.create('fox',{quality:'compact'});
 const lens=s.woods.render,camera=new T.PerspectiveCamera(30,lens.aspect,lens.near,lens.far);
 const goal=vec(),report={};
 a.root.position.set(...s.gaze.portrait.centre);
 a.root.rotation.y=T.MathUtils.degToRad(s.gaze.portrait.heading);a.root.updateMatrixWorld(true);
 try{
   for(const [id,view] of Object.entries(s.orientation.sessions)){
     const m=view.calibration,eye=eyeBasis(a.s,m.side);
     const known=await observations(id==='turn'?cfg.anchors:cfg.light);
     const errors=[],residuals=[];
     for(const f of view.check.frames){
       const take=m.eyes.find(k=>s.blinks.events[k].first<=f&&s.blinks.events[k].last>=f);
       const [, , ,x,u,v]=s.blinks.events[take].samples.find(row=>row[0]===f);
       const y=(u+v)/2;
       const r=performanceAt(s,s.lids.fox,take,f);
       const p=a.poseAt(r.time,'look',r.input);
       const patch=windowAt(s,take,camera.aspect,1);
       align(camera,goal,r.motion,patch,a,p,eye);
       function project(point){
         const local=point.clone().applyMatrix4(p.drive.head).applyMatrix4(a.root.matrixWorld).project(camera);
         return [patch.x+local.x*patch.width/2,patch.y-local.y*patch.height/2];
       }
       const [ex,ey]=project(eye.center.clone().addScaledVector(eye.n,a.s.eyes.rise));
       const [nx,ny]=project(a.face.nose.position);
       const b=known.get(f);
       const dx=(nx-ex)-(b.x+m.offset[0]-x);
       const dy=(ny-ey)-(b.y+m.offset[1]-y);
       errors.push(Math.hypot(dx,dy));
       residuals.push(Math.hypot(ex-x,ey-y));
     }
     const motion=mean(errors),base=view.check.endpoints.mean;
     const same=Math.abs(motion-view.check.motion.mean)<=s.gaze.audit.rounding;
     report[id]={frames:errors.length,base,motion,peak:Math.max(...errors),origin:mean(residuals),same,
       passed:same&&motion<cfg.thresholds.maxRatio*base&&motion<cfg.thresholds.pixelError};
   }
 }finally{a.dispose()}
 return report;
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const result=await audit();
 console.log(JSON.stringify(result,null,2));
 if(!Object.values(result).every(v=>v.passed))process.exitCode=1;
}
