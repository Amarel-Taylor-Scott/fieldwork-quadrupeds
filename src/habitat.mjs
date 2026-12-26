import {T,vec,mat,quat,clamp,lerp,fract,finish,color,noise,TAU,attributes,dispose} from './common.mjs';

// Paint a deterministic, out-of-focus canopy behind the actual 3D ground.
// The texture has no photos or external asset dependencies.
function canopy(p,land){
 const rand=noise(land.seed);
 const canvas=document.createElement('canvas'),[w,h]=land.background;
 canvas.width=w;canvas.height=h;
 const ctx=canvas.getContext('2d');
 function glow(x,y,w,a,col){
   const g=ctx.createRadialGradient(x,y,0,x,y,w);
   g.addColorStop(0,col);g.addColorStop(1,col+'00');
   ctx.globalAlpha=a;ctx.fillStyle=g;ctx.fillRect(x-w,y-w,w*2,w*2);
 }
 const g=ctx.createLinearGradient(0,0,0,h);g.addColorStop(0,p.top);g.addColorStop(.57,p.middle);g.addColorStop(1,p.base);
 ctx.fillStyle=g;ctx.fillRect(0,0,w,h);
 glow(w*.653,h*.372,w*.51,p.fogPower*.681,p.fog);
 if(p.trees){
   for(const [n,depth,radius,density] of land.layers){
     for(let j=0;j<n;j++){
       const x=rand()*w,wid=(.28+rand()*.86)*w*radius;
       const base=h*(depth+rand()*.1),angle=rand()*.13-.065;
       ctx.save();ctx.translate(x,base);ctx.rotate(angle);
       ctx.fillStyle=p.shadow;ctx.globalAlpha=(.48+rand())*density;
       ctx.fillRect(-wid*.5,-h*1.25,wid,h*1.25);
       ctx.fillStyle=p.fog;ctx.globalAlpha=.168;
       ctx.fillRect(wid*.29,-h*1.25,wid*.14,h*1.25);
       ctx.restore();
     }
   }
   for(let i=0;i<land.bokeh;i++){
     const x=rand()*w,y=Math.pow(rand(),1.81)*h*.76,r=(.008+rand()*.027)*w;
     ctx.globalAlpha=.07+rand()*.154;
     ctx.fillStyle=rand()<.726?p.fog:p.shadow;
     ctx.beginPath();ctx.arc(x,y,r,0,TAU);ctx.fill();
   }
   for(let i=0;i<land.rays;i++){
     ctx.globalAlpha=rand()*.052;ctx.fillStyle=p.rim;
     const x=(.58+rand()*.4)*w,d=rand()*.065*w;
     ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x+d,0);ctx.lineTo(x-.3*w+d,h*.84);ctx.lineTo(x-.3*w,h*.84);ctx.closePath();ctx.fill();
   }
   glow(w*.74,h*.34,w*.305,p.fogPower*.474,p.fog);
   glow(w*.031,h*.23,w*.452,.726,p.shadow);
   glow(w*.936,h*.452,w*.263,.42,p.shadow);
   const buffer=document.createElement('canvas');buffer.width=w;buffer.height=h;
   const post=buffer.getContext('2d');
   post.filter='blur('+land.softness+'px)';post.drawImage(canvas,-land.softness,-land.softness,w+2*land.softness,h+2*land.softness);
   ctx.globalAlpha=1;
   ctx.drawImage(buffer,0,0);
 }
 glow(.27*w,.066*h,.39*w,.215,p.shadow);
 const texture=new T.CanvasTexture(canvas);
 texture.colorSpace=T.SRGBColorSpace;texture.wrapS=T.RepeatWrapping;
 return texture;
}

const groundVertex=`
varying vec3 pos;
void main(){
  vec4 p=modelMatrix*vec4(position,1.);
  pos=p.xyz;
  gl_Position=projectionMatrix*viewMatrix*p;
}`;
const groundFragment=`
uniform vec3 floorColor,rock,highlight,shade,farColor;
uniform float offset,grade,natural,tilt,sketch;
uniform vec4 pads[4];
uniform vec3 chest;
varying vec3 pos;
float hash(vec2 p){
  vec3 h=fract(vec3(p.xyx)*.1031);
  h+=dot(h,h.yzx+33.33);return fract((h.x+h.y)*h.z);
}
float field(vec2 p){
  vec2 i=floor(p),u=fract(p);
  u=u*u*(3.-2.*u);
  return mix(mix(hash(i),hash(i+vec2(1,0)),u.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1)),u.x),u.y);
}
void main(){
  vec2 p=pos.xz-vec2(0,offset);
  vec2 facing=normalize(cameraPosition.xz+vec2(1.e-5));
  float behind=-dot(pos.xz,facing);
  float dist=max(0.,behind);
  float reach=max(0.,dist-1.65);
  float along=field(p*vec2(1.7,2.2)),brush=field(p*vec2(14.,19.));
  float closeup=field(p*vec2(65.,123.));
  float soil=smoothstep(.0,.97,along*.63+.32*brush+.24*closeup-.08);
  vec3 c=mix(floorColor,mix(shade,highlight,soil),.79*natural);
  c=mix(c,rock,(1.-smoothstep(.053,.76,abs(pos.x+.227*(along-.46))))*.436*natural);
  float screenNoise=hash(gl_FragCoord.xy);
  c*=.92+.13*field(p*.83)+natural*(.271*(closeup-.5)+.092*(screenNoise-.5));
  float occlusion=0.;
  for(int i=0;i<4;i++){
    vec4 foot=pads[i];
    vec2 sep=(pos.xz-foot.xy)/vec2(foot.z,foot.w);
    occlusion+=.71*exp(-1.56*dot(sep,sep));
  }
  vec2 center=(pos.xz-chest.xz)/vec2(.437,1.12);
  occlusion+=exp(-1.18*dot(center,center))*.57;
  vec2 tick=abs(fract(p*4.-.5)-.5)/max(vec2(.001),fwidth(p*4.));
  float line=min(tick.x,tick.y);
  c=mix(c,highlight,sketch*.285*(1.-min(line,1.))*exp(-.58*reach));
  c=mix(c,farColor,smoothstep(.3,4.8,reach)*.874);
  c*=1.-min(.885,occlusion);
  gl_FragColor=vec4(c,1.-smoothstep(.29+tilt*2.,3.2+tilt*3.,reach));
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

function floorScatter(land,style){
 const random=noise(land.seed),span=land.span,root=new T.Group(),pts=[],shade=[],normals=[];
 const blade=color(style.stem),brown=color(style.shade),sun=color(style.light);
 for(let j=0;j<land.stems;j++){
   const sign=random()<.5?1:-1,edge=Math.pow(random(),1.5);
   const x=sign*(land.path*.63+edge*2.78);
   const z=(random()-.5)*span;
   const h=(.011+random()*.083)*(.578+edge*.791);
   const y=-land.pad;
   const w=.002+.006*random(),dx=(random()-.5)*h,dz=(random()-.5)*h;
   pts.push(x-w,y,z-w,x+w,y,z+w,x+dx,y+h,z+dz);
   const col=blade.clone().lerp(brown,.115+random()*.763);
   shade.push(...col.toArray(),...col.toArray(),...col.lerp(sun,random()).toArray());
   normals.push(0,1,0,0,1,0,0,1,0);
 }
 const grass=finish(new T.Mesh(attributes(new T.BufferGeometry(),{position:Float32Array.from(pts),
     color:Float32Array.from(shade),normal:Float32Array.from(normals)}),
   new T.MeshBasicMaterial({vertexColors:true,side:T.DoubleSide})), 'Edge grass',root);
 const pebbles=finish(new T.InstancedMesh(new T.DodecahedronGeometry(1),new T.MeshStandardMaterial({
   flatShading:true,roughness:1}),land.stones),'River stones',root);
 const rotation=quat(),m=mat(),size=vec();
 for(let j=0;j<land.stones;j++){
   const x=(random()>.5?1:-1)*(.463+2.426*random()),z=span*(random()-.5);
   const r=.016+.138*random()**2;
   rotation.setFromAxisAngle(vec(0,1,0),TAU*random());
   m.compose(vec(x,-r*.07,z),rotation,size.set(r,r*.348,r*(.7+.59*random())));
   pebbles.setMatrixAt(j,m);pebbles.setColorAt(j,brown.clone().lerp(color('#9c9082'),random()*.57));
 }
 for(const obj of [grass,pebbles]){
   obj.material.transparent=true;
   obj.material.onBeforeCompile=shader=>{
     shader.vertexShader='varying float scenicFade;\n'+shader.vertexShader.replace('#include <project_vertex>',`
       vec4 groundPoint=vec4(transformed,1.);
       #ifdef USE_INSTANCING
         groundPoint=instanceMatrix*groundPoint;
       #endif
       vec2 offset=(modelMatrix*groundPoint).xz;
       vec2 direction=normalize(cameraPosition.xz+vec2(1.e-5));
       float lane=dot(offset,direction);
       float away=smoothstep(-3.45,-1.34,lane);
       scenicFade=away*(1.-smoothstep(2.7,3.82,length(offset)));
       #include <project_vertex>`);
     shader.fragmentShader='varying float scenicFade;\n'+shader.fragmentShader.replace('#include <opaque_fragment>',`
       diffuseColor.a*=scenicFade*.82;
       if(diffuseColor.a<=.025)discard;
       #include <opaque_fragment>`);
   };
 }
 return root;
}

export function habitat(scene,display,stage){
 const {land,presets}=stage,l=display.light,group=finish(new T.Group(),'Stage',scene);
 const groundGroup=finish(new T.Group(),'Horizon',group);
 const uniforms={};
 for(const [key,val] of Object.entries({floorColor:color(0),rock:color(0),highlight:color(0),shade:color(0),
     farColor:color(0),offset:0,tilt:0,grade:0,sketch:0,natural:1,chest:vec(),pads:Array.from({length:4},()=>new T.Vector4())}))uniforms[key]={value:val};
 const bed=new T.PlaneGeometry(land.range,land.range,1,1);
 bed.rotateX(-Math.PI/2);
 const ground=finish(new T.Mesh(bed,new T.ShaderMaterial({transparent:true,depthWrite:false,
   uniforms,vertexShader:groundVertex,fragmentShader:groundFragment})),'Ground',groundGroup);
 ground.renderOrder=-3;
 const shadow=finish(new T.Mesh(bed,new T.ShadowMaterial({opacity:land.shadowAlpha,depthWrite:false})),'Cast shadow',groundGroup);
 shadow.receiveShadow=true;shadow.renderOrder=-2;shadow.position.y=.0005;
 const env=finish(new T.HemisphereLight(l.sky,l.bounce,l.skyPower),'Open sky',group);
 const sun=finish(new T.DirectionalLight(l.sun,l.energy),'Sun',group);
 sun.position.copy(vec(...l.direction).normalize().multiplyScalar(land.patch));
 sun.castShadow=true;sun.shadow.mapSize.set(land.shadows,land.shadows);
 const size=land.patch*.457;
 Object.assign(sun.shadow.camera,{left:-size,right:size,top:size,bottom:-size,near:.05,far:land.range});
 sun.shadow.camera.updateProjectionMatrix();sun.shadow.normalBias=.012;sun.shadow.bias=-.00067;sun.shadow.radius=2;
 const edge=finish(new T.DirectionalLight(l.back,l.backPower),'Backlight',group);
 edge.position.copy(vec(...l.edge).normalize().multiplyScalar(land.patch));
 let clearing=[],active=null;
 function change(id){
   if(id===active)return;
   const p=presets[id];
   if(!p)throw Error('Unknown environment');
   active=id;
   scene.background?.dispose?.();
   scene.background=canopy(p,land);
   for(const [name,v] of Object.entries({floorColor:p.floor,rock:p.dirt,highlight:p.light,shade:p.shade,farColor:p.middle}))uniforms[name].value.set(v);
   uniforms.natural.value=p.trees?1:.113;
   for(const object of clearing)dispose(object);
   clearing=[];
   if(p.grass){
     const original=floorScatter(land,p);
     for(const obj of [original,original.clone()]){
       groundGroup.add(obj);clearing.push(obj);
     }
   }
 }
 function update(animal,camera,tilt){
   const p=animal.pose;
   const grade=p.state.slope,s=animal.s;
   groundGroup.rotation.x=grade;
   groundGroup.visible=tilt>=0;
   const distance=p.state.distance/Math.cos(grade);
   uniforms.offset.value=p.state.distance;
   uniforms.sketch.value=animal.layer==='fur'?0:1;
   uniforms.chest.value.copy(p.axis[Math.floor(p.axis.length/2)]);
   uniforms.tilt.value=Math.max(0,tilt);
   p.links.forEach(({foot,phase},i)=>{
     const factor=Math.max(.173,1-phase.raise*1.71);
     uniforms.pads.value[i].set(foot.x,foot.z-s.pads.length*.429,
       (s.pads.width*1.67+.034)*factor,(s.pads.length+.042)*factor);
   });
   for(const obj of clearing)obj.visible=camera.position.distanceTo(p.head)>land.continuity*land.patch&&animal.layer==='fur';
   if(clearing.length){
     const pos=fract(distance/land.span)*land.span;
     clearing[0].position.z=pos;clearing[1].position.z=pos-land.span;
   }
 }
 function destroy(){
   sun.shadow.dispose();scene.background?.dispose?.();scene.background=null;
   dispose(group);
 }
 return {change,update,destroy,group,get preset(){return active}};
}
