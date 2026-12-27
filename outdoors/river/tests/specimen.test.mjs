import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Box3 } from 'three';
import { createSpecimen } from '../src/specimen.mjs';

const study = { seed:23, phases:48, tailRange:[.18,.26], strength:1.4, tolerance:1e-5 };
const {root,pose}=createSpecimen(study.seed);
const coords=()=>root.children.map(m=>m.geometry.attributes.position.array.slice());
test('Two-unit rest length, finite vertices and near-unit normals across poses',()=>{
  pose(0,0,0);
  const bounds=new Box3().setFromObject(root);
  assert.equal(bounds.min.x,-1);
  assert.equal(bounds.max.x,1);
  for(const bend of [-1,0,1]) {
    pose(Math.PI/2,study.strength,bend);
    for(const mesh of root.children) {
      const {normal,position}=mesh.geometry.attributes;
      assert.ok(position.array.every(Number.isFinite),mesh.name);
      for(let k=0;k<normal.count;k++) {
        const n=Math.hypot(normal.getX(k),normal.getY(k),normal.getZ(k));
        assert.ok(Math.abs(n-1)<.002,mesh.name);
      }
    }
  }
});
test('Reversible pose, repeatable pigment and finite controls',()=>{
  pose(1,1,1);
  const original=coords();
  pose(3,0,0);
  pose(1,1,1);
  assert.deepEqual(coords(),original);
  assert.throws(()=>pose(NaN),TypeError);
  const skin=fish=>fish.getObjectByName('Surface').material.map.image.data;
  assert.deepEqual(skin(root),skin(createSpecimen(study.seed).root));
});
test('Tail moves to both sides and returns after a cycle',()=>{
  pose(0,0,0);
  const tail=root.getObjectByName('Caudal').geometry.attributes.position;
  const tip=Array.from({length:tail.count},(_,i)=>i).find(i=>tail.getX(i)===-1);
  assert.notEqual(tip,undefined);
  const displacements=[];
  for(let k=0;k<=study.phases;k++){
    pose(2*Math.PI*k/study.phases,1,0);
    displacements.push(tail.getZ(tip));
  }
  const [min,max]=study.tailRange;
  for(const signed of [Math.max(...displacements),-Math.min(...displacements)])assert.ok(signed>min&&signed<max);
  assert.ok(Math.abs(displacements[0]-displacements.at(-1))<study.tolerance);
});
