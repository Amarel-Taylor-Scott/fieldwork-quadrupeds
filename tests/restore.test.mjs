import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {localLibrary} from '../tools/local.mjs';

test('a fresh solver continues all fields from the previous shutter sample',async()=>{
 const c=JSON.parse(await readFile(new URL('../config/audit.json',import.meta.url)));
 const [lib,plain]=await Promise.all([localLibrary(),localLibrary(false)]);
 const create=library=>library.create(c.sampling.profile,{quality:c.runtime.resolution});
 const [a,b,d]=await Promise.all([create(lib),create(lib),create(plain)]);
 try{
   const times=c.sampling.variants.find(([name])=>name==='shutter');
   const [,fps,offsets]=times;
   const sample=frame=>offsets.map(delta=>c.sampling.start+(frame+delta)/fps);
   for(let i=0;i<c.runtime.warm;i++)for(const t of sample(i))
     a.solver.step(a.rig.sample(t,c.sampling.mode));
   const saved=a.solver.capture();
   b.reset();
   assert.throws(()=>b.solver.capture());
   assert.throws(()=>b.solver.resume({...saved,id:'mismatch'}));
   assert.throws(()=>b.solver.resume({...saved,fields:{}}));
   b.solver.resume(saved);d.solver.resume(saved);
   for(const t of sample(c.runtime.warm)){
     const pose=a.rig.sample(t,c.sampling.mode);
     for(const x of [a,b,d])x.solver.step(pose);
     for(const field of c.runtime.fields)for(const x of [b,d])
       assert.deepEqual(x.solver[field],a.solver[field],field);
   }
 }finally{
   for(const x of [a,b,d])x.dispose();
 }
});
