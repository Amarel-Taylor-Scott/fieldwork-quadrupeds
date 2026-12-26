// Project authored landmarks through the actual lens. A shot chooses which
// parts should stay in frame. Intentional crops do not need a blanket waiver.
import {readFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {acorn} from '../src/seed.mjs';
import {T,vec,dispose,mat} from '../src/common.mjs';
import {castPerformance} from '../src/sequence.mjs';

// Include the actual cup scales and the whole stalk. Authoring by eye or
// clipping only the center is unreliable at the edge of a close shot.
function vertices(record,settings){
 const mesh=acorn(record,settings),model=mat(),local=mat(),points=[];
 mesh.updateMatrixWorld(true);
 mesh.traverse(o=>{
   if(!o.geometry)return;
   const p=o.geometry.attributes.position;
   for(let n=0;n<(o.isInstancedMesh?o.count:1);n++){
     model.copy(o.matrixWorld);
     if(o.isInstancedMesh){o.getMatrixAt(n,local);model.multiply(local)}
     for(let i=0;i<p.count;i++)points.push(vec().fromBufferAttribute(p,i).applyMatrix4(model));
   }
 });
 dispose(mesh);
 return points;
}
function points(frame,part){
 const [key,feature]=part.split('.');
 if(!feature)return [frame.objects.get(key).position.clone()];
 const {animal,pose}=frame.players.get(key);
 const toWorld=v=>v.clone().applyMatrix4(animal.root.matrixWorld);
 if(feature==='ears')return pose.ears.map(e=>toWorld(e.at(-1)));
 if(feature==='fore'||feature==='paws'){
   const legs=feature==='fore'?pose.links.slice(0,2):pose.links;
   return legs.map(l=>toWorld(l.paw.point));
 }
 return [frame.locate(part)];
}
function update(row,metric,value,t){
 if(!Number.isFinite(value))throw Error('Non-finite '+metric);
 if(!row[metric]||row[metric].value<value)row[metric]={value,t};
}

export async function measureFraming(doc,check){
 const lib=await localLibrary(),cast=new Map();
 for(const entry of doc.cast)cast.set(entry.id,await lib.create(entry.species,{quality:'compact'}));
 const film=castPerformance(doc,lib.settings,cast),c=lib.settings.woods.render;
 const camera=new T.PerspectiveCamera(undefined,c.aspect,c.near,c.far);
 const rows={},ground={},last=new Map(),cuts=[];
 const props=new Map(doc.props.map(p=>[p.id,vertices(p,lib.settings)]));
 const toScreen=mat(),object=mat(),unit=vec(1,1,1),sample=vec();
 let previous=null;
 const frames=Math.ceil(film.clock.duration*check.fps);
 for(let k=0;k<frames;k++){
   const t=k/check.fps,frame=film.sample(t),id=frame.shot.id;
   const {eye,target,lens}=frame.camera;
   camera.position.copy(eye);camera.fov=lens;camera.lookAt(target);
   camera.updateProjectionMatrix();camera.updateMatrixWorld();
   const row=rows[id]??={};
   toScreen.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse);
   if(previous&&previous.shot!==id){
     for(const rule of check.match??[]){
       if(rule.from!==previous.shot||rule.to!==id)continue;
       const a=previous.landmarks.get(rule.part),b=frame.locate(rule.part).project(camera);
       const dx=(b.x-a.x)/2,dy=(b.y-a.y)/2;
       cuts.push({...rule,dx,dy,distance:Math.hypot(dx,dy)});
     }
   }
   previous={shot:id,landmarks:new Map((check.match??[]).filter(r=>r.from===id).map(r=>[r.part,frame.locate(r.part).project(camera)]))};
   if(!check.subjects[id]?.length)throw Error('Choose visible landmarks for '+id);
   for(const part of check.subjects[id]){
     const prop=frame.objects.get(part);
     if(prop)object.compose(prop.position,prop.rotation,unit).premultiply(toScreen);
     for(const source of props.get(part)??points(frame,part)){
       const point=sample.copy(source).applyMatrix4(prop?object:toScreen);
       if(Math.abs(point.z)>1)throw Error(part+' outside depth range at '+t);
       const item=row[part]??={};
       update(item,'left',(1-point.x)/2,t);
       update(item,'right',(1+point.x)/2,t);
       update(item,'top',(1+point.y)/2,t);
       update(item,'bottom',(1-point.y)/2,t);
     }
   }
   // The support anchor follows the terrain, even while the paw rolls.
   // This measures the director's world placement. Vertex-level drift is
   // checked separately by the stride and replay tests.
   for(const [name,{pose,animal,actor}] of frame.players){
     const actorStats=ground[name]??={pairs:0};
     for(const {id:index,phase,paw} of pose.links){
       const key=name+'.'+index;
       const before=last.get(key);
       const pos=paw.anchor.clone().add(vec(phase.dx??0,0,phase.dz)).applyMatrix4(animal.root.matrixWorld);
       if(phase.loaded&&before&&before.t<frame.time&&frame.time-before.t<=(frame.shot.to-frame.shot.from)/frame.shot.duration/check.fps+lib.settings.acting.limits.snap){
         const d=pos.distanceTo(before.pos)/actor.scale;
         update(actorStats,'placement',d,t);actorStats.pairs++;
       }
       if(phase.loaded)last.set(key,{pos,t:frame.time});
       else last.delete(key);
     }
   }
 }
 const failures=[];
 for(const [shot,parts] of Object.entries(rows))for(const [part,limits] of Object.entries(parts)){
   for(const [edge,{value,t}] of Object.entries(limits))if(value>1-check.inset){
     failures.push({shot,part,edge,margin:1-value,t});
   }
 }
 for(const a of cast.values())a.dispose();
 const matched=cuts.length===(check.match?.length??0)&&cuts.every(c=>c.distance<=c.limit);
 const passed=matched&&!failures.length&&Object.values(ground).every(g=>(g.placement?.value??0)<=check.error);
 return {passed,frames,margin:check.inset,ground,cuts,failures,rows};
}
if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href){
 const file=process.argv[2]??'stories/a-small-return.json';
 const settings=process.argv[3]??file.replace(/\.json$/,'.coverage.json');
 const read=async path=>JSON.parse(await readFile(path,'utf8'));
 const report=await measureFraming(await read(file),await read(settings));
 console.log(JSON.stringify(report,null,2));
 if(!report.passed)process.exitCode=1;
}
