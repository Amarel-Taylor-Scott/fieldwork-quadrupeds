import assert from 'node:assert/strict';
import test from 'node:test';
import {readFile} from 'node:fs/promises';
import {residual} from '../src/projection.mjs';
import {localLibrary} from '../tools/local.mjs';
import {refine,refineLayers} from '../src/refine.mjs';
import {signalAt} from '../src/signals.mjs';

const read=async name=>JSON.parse(await readFile(new URL('../'+name+'.json',import.meta.url)));
const c=(await read('config/mechanics')).projection;

test('a repair rechecks initially healthy faces that share a moved vertex',()=>{
 const f=Uint16Array.of(0,1,2,3,4,2),graph={area:Float32Array.of(1,1)};
 const normal=new Float32Array(15);
 for(let i=2;i<normal.length;i+=3)normal[i]=1;
 const mass=Float32Array.of(0,0,1,1,1);
 // Raising the unpinned corner initially forces it through the other face.
 const points=Float32Array.of(0,0,0, 1,0,0, 0,-.5,0, 1,.08,0, 0,.08,0);
 const original=points.slice();
 function area(k){
   const [i,j,h]=[...f.slice(k,k+3)].map(i=>3*i);
   return (points[j]-points[i])*(points[h+1]-points[i+1])-(points[j+1]-points[i+1])*(points[h]-points[i]);
 }
 assert(area(0)<0&&area(3)>c.activeBelow);
 for(const tangent of [false,true]){
   const repair=residual({triangles:f},graph,points,normal,mass,c,tangent);
   for(let pass=0;pass<2;pass++){
     points.set(original);
     assert(repair()>0);
     assert(area(0)>=c.repairBelow&&area(3)>=c.repairBelow);
     assert.deepEqual(points.slice(0,6),original.slice(0,6));
     const solved=points.slice();
     assert.equal(repair(),0);
     assert.deepEqual(solved,points);
   }
 }
});

test('the display uses the audited refinement and preserves normal depth at the shoulder',async()=>{
 const lib=await localLibrary(),actor=await lib.create('fox',{quality:'studio',layer:'skin'});
 try{
   const clips=(await read('assets/studies')).clips;
   const take=clips.find(c=>c.id==='arc');
   assert(take);
   const high=refine(actor.asset,actor.solver.graph,lib.settings.finish.detail,actor.accel);
   const guarded=refineLayers(high,lib.settings);
   const surface=actor.root.getObjectByName('Continuous dermis').geometry.attributes.position;
   const base=new Float32Array(surface.array.length),out=base.slice();
   const eps=(await read('config/audit')).kinematic.lengthTolerance;
   for(const f of [35,57,71,112]){
     const t=(f-take.start)/take.fps;
     actor.poseAt(t,take.action,{signal:signalAt(take,t)});
     const {skin,norm}=actor.solver;
     high.apply(skin,base);guarded.update(norm,actor.revision);
     guarded.layer(skin,out);
     assert.deepEqual(out,surface.array);
     for(let i=0;i<out.length;i+=3){
       let shift=0;
       for(let k=i;k<i+3;k++)shift+=(out[k]-base[k])*guarded.norm[k];
       assert(Math.abs(shift)<eps);
     }
   }
 }finally{actor.dispose()}
});
