// Check moving attachments against the evaluated surface at each instant.
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {meshCheck} from './audit-story.mjs';
import {vec,mat} from '../src/common.mjs';

const spec=JSON.parse(await readFile(new URL('../config/audit.json',import.meta.url))).face;
export function examineFace(animal){
 const {face,solver,s,inners}=animal;
 const row={surfaces:0,triangles:0,reversed:0,badFrames:0,first:[],byDriver:{},min:Infinity,
    hinge:0,rootError:0,lipError:0,missed:0,maxRise:0,maxClosed:0,minOpen:Infinity,shift:0,
    span:0,mandible:0,samples:0,rootCount:face.records.length,nasalSamples:face.nose.userData.anchor.length};
 const skin=animal.fur.velvetMesh.geometry.attributes.position.array;
 const nose=face.nose.children[0].geometry.attributes.position.array;
 const a=vec(),b=vec(),inverse=mat();
 // Compare against a closed jaw at precisely the same pose.
 animal.poseAt(spec.clock,'look',{jaw:0,blink:0});
 const first=solver.skin.slice();
 animal.poseAt(spec.clock,'look',{jaw:1,blink:0});
 for(const {j} of solver.face.anchors){
   row.shift=Math.max(row.shift,a.fromArray(first,j).distanceTo(b.fromArray(solver.skin,j)));
 }
 for(let i=0;i<spec.samples;i++){
   const jaw=i/(spec.samples-1),blink=1-jaw;
   const mode=spec.modes[i%spec.modes.length];
   const t=spec.clock+jaw*spec.duration;
   const pose=animal.poseAt(t,mode,{blink,jaw});
   const {world,pivot}=pose.jaw;
   row.samples++;
   meshCheck(animal,row,t);
   row.hinge=Math.max(row.hinge,a.copy(pivot).applyMatrix4(world).distanceTo(b.copy(pivot).applyMatrix4(pose.drive.head)));
   const model=inners.shells.objects.mandible.matrix;
   row.mandible=Math.max(row.mandible,...model.elements.map((x,k)=>Math.abs(x-world.elements[k])));
   inverse.copy(pose.drive.head).invert();
   for(const eye of face.eyes.eyes){
     row.missed+=eye.missed;
     if(blink===1)row.maxClosed=Math.max(row.maxClosed,eye.height);
     if(blink===0)row.minOpen=Math.min(row.minOpen,eye.height);
   }
   for(const {site,base,points} of face.records){
     site.at(skin,a).applyMatrix4(inverse);
     row.rootError=Math.max(row.rootError,a.distanceTo(base.position),a.distanceTo(points[0]));
   }
   for(const {rows} of face.seam.sides){
     for(const {site,point} of rows){
       site.at(skin,a).applyMatrix4(inverse);
       row.lipError=Math.max(row.lipError,a.distanceTo(point));
     }
   }
   face.nose.userData.anchor.forEach((site,j)=>{
     site.at(skin,a).applyMatrix4(inverse);
     b.fromArray(nose,3*j).add(face.nose.position);
     row.maxRise=Math.max(row.maxRise,a.distanceTo(b));
   });
   row.span=Math.max(row.span,pose.jaw.angle);
   face.parent.traverse(p=>{
     if(p.geometry&&p.geometry.attributes.position.array.some(x=>!Number.isFinite(x)))throw Error('Invalid feature '+p.name);
   });
 }
 row.gates={hinge:row.hinge<spec.epsilon&&row.mandible<spec.epsilon&&row.span>0,
   eyes:row.missed===0&&row.maxClosed<spec.epsilon&&row.minOpen>spec.threshold,
   attachments:row.rootError<spec.epsilon&&row.lipError<spec.epsilon&&row.rootCount>0,
   skin:row.reversed===0&&row.shift>spec.threshold&&row.min>0,
   profile:row.maxRise<s.nose.radii[2]*spec.limit};
 return row;
}

export async function audit(names=[],quality='compact'){
 const lib=await localLibrary(),result={};
 for(const key of names.length?names:Object.keys(lib.settings.profiles)){
   const a=await lib.create(key,{quality});
   try{
     result[key]=examineFace(a);
     console.error(key,result[key].gates);
   }finally{a.dispose()}
 }
 return result;
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const args=process.argv.slice(2);
 const out=await audit(args.filter(a=>a!=='--refined'),args.includes('--refined')?'studio':'compact');
 console.log(JSON.stringify(out,null,2));
 if(Object.values(out).some(x=>!Object.values(x.gates).every(Boolean)))process.exitCode=1;
}
