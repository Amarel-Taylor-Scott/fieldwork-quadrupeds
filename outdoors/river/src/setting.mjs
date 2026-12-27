import * as T from 'three';
import {TAU,wrap} from './control.mjs';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';

// Art direction. Dimensions share the same two-unit scale as the hero mesh.
export const look={
 day:{high:0x9eeac3,low:0x032127,deep:0x053d43,fog:0x0b4a4e,light:0xfff5cd,fill:0xc5f5f8,key:2.05,sky:1.32,glow:1},
 dusk:{high:0x8c96ac,low:0x081b32,deep:0x12354e,fog:0x244669,light:0xffc7a6,fill:0xb8ccff,key:1.1,sky:.63,glow:.6},
 print:{high:0xfffbee,low:0xe8e1ce,deep:0xf6f1e0,fog:0xfffbee,light:0xfff3e4,fill:0xffffff,key:1.55,sky:1.7,glow:0}
};
const grid={seed:1347,travel:16,bedDepth:-1.48,pebbles:295,patches:45,particles:840,school:26,textureSize:256};
function sampler(seed){
 return ()=>{ seed=Math.imul(seed,1664525)+1013904223>>>0;return seed/4294967296 }
}
function noiseField(rand){
 const sz=grid.textureSize;
 const data=new Uint8Array(sz*sz*4);
 // Periodic gradient fields. Each octave is sampled from a wrapped lattice.
 for(const k of [4,8,16,32,64,128]){
  const v=Array.from({length:k*k},()=>[rand(),rand(),rand()]);
  const weight=1/Math.sqrt(k);
  for(let j=0;j<sz;j++)for(let i=0;i<sz;i++){
   const x=i*k/sz,y=j*k/sz, ix=Math.floor(x),iy=Math.floor(y),a=x-ix,b=y-iy;
   const A=a*a*(3-2*a),B=b*b*(3-2*b);
   for(let c=0;c<3;c++){
    const n=(s,t)=>v[((iy+t)%k)*k+(ix+s)%k][c];
    const val=(1-B)*(n(0,0)*(1-A)+n(1,0)*A)+B*(n(0,1)*(1-A)+n(1,1)*A);
    const off=(j*sz+i)*4;
    data[off+c]=Math.min(255,data[off+c]+Math.round(180*val*weight));data[off+3]=255;
   }
  }
 }
 const texture=new T.DataTexture(data,sz,sz); texture.wrapS=texture.wrapT=T.RepeatWrapping;
 texture.magFilter=T.LinearFilter;texture.minFilter=T.LinearMipMapLinearFilter;texture.generateMipmaps=true;texture.needsUpdate=true;return texture
}
const background=/* glsl */`
uniform sampler2D field;
uniform float phase,mode,gain;
uniform vec3 sky,bed,deep;
varying vec2 st;
void main(){
 vec2 uv=st; float y=uv.y,x=uv.x;
 vec2 drift=vec2(phase,0.);
 vec2 a=vec2(x*1.45,y);
 vec3 haze=texture2D(field,a*.57+drift).rgb;
 float shaft=x-y*.24+.08*haze.b;
 vec3 streak=texture2D(field,vec2(shaft*1.38,.18*y)+vec2(.21*sin(phase*6.283),.09)).rgb;
 float light=pow(clamp(streak.g*.7+streak.r*.45,0.,1.),3.);
 float sun=exp(-6.*pow(abs(shaft-.42),2.));
 vec3 col=mix(bed,deep,smoothstep(.0,.86,y+.3*(haze.g-.5)));
 col=mix(col,sky,smoothstep(.32,1.19,y)*(.35+.54*sun)*(.57+haze.r*.42));
 col+=vec3(.23,.38,.23)*light*sun*pow(y,1.4)*gain;
 float streaks=texture2D(field,vec2(shaft*3.5+.018*sin(phase*6.283),.061*y)).x;
 col+=vec3(.14,.24,.16)*smoothstep(.45,.94,streaks)*smoothstep(.20,.73,y)*sun*.32*gain;
 col*=.65+.35*smoothstep(0.,.48,y);col=mix(deep*.76,col,smoothstep(.15,.56,y));
 // Foreshortened ripples near the surface.
 float z=1./max(.06,y-.55);
 vec2 q=vec2((x-.56)*z,z)*vec2(.43,.77);
 float caustic=texture2D(field,q+drift).x+texture2D(field,q*.72-drift).y;
 col+=sky*smoothstep(1.,1.58,caustic)*smoothstep(.68,1.06,y)*(.3+sun)*gain;
 col*=1.-.32*dot(uv-.5,uv-.5);
 if(mode>.5)col=mix(bed,sky,y*.9+.1*haze.g);
 gl_FragColor=vec4(col,1.);
 #include <colorspace_fragment>
}`;
function backdrop(uniforms){
 const material=new T.ShaderMaterial({depthTest:false,depthWrite:false,uniforms,
 vertexShader:'varying vec2 st;void main(){st=uv;gl_Position=vec4(position.xy,1.,1.);}',fragmentShader:background});
 const plane=new T.Mesh(new T.PlaneGeometry(2,2),material);
 plane.frustumCulled=false;plane.renderOrder=-100;return plane;
}
function stones(rand){
 const parts=[],stone=new T.Color();
 for(let i=0;i<grid.pebbles;i++){
  const size=.09+.49*rand()**3;
  const z=-rand()*5.8+1.45;
  const g=new T.IcosahedronGeometry(1,1);
  const p=g.attributes.position,rnd=rand()*TAU,cols=[];
  stone.setHSL(.12+rand()*.16,.07+rand()*.25,.15+rand()*.31);
  const stretch=.38+.41*rand();
  for(let j=0;j<p.count;j++){
    const x=p.getX(j),y=p.getY(j),z=p.getZ(j);
    const u=1+.08*Math.sin(5*x+1.5*z+rnd)*Math.cos(5*y-z+rnd);
    p.setXYZ(j,x*u,y*u,z*u);
    const c=stone.clone().multiplyScalar((.68+y*.4)*(1+.15*Math.sin(y*23+x*4+z)));
    cols.push(c.r,c.g,c.b);
  }
  g.setAttribute('color',new T.Float32BufferAttribute(cols,3));
  g.computeVertexNormals();g.scale(size*1.3,size*stretch,size);g.rotateY(rnd);
  g.translate((rand()-.5)*grid.travel,grid.bedDepth-.09+(z< -2?rand()*.43:0),z);
  parts.push(g);
 }
 return new T.Mesh(mergeGeometries(parts),new T.MeshLambertMaterial({vertexColors:true}))
}
function plants(rand,time){
 const p=[],colors=[],idx=[],ph=[];
 for(let i=0;i<grid.patches;i++){
  const X=(rand()-.5)*grid.travel,Z=rand()>.82?1.35:-1.15-rand()*4.8;
  const H=Z>0?.25+.31*rand():.45+1.71*rand();
  const C=new T.Color().setHSL(.19+.13*rand(),.37+.37*rand(),.17+.18*rand());
  const n=6+Math.floor(rand()*9);
  for(let j=0;j<n;j++){
   const h=H*(.43+.57*rand()),base=p.length/3,a=rand()*TAU;
   const ax=X+.15*Math.cos(a),az=Z+.15*Math.sin(a),b=.36*Math.cos(a),w=.018+rand()*.038;
   const segments=9;
   for(let k=0;k<=segments;k++){
    const u=k/segments,dx=u*b-.38*u*u+.08*Math.sin(u*6+a)*u;
    const width=w*(.18+Math.sin(u*Math.PI)**.63)*(k==segments?.04:1);
    for(const side of [-1,1]){
     p.push(ax+dx*h+width*side*Math.cos(a+u*4),grid.bedDepth-.09+h*u,az+u*.28*Math.sin(a)+width*side*Math.sin(a+u*4));
     const c=C.clone().multiplyScalar((.24+u*1.3)*(.93+.07*side));colors.push(c.r,c.g,c.b);ph.push(u,a);
    }
    if(k){const d=base+k*2;idx.push(d-2,d-1,d,d,d-1,d+1)}
   }
  }
 }
 const g=new T.BufferGeometry();
 for(const [nm,values,count] of [['position',p,3],['color',colors,3],['sway',ph,2]])g.setAttribute(nm,new T.Float32BufferAttribute(values,count));
 g.setIndex(idx);g.computeVertexNormals();
 const mat=new T.MeshLambertMaterial({side:T.DoubleSide,vertexColors:true});
 mat.onBeforeCompile=s=>{s.uniforms.loop=time;s.vertexShader='attribute vec2 sway; uniform float loop;\n'+s.vertexShader.replace('#include <begin_vertex>',`#include <begin_vertex>
 transformed.x+=.14*sway.x*sway.x*sin(18.849556*loop+position.x+2.*sway.x+.4*sway.y);`)};
 return new T.Mesh(g,mat)
}
// Small distant fish are independently phased articulated silhouettes.
function shoal(rand,time){
 const g=new T.BufferGeometry();
 const p=[],c=[],m=[],idx=[];
 for(let j=0;j<grid.school;j++){
  const a=rand()*TAU, x=rand()*grid.travel,z=-1.15-2.8*rand();
  const y=.52*Math.sin(TAU*x/grid.travel*2)+.68*rand()-.07;
  const size=.17+.20*rand(),base=p.length/3;
  const color=new T.Color().setHSL(.45+rand()*.1,.15,.38+.32*rand());
  for(const [u,v,w,k] of [[1,0,0,.7],[.25,.21,0,.62],[.28,0,.14,1.45],[.28,-.17,0,1.8],[-.65,.04,0,.8],[-.65,-.04,0,.95],[-1,.19,0,.76],[-1,-.19,0,.86],[-.9,0,0,.56],[.26,0,-.1,1.2]]){
   p.push(u*size,v*size,w*size);m.push(x,y,z,a);c.push(color.r*k,color.g*k,color.b*k)
  }
  for(const i of [0,1,2,0,2,3,1,4,2,2,4,5,2,5,3,4,6,8,4,8,5,5,8,7,1,0,9,3,9,0,1,9,4,4,9,5,5,9,3])idx.push(base+i)
 }
 g.setIndex(idx);g.setAttribute('position',new T.Float32BufferAttribute(p,3));g.setAttribute('color',new T.Float32BufferAttribute(c,3));g.setAttribute('centre',new T.Float32BufferAttribute(m,4));
 const mat=new T.MeshBasicMaterial({side:T.DoubleSide,vertexColors:true});
 mat.onBeforeCompile=s=>{s.uniforms.loop=time;s.uniforms.travel={value:grid.travel};s.vertexShader='attribute vec4 centre; uniform float loop,travel;\n'+s.vertexShader.replace('#include <begin_vertex>',`#include <begin_vertex>
  float a=6.2831853*loop;
  transformed.z+=centre.z+.21*sin(a*2.+centre.w)+.18*max(0.,-position.x)*sin(a*32.+centre.w+8.*position.x);
  transformed.x+=mod(centre.x+loop*travel,travel)-.5*travel;
  transformed.y+=centre.y+.14*sin(a*3.+centre.w)+.09*sin(a*2.);`)};
 const obj=new T.Mesh(g,mat);obj.frustumCulled=false;return obj
}
function flecks(rand,time){
 const g=new T.BufferGeometry(),p=[],sizes=[];
 for(let i=0;i<grid.particles;i++){p.push(rand()*grid.travel,(rand()-.5)*3.7,rand()*6-4.25);sizes.push(rand())}
 g.setAttribute('position',new T.Float32BufferAttribute(p,3)); g.setAttribute('size',new T.Float32BufferAttribute(sizes,1));
 const mat=new T.ShaderMaterial({transparent:true,blending:T.AdditiveBlending,depthWrite:false,uniforms:{loop:time,travel:{value:grid.travel}},
 vertexShader:`attribute float size;uniform float loop,travel;varying float v;
 void main(){vec3 p=position;p.x=mod(position.x-loop*travel,travel)-travel*.5;
 p.y+=.14*sin(loop*12.56637+position.x)+.065*sin(p.x*3.);
 vec4 pp=modelViewMatrix*vec4(p,1.);gl_Position=projectionMatrix*pp;
 gl_PointSize=clamp((2.+size*7.)/(-pp.z),1.,7.);v=size;}`,
 fragmentShader:`varying float v;void main(){float k=1.-smoothstep(.05,.5,length(gl_PointCoord-.5));gl_FragColor=vec4(.9,1.,.75,k*(.08+.58*v));}`});
 const obj=new T.Points(g,mat);obj.frustumCulled=false;return obj
}
export function createWorld(scene){
 const rand=sampler(grid.seed),field=noiseField(rand);
 const uniforms={phase:{value:0},mode:{value:0},gain:{value:1},field:{value:field}};
 for(const k of ['sky','bed','deep'])uniforms[k]={value:new T.Color()};
 const sky=new T.HemisphereLight(0xd9fffa,0x85a592,1.15),key=new T.DirectionalLight(0xfff6d4,1.9),rim=new T.DirectionalLight(0x90efe6,1.5);
 key.position.set(3,5,3); rim.position.set(-2,3,-4);
 const decor=new T.Group(),terrain=new T.Group();
 const floor=new T.Mesh(new T.PlaneGeometry(grid.travel,32),new T.MeshLambertMaterial({color:0x464932,transparent:true,depthWrite:false}));
 floor.rotation.x=-Math.PI/2;floor.position.set(0,grid.bedDepth,-13);
 terrain.add(floor,stones(rand),plants(rand,uniforms.phase));
 // Pool tiles recycle behind the tracking camera, never through the foreground.
 const tiles=[terrain,terrain.clone()];
 decor.add(...tiles,shoal(rand,uniforms.phase),flecks(rand,uniforms.phase));
 scene.add(backdrop(uniforms),decor,sky,key,rim);
 scene.fog=new T.FogExp2(look.day.fog,.195);
 const select=name=>{
  const l=look[name];decor.visible=name!=='print';
  uniforms.sky.value.set(l.high);uniforms.bed.value.set(l.low);uniforms.deep.value.set(l.deep);uniforms.mode.value=+(!decor.visible);
  uniforms.gain.value=l.glow;scene.fog.color.set(l.fog);scene.fog.density=decor.visible?.22:0;
  key.color.set(l.light);key.intensity=l.key;sky.color.set(l.fill);sky.intensity=l.sky;rim.intensity=1.28*l.glow;
 };
 // Project moving bands of refracted sunlight onto opaque surfaces.
 function lightMaterial(mat){
  const prev=mat.onBeforeCompile;
  mat.onBeforeCompile=function(s,r){
   prev.call(this,s,r);Object.assign(s.uniforms,{rippleField:uniforms.field,shine:uniforms.gain,timePhase:uniforms.phase});
   s.vertexShader='varying vec3 lightPos;\n'+s.vertexShader.replace('#include <project_vertex>','#include <project_vertex>\nlightPos=(modelMatrix*vec4(transformed,1.)).xyz;');
   s.fragmentShader='varying vec3 lightPos;uniform sampler2D rippleField;uniform float shine,timePhase;\n'+s.fragmentShader.replace('#include <opaque_fragment>',`
    vec2 uvC=(lightPos.xz+vec2(.22,.64)*lightPos.y)*.52;
    vec2 dir=vec2(timePhase,0.);
    vec3 vC=texture2D(rippleField,uvC+dir).rgb+texture2D(rippleField,uvC*.81-dir).gbr;
    float line=1.-smoothstep(.0,.095,abs(vC.r-vC.b));
    outgoingLight*=1.+shine*(.44*line+.45*(vC.g-.97));
    #include <opaque_fragment>`);
  };
  mat.customProgramCacheKey=()=>'refracted-v1';mat.needsUpdate=true
 }
 floor.renderOrder=-2;
 tiles[1].children[0].renderOrder=-2;
 floor.material.onBeforeCompile=s=>{
  s.fragmentShader=s.fragmentShader.replace('#include <opaque_fragment>',`
   diffuseColor.a*=1.-smoothstep(6.4,11.1,length(vViewPosition));
   #include <opaque_fragment>`);
 };
 floor.material.customProgramCacheKey=()=>'distance-fade';
 lightMaterial(terrain.children[1].material);
 select('day');
 return {select,lightMaterial,update(t){
  uniforms.phase.value=t;tiles[0].position.x=-grid.travel*t;tiles[1].position.x=grid.travel*(1-t);
 }};
}
