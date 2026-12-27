import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {T,vec,lerp,TAU} from '../src/common.mjs';
import {swimAt,shotAt,clampCameraY} from '../src/stream.mjs';
import {localLibrary} from '../tools/local.mjs';

const read=async name=>JSON.parse(await readFile(new URL('../config/'+name+'.json',import.meta.url)));
const [c,swim,audit]=await Promise.all(['current','paddling','audit'].map(read));
const {motion:m,movie:film,camera:k,duration,timeline}=c;
const half=Math.PI/TAU;
const near=(actual,target)=>assert.ok(Math.abs(actual-target)<audit.kinematic.chainTolerance,actual+' vs '+target);
const journey=t=>swimAt(t,c.startMode,c);

test('The journey dives, coasts, kicks and resurfaces at the authored marks',()=>{
 assert.equal(c.startMode,c.modes[0]);
 assert.equal(film.seconds,duration);
 assert.ok(c.initial>=0&&c.initial<duration);
 const marks=[0,...m.down,...m.coast,...m.up,duration];
 for(const [i,t] of marks.entries()){
   if(i)assert.ok(t>marks[i-1]);
   const p=journey(t);
   near(p.dive,t>=m.down.at(-1)&&t<=m.up[0]?1:0);
   near(p.paddle,t>=m.coast[1]&&t<=m.coast.at(-2)?m.glideLevel:1);
   near(p.travel,t*m.speed);
   near(p.phase,t*m.cycle/duration);
 }
 for(const [range,sign] of [[m.down,-1],[m.up,1]]){
   const p=journey(lerp(...range,half));
   near(p.dive,half);
   near(p.pitch,m.tilt*sign);
 }
 near(journey(duration).phase%1,0);
 assert.ok(journey(film.still).dive>0);
});

test('Motion controls keep their clock and layer choices across switches',()=>{
 const loop=m.diveLoop;
 assert.ok(c.rates.includes(c.rate)&&c.rates.every(x=>x>0));
 assert.deepEqual(new Set(film.layers),new Set(Object.keys(c.layers)));
 for(const t of [0,loop*half,loop,...film.sample,duration]){
   const ref=journey(t);
   for(const mode of c.modes){
     const p=swimAt(t,mode,c);
     assert.ok(Object.values(p).every(Number.isFinite));
     assert.ok(p.dive>=0&&p.dive<=1&&p.paddle>=0&&p.paddle<=1);
     near(p.phase,ref.phase);near(p.travel,ref.travel);
   }
   const paddle=swimAt(t,'Paddle',c),glide=swimAt(t,'Glide',c);
   const dive=swimAt(t,'Dive',c),rise=swimAt(t,'Rise',c);
   near(paddle.dive,0);near(paddle.pitch,0);near(paddle.paddle,1);
   near(glide.dive,1);near(glide.paddle,m.glideLevel);
   near(dive.dive+rise.dive,1);near(dive.pitch,-rise.pitch);
 }
 for(const mode of c.modes){
   const start=swimAt(0,mode,c),end=swimAt(duration,mode,c);
   for(const key of ['depth','pitch','roll','dive','paddle'])near(start[key],end[key]);
 }
 near(swimAt(m.enter.Dive,'Dive',c).dive,0);
 near(swimAt(m.enter.Rise,'Rise',c).dive,1);
 near(swimAt(loop*half,'Dive',c).dive,1);
 near(swimAt(loop,'Dive',c).dive,0);
});

test('Every cut starts on its mark and the sample times cover every shot',()=>{
 assert.equal(timeline[0].at,0);
 assert.deepEqual(film.sample.map(t=>shotAt(t,c).name),timeline.map(s=>s.name));
 for(const [i,shot] of timeline.entries()){
   const end=timeline[i+1]?.at??duration;
   assert.ok(end>shot.at);
   const start=shotAt(shot.at,c),middle=shotAt(lerp(shot.at,end,half),c);
   assert.equal(start.name,shot.name);assert.equal(middle.name,shot.name);
   assert.deepEqual(start.angle,shot.from);
   middle.angle.forEach((value,j)=>near(value,lerp(shot.from[j],shot.to[j],half)));
 }
 shotAt(duration,c).angle.forEach((value,j)=>near(value,timeline.at(-1).to[j]));
});

test('Movie and manual cameras keep their targets in front and clear the bed',()=>{
 const minimum=c.scene.floor+k.clearance;
 const camera=new T.PerspectiveCamera(k.lens,film.width/film.height,k.near,k.far);
 assert.ok(k.clearance>0);
 near(clampCameraY(c.scene.floor,c),minimum);
 near(clampCameraY(swim.waterline,c),swim.waterline);
 for(let frame=0;frame<duration*film.fps;frame++){
   const t=frame/film.fps,p=journey(t);
   const body=vec(0,m.center-p.depth,-p.travel);
   for(const shot of [shotAt(t,c).angle,...k.manual.map(key=>k.angles[key])]){
     const [x,y,z,distance,dx,dy,dz]=shot;
     assert.ok(shot.every(Number.isFinite)&&distance>0);
     const offset=vec(x,y,z);
     assert.ok(offset.lengthSq()>0);
     const goal=vec(dx,dy,dz).add(body);
     camera.position.copy(goal).addScaledVector(offset.normalize(),distance);
     camera.position.y=clampCameraY(camera.position.y,c);
     assert.ok(camera.position.y>=minimum);
     camera.lookAt(goal);camera.updateMatrixWorld();
     const projected=goal.project(camera);
     near(projected.x,0);near(projected.y,0);
     assert.ok(projected.z>-1&&projected.z<1);
   }
 }
});

// Exercise real material hooks and layer routing without a WebGL context.
function section(mesh){
 const shader={uniforms:{},vertexShader:'#include <project_vertex>',fragmentShader:'#include <clipping_planes_fragment>'};
 mesh.material.onBeforeCompile(shader);
 assert.match(shader.vertexShader,/depthInRig\s*=\s*transformed\.z/);
 assert.match(shader.vertexShader,/depthInRig\s*=\s*\(instanceMatrix/);
 assert.match(shader.fragmentShader,/depthInRig<sliceAt/);
 const {sliceAt,sliceEnd}=shader.uniforms;
 return [sliceAt.value,sliceEnd.value];
}

test('Switching nine layers keeps the same swimming pose and rig-local sections during travel',async t=>{
 const lib=await localLibrary(),a=await lib.create(swim.profile,{quality:c.scene.quality});
 t.after(()=>a.dispose());
 const body=new T.Group();body.add(a.root);a.root.position.y=-m.center;
 const skin=a.root.getObjectByName('Continuous dermis'),fat=a.root.getObjectByName('Sliding adipose layer');
 const muscle=a.root.getObjectByName('Superficial fascia');
 const [bone,ligament]=a.inners.batches.map(b=>b.mesh);
 const coat=[a.fur.velvetMesh,a.fur.hairs];
 for(const mesh of coat){
   assert.match(mesh.material.vertexShader,/vDepthInRig\s*=\s*(base|position)\.z/);
   assert.match(mesh.material.fragmentShader,/vDepthInRig\s*<\s*sliceAt/);
   assert.equal(mesh.material.uniforms.sliceAt,a.fur.uniforms.sliceAt);
 }
 let reference;
 for(const time of [lerp(...m.down,half),lerp(...m.up,half)]){
   const p=journey(time);
   body.position.set(0,m.center-p.depth,-p.travel);body.rotation.set(p.pitch,0,p.roll);
   a.poseAt(time,'walk',{swim,paddle:p.paddle,dive:p.dive,swimPhase:p.phase});
   body.updateMatrixWorld(true);
   const revision=a.revision,geometry=a.solver.skin.slice();
   for(const layer of film.layers){
     a.show(layer);
     assert.equal(a.layer,layer);
     assert.equal(a.revision,revision);
     const visible=a.layers.filter(g=>g.visible).map(g=>g.name.toLowerCase());
     if(layer==='cut'){
       assert.deepEqual(visible,['bone','ligament','muscle','fat','skin','fur']);
       const sections=[bone,ligament,muscle,fat,skin].map(section);
       for(const [start,end] of sections)assert.ok(start<end);
       const [b,l,mus,adipose,dermis]=sections;
       assert.equal(b.at(-1),l.at(-1));assert.equal(l.at(-1),mus[0]);
       assert.equal(mus.at(-1),adipose[0]);assert.equal(adipose.at(-1),dermis[0]);
       assert.equal(dermis.at(-1),a.fur.uniforms.sliceAt.value);
       if(reference)assert.deepEqual(sections,reference);
       reference=sections;
     }else{
       assert.ok(visible.includes(layer==='pins'?'skin':layer));
       assert.equal(a.fur.uniforms.sliceAt.value,-Infinity);
       assert.deepEqual(section(skin),[-Infinity,Infinity]);
     }
     assert.equal(skin.material.userData.pattern.value,layer==='pins'?0:1);
     if(layer==='pins')assert.ok(!a.face.parent.visible&&!a.soles.parent.visible);
     if(layer==='fat')assert.ok(fat.visible&&fat.parent.visible);
     if(layer==='organs')assert.ok(bone.material.transparent&&!bone.material.depthWrite);
     if(layer==='bone')assert.ok(!bone.material.transparent&&bone.material.depthWrite);
   }
   assert.deepEqual(a.solver.skin,geometry);
 }
});
