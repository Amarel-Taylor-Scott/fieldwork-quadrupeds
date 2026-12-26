import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {localLibrary} from '../tools/local.mjs';
import {T} from '../src/index.mjs';
import {examineFace} from '../tools/audit-face.mjs';

const load=async name=>JSON.parse(await readFile(new URL('../config/'+name+'.json',import.meta.url)));
const limits=await load('audit'),lib=await localLibrary();
const original=await lib.create('fox',{quality:'compact'});
test.after(()=>original.dispose());

test('stopping changes forearm rake without changing recorded trot coordinates',()=>{
 const rig=original.rig;
 const rake=pose=>pose.links.filter(l=>l.fore).map(l=>{
   const [,elbow,wrist]=l.chain;
   return Math.abs(Math.atan2(elbow.z-wrist.z,elbow.y-wrist.y));
 });
 const t=limits.sampling.start;
 const old=rake(rig.sample(t,'look',{stance:0})),current=rake(rig.sample(t,'look'));
 assert(Math.max(...current)<Math.min(...old));
 const sample=stance=>rig.sample(t,'trot',{stance}).links.map(l=>l.chain.map(v=>v.toArray()));
 assert.deepEqual(sample(0),sample(1));
});

test('all profiles have one connected, consistently oriented, closed skin',async()=>{
 for(const key in lib.settings.profiles){
   const a=key==='fox'?original:await lib.create(key,{quality:'compact'});
   try{
     const {vertices:n,triangles:f}=a.asset;
     const edges=new Map(),adj=Array.from({length:n},()=>[]);
     function add(i,j){
       assert(i!==j&&i<n&&j<n);
       const id=Math.min(i,j)*n+Math.max(i,j);
       const e=edges.get(id)??[0,0];
       e[Number(i<j)]++;edges.set(id,e);adj[i].push(j);
     }
     for(let i=0;i<f.length;i+=3){add(f[i],f[i+1]);add(f[i+1],f[i+2]);add(f[i+2],f[i])}
     const stack=[0],seen=new Set();
     while(stack.length){
       const v=stack.pop();
       if(seen.has(v))continue;
       seen.add(v);stack.push(...adj[v]);
     }
     assert.equal(seen.size,n,key);
     for(const [left,right] of edges.values())assert(left===1&&right===1,key);
     assert.equal(n-edges.size+f.length/3,2,key);
     assert.deepEqual(a.layers.map(g=>g.name),[...lib.settings.material.mesh.palette,'Organs']);
     assert(a.inners.batches.every(b=>b.mesh.count>0));
     assert(a.inners.organs.massPoints.every(x=>x.mass>0&&x.point.toArray().every(Number.isFinite)));
     const pose=a.poseAt(limits.face.clock,'walk');
     assert(pose.links.every(link=>link.paw.digits.length===a.s.pads.digits&&link.paw.sole.length));
     assert(pose.overlay.chainError<limits.kinematic.chainTolerance);
   }finally{if(a!==original)a.dispose()}
 }
});

test('seeking restores geometry after another pose, layer and action',()=>{
 const a=original,t=limits.face.clock;
 a.poseAt(t,'trot');
 const neutral=a.solver.skin.slice(),base=a.pose.balance.center.clone();
 for(const item of ['bone','muscle','cut','organs','pins','skin','fur'])a.show(item);
 a.step(t+a.s.gait.step,'run',{jaw:1});
 assert.notDeepEqual(a.solver.skin,neutral);
 a.poseAt(t,'trot');
 assert.deepEqual(a.solver.skin,neutral);assert.deepEqual(a.pose.balance.center,base);
 assert.throws(()=>a.step(NaN));assert.throws(()=>a.show('missing'));
});

test('the brush has a distinct interior and consecutive layers stay ordered',()=>{
 const a=original;
 const {envelope,skin,fat,inner,layers,norm}=a.solver;
 const {taper}=a.settings.structures.sections;
 const mark=Math.min(...layers.ratio);
 assert(mark>0&&mark<taper.fraction);
 for(const action of limits.tissue.modes){
   a.poseAt(limits.face.clock,action);
   let reach=0;
   for(let j=0;j<skin.length;j+=3){
     const width=(p,q)=>(p[j]-q[j])*norm[j]+(p[j+1]-q[j+1])*norm[j+1]+(p[j+2]-q[j+2])*norm[j+2];
     assert.ok(width(skin,fat)>0&&width(fat,inner)>0);
     if(layers.ratio[j/3]===1)for(let i=j;i<j+3;i++)assert.equal(envelope[i],skin[i]);
     reach=Math.max(reach,width(envelope,skin));
   }
   assert(reach>a.s.tail.rootWidth);
 }
 const material=a.layers[4].children.find(x=>x.material?.userData?.pattern).material;
 for(const view of ['pins','skin','fur']){
   a.show(view);assert.equal(material.userData.pattern.value,Number(view!=='pins'));
 }
});

test('organ fill and tissue mass change both the total moment and support',()=>{
 const a=original,t=limits.face.clock;
 const c=lib.settings.structures.mass;
 const first=a.poseAt(t,'trot').balance;
 const origin=first.center.clone(),load=first.frontShare,total=first.total;
 const second=a.poseAt(t,'trot',{fill:c.min}).balance;
 assert(second.total<total&&origin.distanceTo(second.center)>limits.face.epsilon);
 assert.notEqual(second.frontShare,load);
 const low=second.center.clone();
 const third=a.poseAt(t,'trot',{masses:{muscle:c.max},organWeights:{Heart:c.max}}).balance;
 assert(low.distanceTo(third.center)>limits.face.epsilon);
 const sum=Object.values(third.normalized).reduce((s,v)=>s+v,0);
 assert(Math.abs(1-sum)<limits.kinematic.chainTolerance);
 assert.throws(()=>a.poseAt(t,'trot',{masses:{muscle:NaN}}));
});

test('a rigid control changes the loaded shaft and articulated paw',()=>{
 const a=original,t=limits.face.clock;
 const p=a.poseAt(t,'walk'),m=p.overlay;
 assert(m.shortening>0&&m.bending>0&&m.compression>0);
 assert(p.links.some(l=>l.phase.pressure>0&&l.phase.compression>0));
 const q=a.poseAt(t,'walk',{roll:0,flex:0,transfer:0});
 assert.equal(q.overlay.bending,0);assert.equal(q.overlay.shortening,0);
 assert(q.links.every(l=>l.phase.bend===0&&l.phase.ankle===0));
});

test('camera masks remain independent and face rays return to neutral on play',()=>{
 const {passes,settings}=original;
 const a=new T.PerspectiveCamera(),b=new T.PerspectiveCamera();
 a.position.set(...original.s.neck.origin);a.position.x+=original.s.tail.length;
 passes.set(a,{guards:false});passes.set(b,{eyes:false});
 const lane=id=>settings.visibility.passes.find(r=>r.id===id).layer;
 assert(!a.layers.isEnabled(lane('guards'))&&b.layers.isEnabled(lane('guards')));
 assert(a.layers.isEnabled(lane('eyes'))&&!b.layers.isEnabled(lane('eyes')));
 const still=passes.shade(a,'auto','portrait',true,original.revision);
 assert(still.available&&still.rays>0&&still.hits>0&&still.vertices<original.asset.vertices);
 const active=passes.shade(a,'auto','portrait',false,original.revision);
 assert.equal(active.rays,0);assert(passes.trace.light.every(v=>v===1));
});

test('refinement quadruples face count and preserves eyelid, jaw and whisker attachments',async()=>{
 const a=await lib.create('fox',{quality:'studio'});
 try{
   assert.equal(a.displayMesh.triangles.length,a.asset.triangles.length*4);
   assert(a.fur.total>original.fur.total);
   const r=examineFace(a);
   assert(Object.values(r.gates).every(Boolean),JSON.stringify(r.gates));
 }finally{a.dispose()}
});

test('the JS fallback agrees with the compiled deformation during irregular sampling',async()=>{
 const lib=await localLibrary(false),a=await lib.create('fox',{quality:'compact'});
 const c=limits.sampling;
 try{
   const [,hz,samples]=c.variants.find(([,_,v])=>v.length>1);
   original.reset();a.reset();
   for(const i of [0,1,2])for(const u of samples){
     const p=a.rig.sample(c.start+(i+u)/hz,c.mode);
     original.solver.step(p);a.solver.step(p);
     for(const k of limits.runtime.fields)assert.deepEqual(a.solver[k],original.solver[k]);
   }
   assert(!a.passes.stats.available);
 }finally{a.dispose()}
});
