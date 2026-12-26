// Frame measurements use the same pose function as the movie, without a renderer.
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {castPerformance} from '../src/sequence.mjs';
import {T,vec,TAU} from '../src/common.mjs';

const limits=JSON.parse(await readFile(new URL('../config/audit.json',import.meta.url))).story;
const toDegrees=360/TAU;
export function meshCheck(animal,row,t){
 const {skin:p,norm:n,graph}=animal.solver,f=animal.asset.triangles;
 const a=vec(),b=vec(),c=vec(),u=vec(),v=vec(),w=vec();
 let count=0,min=Infinity,index;
 for(let k=0;k<f.length;k+=3){
   const i=3*f[k],j=3*f[k+1],h=3*f[k+2];
   a.fromArray(p,i);b.fromArray(p,j).sub(a);c.fromArray(p,h).sub(a);
   u.fromArray(n,i).add(v.fromArray(n,j)).add(w.fromArray(n,h)).normalize();
   const area=b.cross(c).dot(u)/graph.area[k/3];
   if(!Number.isFinite(area))throw Error('Non-finite triangle');
   if(area<min){min=area;index=k}
   if(area<=0)count++;
 }
 row.surfaces++;
 row.triangles+=f.length/3;
 row.reversed+=count;
 if(count){
   row.badFrames++;
   const name=animal.asset.drivers[animal.asset.indices[f[index]*animal.asset.influences]];
   row.byDriver[name]=(row.byDriver[name]??0)+1;
   if(row.first.length<limits.maxRows)row.first.push({t,min,count,name});
 }
 if(min<row.min){row.min=min;row.worstAt=t}
}
function range(row,key,v,t){
 if(!Number.isFinite(v))throw Error('Non-finite '+key);
 const r=row[key]??={low:v,high:v,minAt:t,maxAt:t,n:0};
 r.n++;
 if(v<r.low){r.low=v;r.minAt=t}
 if(v>r.high){r.high=v;r.maxAt=t}
}
export async function auditStory(doc,{fps=limits.fps,detail=limits.detail,shot='',start=0,end=Infinity,quiet=false}={}){
 const lib=await localLibrary();
 const map=new Map(),people={};
 for(const a of doc.cast){
   map.set(a.id,await lib.create(a.species,{quality:'compact'}));
   people[a.id]={surfaces:0,triangles:0,reversed:0,badFrames:0,first:[],byDriver:{},min:Infinity};
 }
 const film=castPerformance(doc,lib.settings,map);
 const cuts={},parts={},frames=Math.ceil(film.clock.duration*fps);
 const camera=new T.PerspectiveCamera(30,lib.settings.woods.render.aspect,lib.settings.woods.render.near,lib.settings.woods.render.far);
 const before=new Map();
 let previous,steps=0;
 for(let i=0;i<frames;i++){
   const t=i/fps,item=film.clock.sample(t);
   if((shot&&item.shot.id!==shot)||item.time<start||item.time>end)continue;
   const fine=detail>0&&i%detail===0;
   const f=film.sample(t),id=f.shot.id;
   const r=cuts[id]??={frames:0};
   const view=f.camera,c=view.target.clone().sub(view.eye);
   camera.position.copy(view.eye);camera.fov=view.lens;camera.lookAt(view.target);
   camera.updateProjectionMatrix();camera.updateMatrixWorld();
   range(r,'focus',c.length(),t);r.frames++;steps++;
   const follow=previous&&id===previous.id;
   if(follow)range(r,'yawPitch',c.angleTo(previous.c)*fps*toDegrees,t);
   else if(!quiet)console.error(id,t.toFixed(2));
   for(const [name,{animal,cue,pose,actor}] of f.players){
     const row=people[name];
     range(row,'error',pose.overlay.chainError,t);
     range(row,'reposition',pose.overlay.correction,t);
     const joints=pose.links.flatMap(l=>l.chain).concat(pose.collar,pose.tail);
     const last=before.get(name);
     if(follow&&last)range(row,'jump',Math.max(...joints.map((p,k)=>p.distanceTo(last[k]))),t);
     before.set(name,joints.map(p=>p.clone()));
     if(fine){
       animal.step(cue.time,cue.mode,cue.input,false);
       meshCheck(animal,row,t);
       range(row,'push',animal.solver.metric.push,t);
       const {margin}=animal.pose.balance;
       if(pose.state.rise>limits.raise&&margin!=null)range(row,'balance',margin,t);
       if(pose.state.rise>limits.raise){
         for(const ear of pose.ears){
           const tip=ear[1].clone().applyMatrix4(animal.root.matrixWorld).project(camera);
           if(Math.abs(tip.x)<1&&tip.z<1)range(r,'earTopNdc',tip.y,t);
         }
       }
     }
   }
   for(const [name,o] of f.objects){
     const prop=doc.props.find(p=>p.id===name),p=parts[name]??={};
     range(p,'floor',o.position.y-o.floor,t);
     if(o.action==='push')range(p,'noseRadii',o.position.distanceTo(f.locate(prop.pass.by+'.nose'))/prop.radius,t);
     if(o.action==='carry'){
       const by=prop.take.by,owner=f.players.get(by);
       range(p,'mouthRadii',o.position.distanceTo(f.locate(by+'.mouth'))/prop.radius,t);
       if(owner.pose.state.rise>limits.raise){
         const dist=v=>v.clone().applyMatrix4(owner.animal.root.matrixWorld).distanceTo(o.position)/prop.radius;
         for(const hand of owner.pose.links.slice(0,2))
           range(p,'grip',Math.min(...hand.paw.digits.map(d=>dist(d.tip))),t);
       }
     }
   }
   previous={id,c};
 }
 for(const a of map.values())a.dispose();
 const gates={
   samples:steps>0,
   joints:Object.values(people).every(r=>r.error?.high<limits.precision&&r.reposition.high<limits.precision),
   transitions:Object.values(people).every(r=>(r.jump?.high??0)<limits.jump),
   surface:detail?Object.values(people).every(r=>r.surfaces&&r.reversed===0):null,
   support:Object.values(parts).every(r=>r.floor.low>=-limits.precision),
   grip:Object.values(parts).every(r=>!r.grip||r.grip.low>=limits.gripLow&&r.grip.high<=limits.gripHigh),
   camera:Object.values(cuts).every(r=>(r.yawPitch?.high??0)<limits.turnRate)
 };
 return {title:doc.title,seconds:film.clock.duration,fps,steps,detail,shot,gates,limits,people,parts,cuts};
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const story=JSON.parse(await readFile(process.argv[2]||new URL('../stories/a-small-return.json',import.meta.url)));
 const options=process.argv[3]?JSON.parse(process.argv[3]):{};
 const report=await auditStory(story,options);
 console.log(JSON.stringify(report,null,2));
 if(Object.values(report.gates).includes(false))process.exitCode=1;
}
