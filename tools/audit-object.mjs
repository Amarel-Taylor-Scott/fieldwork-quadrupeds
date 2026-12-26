import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {castPerformance} from '../src/sequence.mjs';
import {vec,mat} from '../src/common.mjs';
import {contactField} from '../src/clearance.mjs';

export function nearest(animal,object,radius,field){
 const {nose}=animal.face;
 const point=vec(),bestPoint=vec();
 const toFruit=mat().makeRotationFromQuaternion(object.rotation.clone().invert())
   .multiply(mat().makeTranslation(...object.position.clone().negate().toArray()))
   .multiply(animal.root.matrixWorld).multiply(animal.pose.drive.head);
 const xyz=nose.children[0].geometry.attributes.position.array;
 let distance=Infinity,id;
 for(let k=0;k<xyz.length;k+=3){
   point.fromArray(xyz,k).add(nose.position).applyMatrix4(toFruit).divideScalar(radius);
   const d=field(point.x,point.y,point.z);
   if(d<distance){bestPoint.copy(point);distance=d;id=k/3}
 }
 return {distance,id,local:bestPoint.toArray()};
}

export async function audit(story,options={}){
 const lib=await localLibrary();
 const {settings}=lib,spec=settings.woods.seedBody,c=spec.contact;
 const animals=new Map(),result={};
 for(const a of story.cast)animals.set(a.id,await lib.create(a.species,{quality:options.quality??'studio'}));
 const field=contactField(spec),film=castPerformance(story,settings,animals);
 const fps=options.fps??settings.acting.edit.fps;
 try{
   for(const prop of story.props){
     const pass=prop.pass;
     if(!pass)continue;
     const rows=[],temporal=options.temporal??c.temporal;
     for(let i=0;i<Math.ceil(film.clock.duration*fps);i++){
       const s=i/fps,t=film.clock.sample(s).time;
       if(t<pass.at-temporal||t>pass.release+temporal)continue;
       const frame=film.sample(s,'seek'),o=frame.objects.get(prop.id),a=animals.get(pass.by);
       const {distance,id,local}=nearest(a,o,prop.radius,field);
       rows.push({frame:i,t,distance,id,local,action:o.action,position:o.position.toArray()});
     }
     const active=rows.filter(r=>r.action==='push'),d=active.map(r=>r.distance);
     const min=Math.min(...d),max=Math.max(...d);
     const deepest=Math.min(...rows.map(r=>r.distance));
     const t=pass.release,h=c.velocityStep;
     const key=dt=>film.props.get(prop.id)(t+dt).position;
     const enter=key(0).sub(key(-h)).divideScalar(h);
     const leave=key(h).sub(key(0)).divideScalar(h);
     const delta=leave.distanceTo(enter);
     result[prop.id]={samples:active.length,min,max,deepest,rows,delta,
       passed:d.length>0&&deepest>=-c.penetration&&max<c.margin&&delta<c.velocityLimit};
   }
 }finally{for(const animal of animals.values())animal.dispose()}
 return result;
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const story=JSON.parse(await readFile(process.argv[2]||new URL('../stories/a-small-return.json',import.meta.url)));
 const result=await audit(story,JSON.parse(process.argv[3]??'{}'));
 console.log(JSON.stringify(result,null,2));
 if(Object.values(result).some(x=>!x.passed))process.exitCode=1;
}
