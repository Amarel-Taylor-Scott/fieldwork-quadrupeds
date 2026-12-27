// Test the actual mesh, including fan edges, after a complete pose update.
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {vec,mat,eyeBasis,lerp} from '../src/common.mjs';
import {blinkFor} from '../src/attention.mjs';
import {chart} from '../src/surface.mjs';
import {margins,ocular,eventTime} from '../src/palpebral.mjs';
import {performanceAt} from '../src/encounter.mjs';

function compare(record,shape,width){
 const errors=[];
 for(const [x,a,b] of record.samples.slice(1,-1)){
   for(const [i,dir] of [1,-1].entries()){
     const chord=lerp(shape.margin(-1,dir,0),shape.margin(1,dir,0),(x+1)/2);
     errors.push((shape.margin(x,dir,0)-chord-[a,b][i])*width/2);
   }
 }
 return {readings:errors.length,mae:errors.reduce((a,e)=>a+Math.abs(e),0)/errors.length,peak:Math.max(...errors.map(Math.abs))};
}

export function profileTest(settings,profile){
 const p=settings.profiles[profile],measured=ocular(settings,profile);
 const before=margins(p,settings.display.detail,profile),after=margins(p,settings.display.detail,profile,measured);
 const [initial,other]=settings.gaze.audit.columnSpan;
 const pair=(record,w)=>({before:compare(record,before,w),after:compare(record,after,w)});
 return {fit:pair(measured.outline,initial),later:pair(settings.blinks.profile,other)};
}

const a=vec(),b=vec(),c=vec(),v=vec(),u=vec(),z=vec(),inverse=mat();
function worst(store,label,value){
 if(!Number.isFinite(value))throw Error('Non-finite value for '+label);
 store[label]=Math.max(store[label],value);
}
function measure(mesh,normal,scale,direction,row,eps){
 const tri=mesh.mesh.geometry.index.array,pos=mesh.pos;
 for(let i=0;i<tri.length;i+=3){
   a.fromArray(pos,tri[i]*3);
   b.fromArray(pos,tri[i+1]*3).sub(a);
   c.fromArray(pos,tri[i+2]*3).sub(a);
   const orientation=v.crossVectors(b,c).dot(normal)*direction/(scale*scale);
   if(!Number.isFinite(orientation))throw Error('Invalid position on '+mesh.mesh.name);
   row.triangles++;
   row.minimum=Math.min(row.minimum,orientation);
   if(orientation<=eps)row.flipped++;
 }
}
function stat(){
 return {triangles:0,minimum:Infinity,flipped:0};
}

// Slower independent reference. Project the entire posed surface, without
// the acceleration structure or the local selection used for runtime support.
export function clearance(animal,r){
 const live=animal.layer==='fur'?animal.fur.velvetMesh:animal.layers.flatMap(g=>g.children).find(
   p=>p.name===(animal.layer==='skin'?'Continuous dermis':'Superficial fascia'));
 const asset={positions:live.geometry.attributes.position.array,triangles:animal.displayMesh.triangles};
 const {head}=animal.pose.drive;
 const cfg=animal.settings.gaze,setup=cfg.cast[animal.asset.id];
 for(const eye of animal.face.eyes.eyes){
   const {n,center,u,v}=eyeBasis(animal.s,eye.sign);
   const world=q=>q.clone().transformDirection(head);
   const map=chart(asset,center.clone().applyMatrix4(head),world(u),world(v),world(n),eye.w*setup.support.radius);
   for(const item of [eye.globe,...eye.borders,...eye.corners.map(k=>k.q)]){
     const inside=item===eye.globe?item.pos.length:item.pos.length*setup.rimSteps/(setup.rimSteps+1);
     const point=vec();
     for(let i=0;i<inside;i+=3){
       point.fromArray(item.pos,i).sub(center);
       const hit=map(point.dot(u),point.dot(v));
       const h=(point.dot(n)-hit.depth)/eye.w;
       if(!Number.isFinite(h))throw Error('Invalid clearance near iris');
       r.samples++;r.minimum=Math.min(r.minimum,h);
       if(h < -cfg.audit.epsilon)r.buried++;
     }
   }
 }
}

export function inspect(animal,r){
 const p=animal.pose,eyes=animal.face.eyes.eyes;
 const skin=animal.fur.velvetMesh.geometry.attributes.position.array;
 const {audit:cfg}=animal.settings.gaze;
 const face=p.state.face;
 inverse.copy(p.drive.head).invert();
 r.frames++;
 if(face.lids.every(v=>v===1))r.closed++;
 if(face.lids[1]===1&&face.lids[0]===0)r.single++;
 for(const eye of eyes){
   const blink=blinkFor(face,eye.sign);
   const {n}=eyeBasis(animal.s,eye.sign);
   const {frame,globe,borders,w,corners}=eye;
   const count=frame.length;
   r.missing+=eye.missed;
   const layers=eye.globe.pos.length/(count*3);
   if(globe.mesh.visible!==(blink<1)&&Math.abs(1-blink)>Number.EPSILON)r.wrongState++;
   for(let i=0;i<count;i++){
     const high=i+count*(layers-1);
     a.fromArray(globe.pos,3*i);
     b.fromArray(globe.pos,3*high);
     if(blink===1)worst(r,'closure',a.distanceTo(b));
     else {
       if(a.y>b.y+cfg.epsilon)r.inverted++;
       if(i===0||i===count-1)worst(r,'tip',a.distanceTo(b));
     }
     if(i===Math.floor(count/2)){
       const gap=w*(eye.margin(0,1,0)-eye.margin(0,-1,0))*(1-blink);
       worst(r,'gapError',Math.abs(b.y-a.y-gap));
     }
     for(let k=0;k<2;k++){
       const band=borders[k],edge=band.pos.length-3*(count-i);
       // Rebuild the barycentric point independently from the deformed pelt.
       const {site}=frame[i].rim[k];
       site.at(skin,u).applyMatrix4(inverse);
       worst(r,'skin',u.distanceTo(z.fromArray(band.pos,edge)));
       v.fromArray(band.pos,3*i).sub(k?b:a);
       worst(r,'gapAtRim',v.length());
     }
   }
   for(const hair of eye.lashes){
     const p=hair.mesh.geometry.attributes.position.array,coords=hair.band.pos;
     if(hair.endOfLid)r.cornerRoots+=hair.records.length;
     for(const [j,root] of hair.records.entries()){
       const pt=a.fromArray(p,9*j).lerp(b.fromArray(p,9*j+3),.5);
       z.fromArray(coords,root.a).multiplyScalar(root.p)
         .addScaledVector(b.fromArray(coords,root.b),root.q)
         .addScaledVector(c.fromArray(coords,root.c),root.r);
       worst(r,'rootError',z.distanceTo(pt));r.roots++;
       if(!Number.isFinite(v.fromArray(p,9*j+6).distanceTo(pt)))throw Error('Invalid tip');
     }
   }
   borders.forEach((band,k)=>measure(band,n,w,eye.sign*(k===0?1:-1),r.lids,cfg.orientation));
   for(const {q,end,arc,j} of corners){
     measure(q,n,w,eye.sign*end,r.corners,cfg.orientation);
     const h=q.pos.length/(arc.length*3);
     for(let k=0;k<h;k++)for(let side=0;side<2;side++){
       a.fromArray(q.pos,3*(k*arc.length+side*(arc.length-1)));
       b.fromArray(borders[side].pos,3*(k*count+j));
       worst(r,'corner',a.distanceTo(b));
     }
     for(let i=0;i<arc.length;i++){
       arc[i].site.at(skin,u).applyMatrix4(inverse);
       v.fromArray(q.pos,3*((h-1)*arc.length+i));
       worst(r,'skin',u.distanceTo(v));
     }
   }
 }
}

export function empty(){
 return {frames:0,closed:0,single:0,missing:0,wrongState:0,tip:0,inverted:0,gapAtRim:0,gapError:0,corner:0,skin:0,closure:0,
   roots:0,cornerRoots:0,rootError:0,lids:stat(),corners:stat(),shells:{}};
}
export function gates(r,s){
 const e=s.gaze.audit.epsilon;
 return {closure:r.closed>0&&r.single>0&&r.closure<=e&&r.wrongState===0,
   anchors:r.missing===0&&r.skin<=e&&r.tip<=e&&r.corner<=e&&r.gapAtRim===0,
   fringe:r.roots>r.cornerRoots&&r.cornerRoots>0&&r.rootError<=e,
   shell:s.gaze.audit.shells.every(layer=>r.shells[layer]?.samples>0&&r.shells[layer].buried===0),
   aperture:r.inverted===0&&r.gapError<=e,
   lids:r.lids.triangles>0&&r.lids.flipped===0,corners:r.corners.triangles>0&&r.corners.flipped===0};
}

export async function audit(options={}){
 const lib=await localLibrary(),s=lib.settings,cfg=s.gaze.audit;
 const n=options.steps??cfg.sparse;
 if(!Number.isInteger(n)||n<1||n>cfg.steps)throw Error('Unexpected sample spacing');
 const report={subdivisions:n,source:s.blinks.source,profiles:{}};
 for(const key of cfg.profiles){
   const summary={profile:profileTest(s,key),samples:{}};
   const spec=s.lids[s.gaze.cast[key].library];
   for(const quality of options.models??cfg.models){
     const animal=await lib.create(key,{quality});
     const row=empty();
     try{
       for(const [name,ev] of Object.entries(s.blinks.events)){
         const before=row.frames;
         for(let i=ev.first*n;i<=ev.last*n;i++){
           const f=i/n;
           const cue=performanceAt(s,spec,name,f);
           const displayed=eventTime(s.blinks,ev,f);
           const offset=cue.time-displayed;
           const performance={...cue.input.performance,blink:0};
           const {blink:_,...control}=cue.input;
           const input={...control,performance,blinkEvent:{at:offset,name}};
           if(i===ev.first*n)animal.reset();
           const p=animal.step(cue.time,'look',input);
           if(Math.abs(p.state.face.blink-cue.blink)>cfg.epsilon)throw Error('Playback clock mismatch');
           if(cue.input.single&&p.state.face.lids[0]!==0)throw Error('Opposite eye moved on a single-side cue');
           inspect(animal,row);
         }
         console.error(key,quality,name,row.frames-before,'poses',row.lids.flipped,row.corners.flipped,'folds');
       }
       for(const layer of cfg.shells){
         animal.show(layer);
         const shell=row.shells[layer]={samples:0,minimum:Infinity,buried:0};
         for(const blink of cfg.contacts){
           animal.poseAt(s.gaze.portrait.time,'look',{blink});
           clearance(animal,shell);
         }
       }
       row.gates=gates(row,s);
       summary.samples[quality]=row;
     }finally{animal.dispose()}
   }
   report.profiles[key]=summary;
 }
 return report;
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const result=await audit(JSON.parse(process.argv[2]??'{}'));
 console.log(JSON.stringify(result,null,2));
 for(const v of Object.values(result.profiles))for(const r of Object.values(v.samples)){
   if(!Object.values(r.gates).every(Boolean))process.exitCode=1;
 }
}
