import * as T from 'three';
import {createSpecimen} from './specimen.mjs';
import {createWorld} from './setting.mjs';
import {TAU,setup,wrap,result,sample,gate,clamp} from './control.mjs';
const optics={fov:36,minWidth:3.1,near:.05,far:32,base:3.55};
export function stage(canvas){
 const renderer=new T.WebGLRenderer({canvas,antialias:true,preserveDrawingBuffer:true,alpha:false});
 const scene=new T.Scene(),camera=new T.PerspectiveCamera(optics.fov,1,optics.near,optics.far);
 const world=createWorld(scene), hero=createSpecimen();
 const updated=new Set();
 for(const m of hero.root.children){
   m.material.fog=false;
   if(!updated.has(m.material)){world.lightMaterial(m.material);updated.add(m.material)}
 }
 scene.add(hero.root);
 const rings=new T.Group();scene.add(rings);
 const span=Math.ceil(setup.lead/setup.spacing);
 for(let i=-span;i<=span;i++){
  const mesh=new T.Mesh(new T.TorusGeometry(setup.ring,.013,9,64),new T.MeshBasicMaterial({color:0xfdf1a8,transparent:true,opacity:.86,fog:false}));
  mesh.rotation.y=Math.PI*.38;rings.add(mesh)
 }
 const state={style:'day',variant:'river',height:0,steering:false,amount:1,weights:result.weights,yaw:0,elevation:0,zoom:1};
 function resize(w,h){
  camera.aspect=w/h;camera.updateProjectionMatrix();renderer.setSize(w,h,false);
 }
 function draw(f){
  const t=wrap(f),a=TAU*t,free=!state.steering;
  const pose=sample(t,state.weights,state.amount);
  const minimal=state.variant==='simple'||state.variant==='flat';
  const fixed=state.variant==='simple'||state.variant==='rigid';
  const mode=minimal?'print':state.style;
  world.select(mode);world.update(t);
  const y=free?pose.y:state.height;
  hero.root.position.set(free?pose.x:0,y,0);
  hero.root.rotation.order='YXZ';
  hero.root.rotation.set(pose.roll,pose.yaw,free?.37*pose.slope:state.lean||0);
  if(fixed)hero.pose(0,0,0);else hero.pose(pose.phase,pose.amplitude,pose.bend);
  rings.visible=!free;
  if(!free)rings.children.forEach((r,i)=>{
   const g=gate(Math.floor(t*setup.course.length)+i-span,t);
   r.position.set(g.x,g.y,0);r.material.opacity=g.x<0?.23:.87;
  });
  // The camera rides beside the subject. All comparison takes have the same path.
  const width=optics.minWidth/(camera.aspect*2*Math.tan(camera.fov*Math.PI/360));
  const radius=Math.max(width,optics.base*(free?1.01+.09*Math.cos(a)-.18*pose.dash:1.25))/state.zoom;
  const pan=free?state.yaw+.14*Math.cos(a):0, pitch=free?state.elevation+.052+.065*Math.sin(a):0;
  const focusY=free?y*.71-.035:0;
  const focusX=free?.055:.65;
  camera.position.set(focusX+radius*Math.sin(pan)*Math.cos(pitch),focusY+radius*Math.sin(pitch),radius*Math.cos(pan)*Math.cos(pitch));
  camera.lookAt(focusX,focusY,0);
  renderer.render(scene,camera);
  return pose
 }
 return {state,draw,resize,renderer,hero,scene,camera}
}
