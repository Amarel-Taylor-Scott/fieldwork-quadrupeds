// Deterministic measurements in normalized rig units. JSON is emitted on
// stdout so multiple runs can be kept side by side without touching assets.
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {T,vec,clamp,lerp,TAU} from '../src/common.mjs';
import {articulation} from '../src/articulation.mjs';
import {tissue} from '../src/tissue.mjs';
import {accelerator} from '../src/kernels.mjs';

const spec=JSON.parse(await readFile(new URL('../config/audit.json',import.meta.url)));
const RAD=360/TAU;
const percentile=(ar,q)=>ar[Math.round(q*(ar.length-1))];
const max=ar=>ar.reduce((a,b)=>Math.max(a,b),-Infinity);
const low=ar=>ar.reduce((a,b)=>Math.min(a,b),Infinity);
const average=ar=>ar.length?ar.reduce((a,b)=>a+b,0)/ar.length:null;

export function kinematic(rig,settings,specification=spec.kinematic){
 const {samples,chainTolerance}=specification;
 let chain=0,poses=0,bend=0,compression=0,axial=0,peak=0,reposition=0,air=0,released=0;
 for(const {id} of settings.dynamics.studies){
   for(let i=0;i<samples;i++){
     const pose=rig.sample(i*settings.dynamics.clock.duration/samples,id);
     const m=pose.overlay;
     if(!Number.isFinite(m.chainError)||pose.bindings.some(b=>b.elements.some(x=>!Number.isFinite(x))))
       throw Error('Non-finite pose in '+id);
     poses++;peak=Math.max(peak,m.ligament);
     chain=Math.max(chain,m.chainError);reposition=Math.max(reposition,m.correction);
     bend=Math.max(bend,m.bending);axial=Math.max(axial,m.shortening);compression=Math.max(compression,m.compression);
     if(pose.links.every(l=>!l.phase.loaded)){
       air++;released=Math.max(released,m.bending,m.shortening,m.compression);
     }
   }
 }
 return {poses,chain,reposition,peak,axial,bend,compression,air,released,pass:Math.max(chain,reposition,released)<chainTolerance};
}

export function contactCheck(animal,mode,option={},c=spec.contact){
 const {s,rig,solver,asset}=animal;
 const {flow}=animal.settings.dynamics;
 const hz=mode==='run'?s.gait.trotHz*flow.runRate:mode==='trot'?s.gait.trotHz:s.gait.walkHz;
 const feet=solver.feet.map((row,k)=>{
   const v=vec(),where=rig.links[k].points.at(-1);
   return row.reduce((a,i)=>{
     v.fromArray(asset.positions,3*i).sub(where);
     const weight=Math.hypot(Math.abs(v.x)-s.pads.spread*.5,v.z+c.anchor*s.pads.length);
     return weight<a.weight?{weight,id:i}:a;
   },{weight:Infinity});
 });
 const drift=[],pitches=[],toes=[],pressures=[],gaps=[],loads=[],swingGaps=[];
 let pushes=0,above=0,worst=0,transfer=0,largest=0,overlap=0,moving=0;
 let last=feet.map(()=>null);
 const [from,to]=c.plateau,n=c.samples*c.cycles;
 solver.reset();
 for(let i=0;i<=n;i++){
   const p=rig.sample(i/(c.samples*hz),mode,option);
   solver.step(p);
   const {state}=p,sin=Math.sin(state.slope),cos=Math.cos(state.slope);
   const world=(y,z)=>cos*(z-state.distance)-sin*(y+state.distance*Math.tan(state.slope));
   const dt=state.step/c.samples/cos;
   for(const link of p.links){
     const {id,phase,paw}=link,row=solver.metric.gaps[id];
     pitches.push(phase.ankle*RAD);toes.push((phase.ankle+phase.bend)*RAD);pressures.push(phase.pressure);
     if(row.loaded){
       gaps.push(row.after);
       const j=3*feet[id].id;
       const tangential=world(solver.skin[j+1],solver.skin[j+2]);
       const actual=phase.stance;
       const compare=actual>=from&&actual<=to;
       const prev=last[id];
       if(prev&&prev.stance<actual){
         if(compare&&prev.compare){
           const slip=Math.abs(tangential-prev.tangential);
           drift.push(slip/dt);largest=Math.max(largest,slip);
         }
         // Track the very same material point which was lowest at the
         // preceding frame. Switching to the new lowest point overstates
         // slip on a rolling paw. Report in distance per stride distance.
         const a=prev.support*3;
         const arc=Math.abs(world(solver.skin[a+1],solver.skin[a+2])-prev.world);
         if(prev.height<c.snap&&solver.skin[a+1]*cos+solver.skin[a+2]*sin<c.snap){
           loads.push(arc/dt);
           transfer+=arc;moving+=dt;
         }
       }
       let support=null,minimum=Infinity;
       for(const v of solver.feet[id]){
         const h=solver.skin[v*3+1]*cos+solver.skin[v*3+2]*sin;
         if(h<minimum){minimum=h;support=v}
       }
       last[id]={world:world(solver.skin[support*3+1],solver.skin[support*3+2]),height:minimum,
         compare,support,tangential,stance:actual};
     }else{
       if(phase.fold>c.plateau[1])swingGaps.push(row.after);
       last[id]=null;
     }
   }
   pushes=Math.max(pushes,solver.metric.push);
   for(let j=0;j<solver.skin.length;j+=3){
     const depth=solver.skin[j+1]*cos+solver.skin[j+2]*sin;
     if(!Number.isFinite(depth))throw Error('Non-finite surface');
     worst=Math.min(depth,worst);
   }
 }
 loads.sort((a,b)=>a-b);
 const result={steps:n,stanceSamples:gaps.length,midstanceFrames:drift.length,
    pitchDegrees:[low(pitches),max(pitches)],digitalPitch:[low(toes),max(toes)],
    maxLoad:max(pressures),maxGroundGap:max(gaps),penetration:-worst,
    supportSlipFraction:transfer/moving,slipFraction95:percentile(loads,.95),
    midstanceSlipFraction:average(drift),largestMidstanceDelta:largest,
    minSwingGap:low(swingGaps),initialPush:pushes};
 return {...result,pass:!!drift.length&&max(gaps)<=c.tolerance&&-worst<c.floor&&low(swingGaps)>c.floor};
}

export function surfaceCheck(animal,mode,samples=spec.surface.samples){
 const {rig,solver,settings,asset}=animal,{edges,lengths}=solver.graph;
 let areaMin=Infinity,worst=0,inversions=0,negativeFrames=0,edgeMin=Infinity,edgeMax=0,total=0,maxSlip=0,extreme=0;
 const p=solver.skin,n=solver.norm,a=vec(),b=vec(),d=vec(),x=vec(),u=vec(),v=vec(),f=asset.triangles;
 solver.reset();
 const ratio=new Float32Array(lengths.length);
 for(let frame=0;frame<samples;frame++){
   const pose=rig.sample((frame+.5)*settings.dynamics.clock.duration/samples,mode);
   solver.reset();solver.step(pose);
   maxSlip=Math.max(solver.metric.slip,maxSlip);
   for(let k=0;k<lengths.length;k++){
     const r=ratio[k]=a.fromArray(p,3*edges[2*k]).distanceTo(b.fromArray(p,3*edges[2*k+1]))/lengths[k];
     worst=Math.max(worst,r);
     if(r>spec.surface.worst)extreme++;
   }
   ratio.sort();
   edgeMin=Math.min(edgeMin,percentile(ratio,spec.surface.lowTail));
   edgeMax=Math.max(edgeMax,percentile(ratio,spec.surface.highTail));
   const prev=inversions;
   for(let k=0;k<f.length;k+=3){
     const i=3*f[k],j=3*f[k+1],h=3*f[k+2];
     a.fromArray(p,i);b.fromArray(p,j).sub(a);d.fromArray(p,h).sub(a);
     x.fromArray(n,i).add(u.fromArray(n,j)).add(v.fromArray(n,h)).normalize();
     const area=b.cross(d).dot(x)/solver.graph.area[k/3];
     if(!Number.isFinite(area))throw Error('Non-finite area');
     areaMin=Math.min(areaMin,area);if(area<=0)inversions++;total++;
   }
   if(inversions!==prev)negativeFrames++;
 }
 return {samples,trianglesTested:total,reversedRelativeToNormals:inversions,negativeFrames,areaMin,
    edgeMin,edgeMax,worst,extreme,maxSlip};
}

export async function audit(names=[],full=true){
 const lib=await localLibrary();
 const rows={};
 for(const key of (names.length?names:Object.keys(lib.settings.profiles))){
   const a=await lib.create(key,{quality:'compact'});
   const poses=kinematic(a.rig,lib.settings);
   const contact={},surfaces={};
   for(const m of ['walk','trot','run','slope'])contact[m]=contactCheck(a,m);
   if(full)for(const m of lib.settings.dynamics.studies)surfaces[m.id]=surfaceCheck(a,m.id);
   rows[key]={poses,contact,surfaces};
   console.error(key,poses.poses,'poses',Object.entries(contact).map(([k,r])=>
     k+' '+(100*r.supportSlipFraction).toFixed(2)+'%').join(', '));
   a.dispose();
 }
 return {settings:spec,rows};
}
export function passed(r){
 return r.poses.pass&&Object.values(r.contact).every(v=>v.pass)&&Object.values(r.surfaces).every(
  row=>row.reversedRelativeToNormals===0&&row.areaMin>0&&row.extreme===0);
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const result=await audit(process.argv.slice(2));
 console.log(JSON.stringify(result,null,2));
 if(Object.values(result.rows).some(r=>!passed(r)))process.exitCode=1;
}
