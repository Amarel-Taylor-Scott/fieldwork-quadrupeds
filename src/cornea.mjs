// Refractions are evaluated in the local corneal frame. The ocular
// highlight follows the direction of the light and the camera, even
// when the animal looks away. The iris is behind the curved tear film.
import {T,vec,color,clamp,lerp} from './common.mjs';

const vertex=`
 attribute vec2 edges;
 varying vec2 plane,margin;
 varying vec3 here,front,axis,up,normalOut;
 uniform vec3 pole,across;
 void main(){
   mat3 basis=mat3(modelMatrix);
   vec4 world=modelMatrix*vec4(position,1.);
   front=normalize(basis*pole);
   axis=normalize(basis*across);
   up=normalize(basis[1]);
   normalOut=basis*normal;
   here=world.xyz;
   plane=uv;
   margin=edges;
   gl_Position=projectionMatrix*viewMatrix*world;
 }`;

const fragment=`
 varying vec2 plane,margin;
 varying vec3 here,front,axis,up,normalOut;
 uniform vec2 gaze;
 uniform vec3 keyRay,tint;
 uniform vec4 shape,coat,iris,wet,stroma;
 uniform vec2 ruff;
 uniform float dilation,irisWidth,lux,opening,reflected,fillLight;
 uniform samplerCube grove;
 float hash(vec2 p){
   vec3 a=fract(p.xyx*vec3(.1031,.11369,.13787));
   a+=dot(a,a.yzx+19.19);
   return fract((a.x+a.y)*a.z);
 }
 float field(vec2 q){
   vec2 i=floor(q),u=fract(q);
   u=u*u*(3.-2.*u);
   return mix(mix(hash(i),hash(i+vec2(1.,0.)),u.x),
     mix(hash(i+vec2(0.,1.)),hash(i+vec2(1.)),u.x),u.y);
 }
 float band(float x){
   return exp(-x*x);
 }
 void main(){
   vec3 V=normalize(cameraPosition-here),N=normalize(normalOut);
   if(dot(N,front)<0.)N=-N;
   vec3 T=refract(-V,N,shape.x);
   vec2 shift=vec2(dot(T,axis),dot(T,up))/max(.27,-dot(T,front));
   vec2 p=plane+shift*(shape.y+shape.z*clamp(1.-dot(plane,plane),0.,1.))-gaze;
   float line=clamp(.82*length(fwidth(p)),.002,.19);

   float r=length(p)/iris.x;
   float key=clamp(.52+.5*dot(keyRay,front),.12,1.);
   // Use closed circular coordinates so no seam crosses the visible iris.
   vec2 radial=p/max(length(p),.001);
   float haze=field(p*6.8);
   vec2 warp=vec2(.056*haze+.029*sin(r*16.),-.031*haze+.017*cos(r*11.));
   float crypt=field(15.*(radial+warp)+r*3.);
   float fine=field(72.*(radial+.23*warp)+r*4.7);
   float resolvable=1.-smoothstep(.009,.058,line);
   float granules=field(p*91.);
   float filament=mix(1.,.69+.44*fine+.18*granules,resolvable);
   float fibers=(.67+.53*crypt+.26*haze)*filament;
   float w=clamp(.61-.41*p.y,.17,1.);
   vec3 amber=tint*(.33+.91*w)*fibers;
   amber*=mix(vec3(1.18,.88,.62),vec3(.93,1.04,1.21),smoothstep(.49,.97,r));
   amber*=1.-.37*band((r-.56-.113*crypt)*14.)*smoothstep(.14,.8,haze);
   float limbus=smoothstep(.75,.976,r-.044*(crypt-.5));
   vec3 sclera=vec3(.103,.065,.044)*(.75+.3*haze);
   vec3 c=mix(amber,vec3(.016,.008,.005),limbus);
   c=mix(c,sclera,smoothstep(.977,1.18,r));
   float width=iris.y*irisWidth*dilation;
   vec2 pupil=p/vec2(width,max(width,iris.z*iris.x));
   pupil.x*=1.+coat.x*pupil.y*pupil.y;
   float mask=length(pupil);
   // The fine rim is filtered in screen space at each magnification.
   float aa=clamp(.64*fwidth(mask),.011,.31);
   float edge=mask+stroma.x*(crypt-.5);
   float lip=smoothstep(1.-aa,1.+aa,edge);
   // A smooth edge and a separate pigmented ruff. Fibers converge on
   // the aperture without carving the irregular texture into the pupil.
   float inner=(mask-1.)/max(.1,mask);
   float wave=field(radial*7.3+warp);
   float corrugation=field(135.*(radial+warp*.116)+r*3.);
   float ledge=stroma.w+stroma.z*(2.*wave-1.)+.046*(crypt-.5);
   float collarette=band((inner-ledge)/(.033+line));
   float strands=(corrugation-.5)*resolvable;
   float rim=band(inner/(ruff.x+line));
   float vault=1.-smoothstep(.73,1.10,r);
   vec3 gold=vec3(.88,.51,.161)*clamp(.93-p.y,.12,1.);
   c*=1.-vault*stroma.y*(rim+.46*collarette);
   c*=1.+.61*strands*vault;
   c+=gold*(.07*collarette+.04*rim)*vault*(.32+fine);
   c=mix(vec3(.0018,.0013,.0014),c,lip);
   float upper=smoothstep(-.01,.40,margin.x);
   float lower=smoothstep(-.015,.15,margin.y);
   float shade=(1.-coat.y*(1.-upper))*(.68+.32*lower);
   c*=shade*(.49+.51*key)*(.47+.53*lux)*(.42+.58*opening);
   // Oblique views show less transmitted light and stronger reflection.
   vec3 R=reflect(-V,N);
   float f=1.-max(0.,dot(N,V));
   float fres=.021+.979*f*f*f*f*f;
   float sky=smoothstep(-.23,.58,R.y);
   float branch=field(R.xz*22.+R.y*7.);
   vec3 canopy=vec3(.205,.285,.362)*sky*(.66+.44*branch);
   vec3 woods=textureCube(grove,R).rgb;
   vec3 world=mix(canopy,woods,reflected*coat.z);
   vec3 clear=normalize(keyRay);
   vec3 openingRay=normalize(clear*vec3(1.19,.41,1.));
   vec3 pin=normalize(openingRay+vec3(-.115,-.059,.078));
   // Warm gaps above the tree line. Mapping reflected rays in the sky
   // makes these accents move across the iris as the lens swings round.
   float clouds=field(R.xz*8.+R.y*17.);
   float bandLight=band((R.y-.24)/.23)*smoothstep(.33,.76,clouds);
   float leaves=smoothstep(.46,.91,field(R.xz*43.+R.y*27.));
   // Restrict the size of tiny lights by the projected sample footprint.
   float radius=wet.w+min(.066,.42*line);
   float spot=length(R-clear);
   float fill=length(R-openingRay);
   float k=band(spot/radius)+1.16*band(fill/(1.26*radius))+.91*band(length(R-pin)/(.77*radius));
   float large=band(spot/.19)+.72*band(fill/.15);
   float fleck=bandLight*leaves*mix(.45,1.,min(1.,line*16.));
   float occlusion=smoothstep(.001,.08,margin.x)*smoothstep(.001,.08,margin.y);
   float side=smoothstep(.07,.47,dot(V,front));
   float reflection=min(.67,fres+coat.w);
   // Preserve a dark pupil below the reflected canopy.
   float returnLight=mix(ruff.y,1.,max(lip,sky));
   vec3 reflectedLight=world*reflection*.71*returnLight+vec3(.025,.05,.075)*sky*(.42+.5*branch);
   c=c*(1.-reflection)*(.4+.6*side)+reflectedLight*(.26+.74*occlusion);
   c+=wet.x*vec3(1.,.97,.88)*(1.88*k+.058*large+.218*fleck)*occlusion*(.46+.54*lux);
   // A small card overhead gives a softer, interrupted second catchlight
   // on the side away from the sun. Project it on the same tear film.
   vec3 brow=normalize(front+up*.152+axis*.078);
   vec3 edgeRay=normalize(front+up*.119+axis*.119);
   // An artistic fill above the set follows the brow. Let each of its
   // two small glints drift slightly as the viewpoint changes.
   vec3 halfVec=normalize(brow+V*.076);
   vec3 smallVec=normalize(edgeRay+V*.076);
   float angleWeight=1.-.75*clamp(large,0.,1.);
   float card=.68*radius;
   float bounce=1.43*band(length(N-halfVec)/card)+.89*band(length(N-smallVec)/(.81*card));
   c+=fillLight*vec3(.87,.93,1.)*bounce*occlusion*angleWeight*(.17+.83*lux)*side;
   // A meniscus collects a narrow, interrupted band of light at the lower lid.
   float meniscus=band((margin.y-.027)/max(.016,line));
   c+=iris.w*vec3(.93,.84,.71)*meniscus*(.04+.89*pow(branch,3.))*opening;
   float corner=(1.-smoothstep(-1.,-.83,plane.x-wet.y*(1.-opening)*.24-.16*plane.y));
   c=mix(c,vec3(.068,.019,.014)+reflection*world,corner*wet.z);
   gl_FragColor=vec4(c,1.);
   #include <tonemapping_fragment>
   #include <colorspace_fragment>
 }`;

export function glass(s,design,detail,basis,sign){
 const c=design,g=detail.globe;
 const uniforms={};
 for(const [key,value] of Object.entries({
   pole:basis.n,across:basis.u,keyRay:vec(...g.light).normalize(),
   tint:color(c.tint).multiplyScalar(c.sun),gaze:new T.Vector2(),
   shape:new T.Vector4(g.refraction,g.parallax,g.limbDepth,sign),
   coat:new T.Vector4(c.cap,c.upperShade,c.veil,c.sheen),
   stroma:new T.Vector4(c.stroma.boundary,c.stroma.frill,c.stroma.scallop,c.stroma.streak),
   ruff:new T.Vector2(c.stroma.inner,c.stroma.retina),
   iris:new T.Vector4(c.iris,c.pupil,c.vertical,c.rimLight),
   wet:new T.Vector4(c.glint,detail.orbital.eyeWet,c.wake,c.bloom),
   grove:null,fillLight:c.fill,reflected:0,opening:1,dilation:1,lux:1,irisWidth:1
 }))uniforms[key]={value};
 const material=new T.ShaderMaterial({vertexShader:vertex,fragmentShader:fragment,uniforms,side:T.DoubleSide});
 function illuminate(direction,energy,texture=null){
   const power=clamp(energy);
   uniforms.irisWidth.value=lerp(c.dim,c.bright,power**g.response);
   uniforms.lux.value=power;
   uniforms.grove.value=texture;
   uniforms.reflected.value=texture?1:0;
   uniforms.keyRay.value.copy(direction).normalize();
 }
 function update(state){
   uniforms.gaze.value.set(clamp(sign*state.gazeX*detail.lateral-c.regard,-detail.lateral,detail.lateral),c.elevation+detail.vertical*state.gazeY);
   uniforms.dilation.value=state.dilation;
   uniforms.opening.value=clamp(1-state.blink);
 }
 return {material,illuminate,update};
}
