import {T,vec,noise,color,lerp,clamp,ramp,eyeBasis,finish,attributes} from './common.mjs';
import {pigment} from './pigment.mjs';

const header=`
varying vec3 vTint, vPosition, vNormal, vStrand, vBind, vComb;
uniform vec3 ranges;
uniform float coverage,lay,clump,gloss,depth,dust,frost;
uniform float microSize, microHeight, mesoSize, mesoContrast, macroSize, macroContrast, legDarkness;
varying float vAge, vLuma, vContact, vDepthInRig;
uniform vec4 edgeMask, resolution;
#ifndef UNDERCOAT
varying float vAcross;
#endif
uniform vec3 keyLight, skyLight, edgeLight, sun, sky, back, bounce;
uniform vec3 mistColor;
uniform vec2 mistBand;
uniform float clock, wind, flutter, fiberLuster, grain, sliceAt;
`;
const light=`
float hash3(vec3 p){
  p=fract(p*.1031); p+=dot(p,p.yzx+33.33); return fract((p.x+p.y)*p.z);
}
float scatter(vec3 p){
  vec3 j=floor(p),w=fract(p);w=w*w*(3.-2.*w);
  return mix(mix(mix(hash3(j),hash3(j+vec3(1,0,0)),w.x),
                 mix(hash3(j+vec3(0,1,0)),hash3(j+vec3(1,1,0)),w.x),w.y),
             mix(mix(hash3(j+vec3(0,0,1)),hash3(j+vec3(1,0,1)),w.x),
                 mix(hash3(j+vec3(0,1,1)),hash3(j+vec3(1,1,1)),w.x),w.y),w.z);
}
float hairSpec(vec3 halfV,vec3 tangent){
  float d=dot(halfV,tangent);
  return pow(max(0.,1.-d*d),16.);
}
void main(){
  if(vDepthInRig<sliceAt)discard;
  float alpha=1.;
  #ifndef UNDERCOAT
    // The triangle is a carrier. Trim both ends so a magnified root
    // is round instead of a flat, wide brush. MSAA retains fine strands.
    float foot=smoothstep(0.,edgeMask.y,vAge);
    float radius=mix(edgeMask.x,edgeMask.z,sqrt(foot))*(1.-vAge);
    float side=radius-abs(vAcross);
    float aa=max(.001,resolution.w*fwidth(side));
    alpha=smoothstep(-aa,aa,side);
    if(alpha<edgeMask.w)discard;
  #endif
  vec3 N=normalize(vNormal), V=normalize(cameraPosition-vPosition), H=normalize(keyLight+V);
  vec3 D=normalize(vStrand);
  float fiber=hairSpec(H,D);
  float rim=pow(1.-clamp(dot(N,V),0.,1.),3.);
  float occlusion=mix(.44,1.,smoothstep(-.015,.33,vBind.y));
  vec3 base=vTint;
  float fine=1.;
  vec3 coord=vBind;
  float broad=scatter(coord*macroSize+.22*scatter(coord*macroSize*1.84));
  float patches=2.*(broad-.5)*macroContrast;
  float fleck=scatter(coord*mesoSize);
  float highlight=scatter(coord*mesoSize*1.9+.31*fleck);
  float low=1.-smoothstep(.046,.41,vBind.y);
  float pattern=1.+ranges.z*(patches-low*legDarkness)+ranges.y*mesoContrast*(fleck+highlight-1.);
  base*=max(.165,pattern);
  base=mix(base,vec3(.392,.24,.123),dust*(.23+low*.749)*(.681+.44*broad));
  #ifdef UNDERCOAT
    // The derivative filter fades detail below one pixel. Use the bind
    // comb for coordinates so fine fibers never swim across a turning face.
    vec3 tangent=normalize(vComb);
    vec3 axis=vBind-dot(vBind,tangent)*tangent*.91;
    float pixel=length(fwidth(vBind))*microSize;
    float lod=1.-smoothstep(.34,2.28,pixel);
    float micro=scatter(vBind*microSize*.556)+.593*scatter(axis*microSize)+.47*scatter(vBind*microSize*.19);
    float line=sin(micro*17.7+.73*highlight);
    fine+=ranges.x*grain*((micro-1.)*3.485+line*.353)*(.173+.827*lod);
    base*=fine*(.825+.245*fleck);
    // A short convolution along the resting comb makes direction visible
    // between strands. Its weight fades at the sampling limit.
    vec3 seed=vBind*microSize*resolution.x;
    float seen=1.-smoothstep(.33,1.49,pixel*resolution.x);
    float lines=.5;
    if(seen>0.){
      vec3 stride=tangent*.81;
      lines=.29*scatter(seed)+.23*(scatter(seed-stride)+scatter(seed+stride))
        +.125*(scatter(seed-2.*stride)+scatter(seed+2.*stride));
      lines=smoothstep(.19,.82,lines);
    }
    float textureWeight=seen*ranges.x;
    base*=1.+resolution.y*(lines-.5)*textureWeight;
    vec3 tangent2=normalize(cross(N,D)+vec3(.0001));
    N=normalize(N+tangent2*((micro-.872)*microHeight*lod*ranges.x+(lines-.5)*resolution.z*textureWeight));
  #else
    base=mix(base,vec3(.725,.739,.718),frost*vAge*vAge*(.75+.25*highlight));
    base*=.922+.16*ranges.x*highlight;
  #endif
  float knee=dot(N,keyLight);
  float direct=smoothstep(-.27,1.06,knee);
  vec3 illumination=sky*(.31+.254*(.5+.5*N.y)+.21*max(0.,dot(N,skyLight)))+
                    bounce*(.092-.046*N.y)+sun*(direct*.642)+back*(max(0.,dot(N,edgeLight))*.407);
  float sheen=(.105+.67*rim)*fiber*max(0.,knee)+.45*rim*max(0.,dot(N,edgeLight));
  vec3 c=depth*base*illumination+gloss*fiberLuster*sheen*mix(sqrt(max(base,vec3(0.))),back,.35);
  c+=gloss*gloss*.022*pow(max(0.,dot(N,H)),33.)*(.42+.58*fleck)*sun;
  c+=rim*back*(.022+.052*vAge)*max(.17,dot(N,edgeLight));
  float distant=smoothstep(mistBand.x,mistBand.y,distance(cameraPosition,vPosition));
  gl_FragColor=vec4(mix(occlusion*c*vLuma*vContact,mistColor,distant),alpha);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}
`;
const velvet=`
attribute vec3 pigment, strand, bindPose, groom;
attribute float rayLight;
void main(){
  vec4 point=modelMatrix*vec4(position,1.);
  vPosition=point.xyz;vDepthInRig=position.z;
  vBind=bindPose;vComb=groom;
  vNormal=mat3(modelMatrix)*normal;
  vStrand=mat3(modelMatrix)*strand;
  vContact=rayLight;vAge=0.;vLuma=1.;vTint=pigment;
  gl_Position=projectionMatrix*viewMatrix*point;
}
`;
const guard=`
uniform sampler2D roots;
uniform int mapWidth;
attribute vec3 anchors, portion;
attribute vec4 variation;
attribute vec3 coat, follicle;
attribute vec3 groupFields;
uniform vec2 fibersVisible;
vec4 readSkin(int id,int lane){
  int address=id*3+lane;
  return texelFetch(roots,ivec2(address%mapWidth,address/mapWidth),0);
}
void main(){
  if(mix(fibersVisible.x,fibersVisible.y,groupFields.z)<.5){
    gl_Position=vec4(2.,2.,2.,1.);return;
  }
  ivec3 ids=ivec3(anchors);
  vec4 A=readSkin(ids.x,0),B=readSkin(ids.y,0),C=readSkin(ids.z,0);
  vContact=dot(vec3(A.w,B.w,C.w),portion);
  vec3 base=A.xyz*portion.x+B.xyz*portion.y+C.xyz*portion.z;
  vec3 n=normalize(readSkin(ids.x,1).xyz*portion.x+readSkin(ids.y,1).xyz*portion.y+readSkin(ids.z,1).xyz*portion.z);
  vec3 dir=readSkin(ids.x,2).xyz*portion.x+readSkin(ids.y,2).xyz*portion.y+readSkin(ids.z,2).xyz*portion.z;
  vec3 comb=normalize(dir-dot(n,dir)*n+vec3(1.e-5));
  vec3 lateral=cross(comb,n);
  vec3 breeze=vec3(sin(base.z*5.+clock*flutter),.4*sin(base.z*9.+clock*flutter),.2)*wind;
  float bundle=ranges.y*clump;
  float tipBend=position.z;
  vAcross=sign(position.x)*(1.-tipBend);
  float lift=(.482+variation.z*ranges.x+.157*groupFields.y*bundle)*(1.-.387*tipBend);
  float lateralBend=variation.x*ranges.x+.391*bundle*groupFields.x+.056*sin(groupFields.y*11.+tipBend*3.);
  vec3 axis=normalize(comb*(.868+variation.w)*lay+n*lift+lateral*lateralBend+breeze);
  vec4 p=modelMatrix*vec4(base,1.);
  vec3 D=normalize(mat3(modelMatrix)*axis);
  vec3 W=normalize(cross(D,cameraPosition-p.xyz)+1.e-6);
  float reach=position.y*coverage*(1.+.143*groupFields.y*bundle);
  float scale=length(modelMatrix[1].xyz);
  vec3 point=p.xyz+scale*(W*position.x+D*reach);
  vDepthInRig=base.z;
  vPosition=point;vBind=follicle;vComb=comb;vAge=position.z;vTint=coat;vLuma=1.+(variation.y-1.)*ranges.x;
  vNormal=mat3(modelMatrix)*n;
  vStrand=D;
  gl_Position=projectionMatrix*viewMatrix*vec4(point,1.);
}
`;

// Each immutable strand stores three indices and barycentric weights. The GPU
// resolves the roots from this frame's deformed surface, including sliding.
export function fibers(s,asset,geometry,group,display,sliceAt,finishSpec,quality,accel){
 const p=display.sampling, l=display.light,scale=finishSpec.scale,g=finishSpec.groom;
 const n=asset.vertices, tri=asset.triangles, rest=asset.positions, width=p.mapWidth;
 const raw=new Float32Array(width*Math.ceil(n*3/width)*4);
 const texture=new T.DataTexture(raw,width,raw.length/width/4,T.RGBAFormat,T.FloatType);
 const uniforms={mistBand:{value:new T.Vector2(1e4,1e5)},mistColor:{value:color(0)},sliceAt,fibersVisible:{value:new T.Vector2(1,1)}};
 for(const [k,v] of Object.entries({roots:texture,mapWidth:width,keyLight:vec(...l.direction).normalize(),
   skyLight:vec(...l.soft).normalize(),edgeLight:vec(...l.edge).normalize(),sun:color(l.sun),
   sky:color(l.sky),back:color(l.back),bounce:color(l.bounce),clock:0,wind:p.wind,flutter:p.windTempo,
   fiberLuster:l.fiber,grain:scale.grain,ranges:vec(1,1,1),coverage:1,lay:1,clump:1,gloss:1,depth:1,dust:0,frost:0,...scale}))uniforms[k]={value:v};
 uniforms.edgeMask={value:new T.Vector4(g.root,g.rootFade,g.taper,g.gradient)};
 uniforms.resolution={value:new T.Vector4(g.lineScale,g.lineWeight,g.lineHeight,g.bleed)};
 const create=(source,defs={})=>new T.ShaderMaterial({uniforms,defines:defs,vertexShader:header+source,
   fragmentShader:header+light,side:T.DoubleSide,alphaToCoverage:!defs.UNDERCOAT});
 const pigmentArray=new Float32Array(n*3),comb=new Float32Array(n*3),strand=new Float32Array(n*3),
       skinColor=new Float32Array(n*3),length=new Float32Array(n);
 const liner=new T.BufferGeometry();
 liner.setIndex(geometry.index);
 liner.setAttribute('position',geometry.attributes.position);
 liner.setAttribute('normal',geometry.attributes.normal);
 const rayLight=new Float32Array(n).fill(1);
 attributes(liner,{rayLight:[rayLight,1],strand,pigment:pigmentArray,bindPose:rest,groom:comb});
 const velvetMesh=finish(new T.Mesh(liner,create(velvet,{UNDERCOAT:1})),'Short pelt',group);
 velvetMesh.castShadow=true;
 const dense=quality==='cinema',countPer=dense?5:3;
 const density=p.density*finishSpec.detail[quality];
 const a=vec(),b=vec(),c=vec(),desired=new Float32Array(tri.length/3),rng=noise(p.seed);
 const widths=new Float32Array(desired.length);
 const delta=vec(),basis=eyeBasis(s,1),w=s.eyes.width;
 // Spend the extra strand budget on the cheek, eye and ear, with
 // narrower fibers close to the cornea. The count is fixed at creation.
 let total=0;
 for(let k=0;k<tri.length;k+=3){
   a.fromArray(rest,3*tri[k]);b.fromArray(rest,3*tri[k+1]);c.fromArray(rest,3*tri[k+2]);
   const centre=delta.copy(a).add(b).add(c).multiplyScalar(1/3);
   const scalp=ramp(g.reach,0,(centre.z-s.neck.origin[2])/s.skull[2])*
     ramp(-g.throat,0,(centre.y-s.neck.origin[1])/s.skull[1]);
   centre.x=Math.abs(centre.x);delta.sub(basis.center);
   const radial=delta.length()/w;
   const detail=ramp(g.detailRadius,g.orbitFloor,radial)*scalp;
   const factor=g.emphasis[quality],vis=lerp(g.bodyWidth,g.faceWidth,scalp);
   widths[k/3]=lerp(g.bodyWidth,lerp(vis,g.detailWidth,detail),Math.min(1,factor));
   const expected=lerp(1,lerp(g.faceDensity,g.orbitDensity,detail),scalp);
   const ratio=lerp(1,expected,factor);
   const count=Math.floor(density*b.sub(a).cross(c.sub(a)).length()*.5*ratio+rng());
   desired[k/3]=count;total+=count;
 }
 if(total>finishSpec.detail.densityLimit)throw Error('Increase the fiber budget or reduce density');
 const size=total*countPer;
 const pos=new Float32Array(size*3),anchors=new Uint16Array(size*3),portion=new Float32Array(size*3);
 const variation=new Float32Array(size*4),shade=new Float32Array(size*3),follicle=new Float32Array(size*3);
 const groupFields=new Float32Array(size*3);
 const hair=attributes(new T.BufferGeometry(),{position:pos,anchors,portion,variation:[variation,4],
   coat:shade,follicle,groupFields});
 if(dense){
   const faces=new Uint32Array(total*9);
   for(let i=0;i<total;i++){
     const j=i*countPer;
     faces.set([j,j+1,j+2,j+2,j+1,j+3,j+2,j+3,j+4],i*9);
   }
   hair.setIndex(new T.BufferAttribute(faces,1));
 }
 const hairs=finish(new T.Mesh(hair,create(guard)),'Surface-bound guard hairs',group);
 hairs.castShadow=false;
 function paint(style){
   const sample=pigment(s,style,display.detail,asset.id);
   for(let i=0;i<n;i++){
     const j=i*3,f=sample(rest[j],rest[j+1],rest[j+2]);
     f.shade.toArray(pigmentArray,j);f.skin.toArray(skinColor,j);f.comb.toArray(comb,j);
     length[i]=f.length;
   }
   const random=noise(p.seed);
   let t=0;
   for(let k=0;k<tri.length;k+=3){
     const i=tri[k],j=tri[k+1],h=tri[k+2],count=desired[k/3];
     for(let f=0;f<count;f++,t++){
       const q=Math.sqrt(random()),u=1-q,v=q*random(),w=q-v;
       const size=length[i]*u+length[j]*v+length[h]*w;
       const guard=random()<p.guard;
       const reach=size*(1+p.lengthNoise*(random()*2-1))*(guard?1.52:1);
       const breadth=widths[k/3]*Math.min(guard?p.fineWidth*g.guardWidth:p.width,reach*.18)*(random()*.68+.66);
       const yaw=p.scatter*(2*random()-1),tilt=p.scatter*(random()-.44),grain=1+s.hair.shade*(random()*2-1)*1.87;
       const off=t*countPer*3;
       if(dense)pos.set([-breadth,0,0,breadth,0,0,-breadth*.716,reach*.55,.55,breadth*.716,reach*.55,.55,0,reach,1],off);
       else pos.set([-breadth,0,0,breadth,0,0,0,reach,1],off);
       const x=scale.mesoSize*(rest[i*3]*u+rest[j*3]*v+rest[h*3]*w);
       const y=scale.mesoSize*(rest[i*3+1]*u+rest[j*3+1]*v+rest[h*3+1]*w);
       const zed=scale.mesoSize*(rest[i*3+2]*u+rest[j*3+2]*v+rest[h*3+2]*w);
       const curls=Math.sin(1.737*y+.474*zed+.8*Math.cos(x*2.34));
       const peaks=Math.cos(2.219*x-.624*y+.93*zed+.521*Math.sin(1.316*zed+.128*x));
       for(let z=0;z<countPer;z++){
         const start=off+z*3,id=t*countPer+z;
         anchors[start]=i;anchors[start+1]=j;anchors[start+2]=h;
         portion[start]=u;portion[start+1]=v;portion[start+2]=w;
         variation[4*id]=yaw;variation[4*id+1]=grain*lerp(scale.rootDark,scale.guardLight,pos[start+2]);
         variation[4*id+2]=tilt;variation[4*id+3]=s.hair.laid-.77;
         groupFields[3*id]=curls;groupFields[3*id+1]=peaks;groupFields[3*id+2]=Number(guard);
         for(let d=0;d<3;d++){
           shade[start+d]=u*pigmentArray[i*3+d]+v*pigmentArray[j*3+d]+w*pigmentArray[h*3+d];
           follicle[start+d]=u*rest[i*3+d]+v*rest[j*3+d]+w*rest[h*3+d];
         }
       }
     }
   }
   uniforms.fiberLuster.value=l.fiber*(style.pattern==='sleek'?2:1);
   liner.attributes.pigment.needsUpdate=true;
   for(const attr of Object.values(hair.attributes))attr.needsUpdate=true;
 }
 const nativePack=accel?.atlas(asset);
 function update(time,drivers){
   const pos=geometry.attributes.position.array,norm=geometry.attributes.normal.array,dir=vec();
   if(nativePack&&drivers)nativePack(pos,norm,comb,drivers,strand,raw);
   else for(let i=0;i<n;i++){
     const j=i*3,k=i*12;
     dir.fromArray(comb,j);
     if(drivers)dir.transformDirection(drivers[asset.indices[i*asset.influences]]);
     dir.toArray(strand,j);
     for(let d=0;d<3;d++){
       raw[k+d]=pos[j+d];raw[k+4+d]=norm[j+d];raw[k+8+d]=strand[j+d];
     }
   }
   for(let i=0;i<n;i++)raw[i*12+3]=rayLight[i];
   texture.needsUpdate=true;
   liner.attributes.strand.needsUpdate=true;
   uniforms.clock.value=time;
 }
 function materialPreset(name='field',ranges=[1,1,1]){
   const coat=finishSpec.coats[name];
   if(!coat)throw Error('Unknown material');
   uniforms.ranges.value.fromArray(ranges);
   for(const field of ['lay','gloss','depth','frost','dust'])uniforms[field].value=coat[field];
   uniforms.wind.value=p.wind*coat.wind;
   uniforms.coverage.value=coat.reach;
   uniforms.clump.value=coat.clump*scale.clump;
 }
 paint(s.styles[0]);materialPreset();
 function shadeLight(weights){
   rayLight.set(weights);
   for(let i=0;i<n;i++)raw[i*12+3]=rayLight[i];
   liner.attributes.rayLight.needsUpdate=true;
   texture.needsUpdate=true;
 }
 function select(short,long){
   uniforms.fibersVisible.value.set(+short,+long);
   hairs.material.uniformsNeedUpdate=true;
 }
 return {uniforms,update,paint,shade:shadeLight,select,rayLight,texture:materialPreset,total,countPer,hairs,velvetMesh,skinColor,anchors,portion,raw};
}
