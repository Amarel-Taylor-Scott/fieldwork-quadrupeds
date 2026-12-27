// An original swimming study. Coordinates in model units, angles in radians.
import * as THREE from 'three';
import { makeMembrane, makeSurface } from './specimen-map.mjs';

const tau = Math.PI*2;
const resolution = {slices:102, rings:48, rays:48, spans:10, spine:160, eye:48, facets:12};
// Tail to nose. Each section specifies x, centre height, vertical and lateral radius.
const sections = [
  [-.79,.007,0,0],[-.742,.007,.055,.013],[-.687,.007,.077,.025],
  [-.595,.006,.075,.036],[-.48,.004,.089,.046],[-.35,.003,.12,.064],
  [-.18,.002,.156,.085],[.04,0,.189,.109],[.24,-.003,.202,.126],
  [.4,-.009,.201,.132],[.545,-.014,.19,.13],[.67,-.016,.171,.12],
  [.763,-.014,.147,.105],[.83,-.019,.126,.093],[.907,-.026,.092,.071],
  [.965,-.028,.055,.045],[.987,-.023,.034,.024],[1,-.018,0,0]
];
function sectionAt(x) {
  let n=1;
  while(n<sections.length-1&&sections[n][0]<x)n++;
  const a=sections[Math.max(n-2,0)],b=sections[n-1],c=sections[n],d=sections[Math.min(n+1,sections.length-1)];
  const dx=c[0]-b[0], t=THREE.MathUtils.clamp((x-b[0])/dx,0,1);
  return [1,2,3].map(k=>{
    const m=(c[k]-a[k])/(c[0]-a[0])*dx, l=(d[k]-b[k])/(d[0]-b[0])*dx;
    return b[k]+t*(m+t*(3*(c[k]-b[k])-2*m-l+t*(2*(b[k]-c[k])+m+l)));
  });
}
function surface(x,y) {
  const [cy,h,w]=sectionAt(x);
  return w*Math.sqrt(Math.max(0,1-((y-cy)/h)**2));
}

// First two control points locate the attachment line. Remaining points shape the margin.
// Paired surfaces use mirrored local z values.
const branching = [
  {name:'Caudal',rays:19,marks:85,base:[124,109,91],tip:[90,115,98],
   baseLine:[[-.67,.064,0],[-.67,-.054,0]],
   edge:[[-.68,.073,0],[-.842,.159,0],[-1,.205,0],[-.98,.131,0],[-.941,.046,0],[-.94,-.032,0],[-.977,-.128,0],[-1,-.189,0],[-.861,-.152,0],[-.7,-.064,0]]},
  {name:'Dorsal',rays:13,marks:33,base:[145,144,90],tip:[98,117,81],
   baseLine:[[.158,.18,0],[-.13,.153,0]],
   edge:[[.16,.189,0],[.075,.284,0],[-.012,.322,0],[-.064,.305,0],[-.125,.249,0],[-.189,.215,0],[-.147,.172,0],[-.116,.155,0]]},
  {name:'Adipose',rays:2,marks:3,base:[132,128,87],tip:[92,99,70],
   baseLine:[[-.457,.078,0],[-.525,.07,0]],
   edge:[[-.436,.097,0],[-.488,.14,0],[-.56,.15,0],[-.547,.128,0],[-.523,.108,0],[-.516,.078,0]]},
  {name:'Anal',rays:11,marks:0,base:[215,173,137],tip:[139,103,82],
   baseLine:[[-.23,-.131,0],[-.431,-.09,0]],
   edge:[[-.223,-.141,0],[-.331,-.225,0],[-.404,-.236,0],[-.458,-.186,0],[-.49,-.14,0],[-.45,-.138,0],[-.407,-.09,0]]},
  {name:'Pelvic',flap:.015,paired:true,rays:10,marks:0,base:[215,176,139],tip:[148,102,76],
   baseLine:[[.107,-.176,.025],[.033,-.163,.044]],
   edge:[[.104,-.19,.031],[.015,-.242,.083],[-.093,-.26,.136],[-.125,-.24,.158],[-.072,-.202,.12],[.018,-.176,.052]]},
  {name:'Pectoral',flap:.027,paired:true,rays:13,marks:3,base:[194,163,109],tip:[119,89,58],
   baseLine:[[.623,-.074,.102],[.568,-.14,.08]],
   edge:[[.637,-.078,.108],[.572,-.085,.156],[.412,-.132,.221],[.346,-.157,.231],[.363,-.182,.214],[.443,-.184,.17],[.565,-.147,.086]]}
];

const vector=t=>new THREE.Vector3(...t);
function sheet(rows,cols,point,flip=false) {
  const pos=[],uv=[],index=[],colors=[];
  for(let i=0;i<=rows;i++)for(let j=0;j<=cols;j++) {
    const u=i/rows,v=j/cols;
    const [x,y,z,ink]=point(u,v);
    pos.push(x,y,z); uv.push(u,v);
    if(ink!==undefined)colors.push(...new THREE.Color(ink).toArray());
    if(i===rows||j===cols)continue;
    const a=i*(cols+1)+j,b=a+cols+1;
    if(flip)index.push(a,b,a+1,b,b+1,a+1);
    else index.push(a,a+1,b,b,a+1,b+1);
  }
  const g=new THREE.BufferGeometry();
  g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));
  g.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));
  if(colors.length)g.setAttribute('color',new THREE.Float32BufferAttribute(colors,3));
  g.setIndex(index); g.computeVertexNormals();
  return g;
}

const lines=[
  ['Gill opening',.0039,0x623b37,[[.672,.089],[.622,.066],[.602,.017],[.604,-.058],[.635,-.116],[.723,-.153]]],
  ['Gill cover',.0032,0xe6b578,[[.671,.079],[.638,.058],[.611,.015],[.614,-.06],[.65,-.118],[.722,-.15]]],
  ['Cheek',.0019,0x994d49,[[.76,.024],[.729,-.013],[.724,-.085],[.758,-.115],[.817,-.12]]],
  ['Maxilla',.006,0xd6bd90,[[.995,-.01],[.958,-.015],[.885,-.032],[.802,-.056],[.775,-.068],[.783,-.083],[.82,-.081]]],
  ['Mouth',.0041,0x221921,[[.996,-.019],[.947,-.027],[.875,-.044],[.805,-.062],[.787,-.073],[.795,-.085],[.82,-.091]]],
  ['Mandible',.005,0xeadfc0,[[.988,-.033],[.937,-.043],[.89,-.055],[.85,-.069],[.823,-.081],[.825,-.092]]]
];

function face(side,add) {
  const color=new THREE.MeshStandardMaterial({vertexColors:true,roughness:.36,side:THREE.DoubleSide});
  for(const [name,radius,ink,points] of lines) {
    const path=new THREE.CatmullRomCurve3(points.map(([x,y])=>new THREE.Vector3(x,y,0)));
    const geo=sheet(36,4,(u,v)=>{
      const p=path.getPoint(u),t=path.getTangent(u);
      const offset=radius*(2*v-1)*Math.sin(Math.PI*u)**.35;
      const x=p.x-t.y*offset,y=p.y+t.x*offset;
      return [x,y,side*(surface(x,y)+.0022+.001*Math.sin(Math.PI*v)),ink];
    });
    add(name,geo,color);
  }
  const x=.839,y=.03;
  const bands=[[0,0x061012],[.49,0x071118],[.53,0x302411],[.57,0xffda84],[.74,0xb79b4b],[.79,0xffcf6a],[.86,0x46382b],[.95,0x28241e],[1,0x625844]];
  const iris=sheet(bands.length-1,resolution.eye,(u,v)=>{
    const [r,ink]=bands[Math.round(u*(bands.length-1))];
    const dx=r*.047*Math.cos(v*tau),dy=r*.045*Math.sin(v*tau);
    const sheen=1+.25*Math.cos(v*tau*21)*Math.sin(Math.PI*r);
    const z=surface(x+dx,y+dy)+.002+.02*Math.sqrt(1-r*r);
    return [x+dx,y+dy,side*z,new THREE.Color(ink).multiplyScalar(sheen)];
  },side<0);
  const eyeNormal=new THREE.Vector3(.33,.18,side).normalize();
  for(let i=0;i<=resolution.eye;i++)iris.attributes.normal.setXYZ(i,...eyeNormal);
  add('Eye',iris,color);
  const fleck=(name,x,y,size,z,ink)=>{
    const geo=new THREE.SphereGeometry(size,resolution.facets,8);
    geo.scale(1,.72,.54);
    geo.translate(x,y,side*(surface(x,y)+z));
    add(name,geo,new THREE.MeshBasicMaterial({color:ink}));
  };
  fleck('Reflection',.851,.042,.0062,.022,0xffffff);
  fleck('Reflection',.836,.047,.0028,.023,0xd6f7ff);
  fleck('Nostril',.928,.016,.0078,.001,0x2d3027);
}

// Integrate unit tangent vectors down the spine, then rotate each section.
// This preserves the length of the sampled centreline at every phase.
function movement(parts) {
  const steps=resolution.spine, ds=2/steps;
  const [X,Z,C,S]=Array.from({length:4},()=>new Float64Array(steps+1));
  for(const part of parts) {
    const {position,normal}=part.geometry.attributes;
    part.rest=position.array.slice();
    part.axes=normal.array.slice();
    position.setUsage(THREE.DynamicDrawUsage);
    normal.setUsage(THREE.DynamicDrawUsage);
  }
  return function pose(phase=0,amplitude=1,bend=0) {
    if(![phase,amplitude,bend].every(Number.isFinite))throw new TypeError('Pose values must be finite');
    X[0]=1; Z[0]=0;
    for(let i=0;i<=steps;i++) {
      const t=i/steps;
      const angle=(.04+.78*t**3.5)*amplitude*Math.sin(phase-t*tau*1.06)+bend*(t-.33)*1.42;
      C[i]=Math.cos(angle); S[i]=Math.sin(angle);
      if(i) {
        const half=(Math.atan2(S[i-1],C[i-1])+angle)/2;
        X[i]=X[i-1]-ds*Math.cos(half); Z[i]=Z[i-1]-ds*Math.sin(half);
      }
    }
    const pivot=Math.round(steps*.37);
    const dx=1-pivot*ds-X[pivot],dz=-Z[pivot];
    for(const {geometry:g,rest:p,axes:n,flap} of parts) {
      const {position,normal}=g.attributes;
      const a=position.array,b=normal.array;
      const spread=flap?flap*amplitude*Math.sin(phase+flap):0;
      const u=g.attributes.uv.array;
      for(let i=0;i<p.length;i+=3) {
        const t=(1-p[i])/ds,j=Math.min(steps-1,Math.floor(t)),f=t-j;
        const c=C[j]+(C[j+1]-C[j])*f,s=S[j]+(S[j+1]-S[j])*f;
        const lateral=p[i+2]+(flap?spread*u[i/3*2+1]**2:0);
        a[i]=dx+X[j]+(X[j+1]-X[j])*f-lateral*s;
        a[i+2]=dz+Z[j]+(Z[j+1]-Z[j])*f+lateral*c;
        b[i]=n[i]*c-n[i+2]*s; b[i+2]=n[i]*s+n[i+2]*c;
      }
      position.needsUpdate=true; normal.needsUpdate=true;
      g.boundingBox=null; g.boundingSphere=null;
    }
  };
}

export function createSpecimen(seed=1) {
  if(!Number.isSafeInteger(seed))throw new TypeError('Seed must be a safe integer');
  const root=new THREE.Group(),parts=[];
  root.name='Rainbow trout';
  function add(name,g,m) {
    const mesh=new THREE.Mesh(g,m);
    mesh.name=name; mesh.castShadow=true; mesh.receiveShadow=true;
    root.add(mesh); parts.push({geometry:g});
  }
  const skin=sheet(resolution.slices,resolution.rings,(u,v)=>{
    const x=THREE.MathUtils.lerp(sections[0][0],1,u);
    const [cy,h,w]=sectionAt(x);
    return [x,cy+h*Math.cos(v*tau),w*Math.sin(v*tau)];
  });
  const normals=skin.attributes.normal;
  const ring=resolution.rings+1;
  for(let v=0;v<ring;v++) {
    normals.setXYZ(v,-1,0,0);
    normals.setXYZ(resolution.slices*ring+v,1,0,0);
  }
  for(let i=1;i<resolution.slices;i++) {
    const j=i*ring,k=j+resolution.rings;
    const axis=new THREE.Vector3().fromBufferAttribute(normals,j);
    axis.add(new THREE.Vector3().fromBufferAttribute(normals,k)).normalize();
    normals.setXYZ(j,...axis); normals.setXYZ(k,...axis);
  }
  add('Surface',skin,new THREE.MeshStandardMaterial({map:makeSurface(seed),roughness:.42,metalness:.1}));
  for(const [i,design] of branching.entries()) {
    const edge=new THREE.CatmullRomCurve3(design.edge.map(vector));
    const [a,b]=design.baseLine.map(vector);
    const material=new THREE.MeshStandardMaterial({map:makeMembrane(seed+i,design),
      side:THREE.DoubleSide,transparent:true,depthWrite:false,roughness:.52});
    for(const side of design.paired?[1,-1]:[1]) {
      const fin=sheet(resolution.rays,resolution.spans,(u,v)=>{
        const root=a.clone().lerp(b,u),point=edge.getPoint(u);
        const p=root.lerp(point,v*(1-.014*Math.sin(Math.PI*u*design.rays)**2));
        p.x=Math.max(-1,p.x);
        const bulge=.006*Math.sin(Math.PI*v)*Math.sin(u*Math.PI);
        return [p.x,p.y,(p.z+bulge)*side];
      });
      add(design.name,fin,material);
      if(design.flap)parts.at(-1).flap=side*design.flap;
    }
  }
  for(const side of [1,-1])face(side,add);
  const pose=movement(parts);
  return {root,pose};
}
