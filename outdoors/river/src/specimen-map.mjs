// Procedural pigments. Local surface coordinates, in units of the model.
// The drawing specifications are artistic choices, not measurements of an animal.
import * as THREE from 'three';

const tau = 2 * Math.PI;
const pigment = {
  resolution: [1024, 512], scales: [158, 98],
  // cos(angle from the back), red, green, blue in sRGB
  gradient: [
    [-1,226,222,200],[-.86,246,242,222],[-.63,221,226,212],
    [-.41,187,210,209],[-.22,195,196,187],[-.12,213,154,146],
    [.01,210,100,107],[.12,204,122,123],[.23,189,157,125],
    [.34,165,164,121],[.54,146,150,99],[.68,109,127,86],
    [.87,72,102,79],[.96,43,73,64],[1.03,23,43,42]
  ],
  spots: 1620, finResolution: [256,128], spotRadius: [1.3,4.6]
};
export function generator(seed) {
  // Park and Miller recurrence. All products here fit into a JS safe integer.
  let state = Math.abs(Math.trunc(seed)) % 2147483646 + 1;
  return () => (state = 16807 * state % 2147483647) / 2147483647;
}

function tile(w,h,name,paint) {
  const bytes = new Uint8ClampedArray(w*h*4);
  paint(bytes);
  const map = new THREE.DataTexture(new Uint8Array(bytes.buffer),w,h);
  map.name = name;
  map.colorSpace = THREE.SRGBColorSpace;
  map.magFilter = THREE.LinearFilter;
  map.minFilter = THREE.LinearMipmapLinearFilter;
  map.generateMipmaps = true;
  map.needsUpdate = true;
  return map;
}

const mix = (a,b,u) => a + u*(b-a);
const clamp = n => Math.min(1,Math.max(0,n));
const ease = t => clamp(t)**2 * (3-2*clamp(t));

function mottle(bytes,w,h,x,y,a,b,random,strength) {
  const skew = random()-.5, tilt = random()*tau;
  const r = 11+random()*23, g = r+5, blue = g+1;
  const rim = random()*49;
  for (let j=Math.floor(y-b*2);j<=y+b*2;j++) {
    const row = (j+h)%h;
    for (let i=Math.max(0,Math.floor(x-a*2));i<=Math.min(w-1,x+a*2);i++) {
      const t = (j-y)/b, s = (i-x)/a + t*skew;
      const d = (s*s + t*t)*(1+.25*Math.cos(3*Math.atan2(t,s)+tilt));
      if (d>2.2) continue;
      const p = 4*(row*w+i);
      const q = ease((1.44-d)/.85)*strength;
      const glint = rim*ease((2.2-d)/1.2)*strength;
      bytes[p] = mix(bytes[p]+glint,r,q);
      bytes[p+1] = mix(bytes[p+1]+glint,g,q);
      bytes[p+2] = mix(bytes[p+2]+glint,blue,q);
    }
  }
}

export function makeSurface(seed) {
  const {gradient,scales,spots,spotRadius,resolution:[w,h]}=pigment;
  const rand = generator(seed);
  const glitter = Float32Array.from({length:scales[0]*scales[1]},()=>rand());
  const map = tile(w,h,'Opal, rose and olive',(data)=>{
    for(let j=0;j<h;j++) {
      const v=(j+.5)/h, angle=v*tau, c=Math.cos(angle);
      for(let i=0;i<w;i++) {
        const u=(i+.5)/w, k=(j*w+i)*4;
        const plate = ease((u-.742)/.079);
        const wash = Math.sin(23*u + 2*Math.sin(angle*4)) + Math.sin(57*u-3*angle);
        const level = Math.min(1.02,Math.max(-1,c + wash*.021 + (rand()-.5)*.03));
        let stop=1;
        while (gradient[stop][0]<level) stop++;
        const a=gradient[stop-1], b=gradient[stop], t=(level-a[0])/(b[0]-a[0]);
        const row = v*scales[1]+.32*Math.sin(u*8+angle*2);
        const cell = u*scales[0]+(Math.floor(row)&1)*.5+Math.sin(angle*2)*.55;
        const y=row-Math.floor(row)-.5;
        const arc = cell-y*y;
        const x = arc-Math.floor(arc);
        const id = ((Math.floor(row)+scales[1])%scales[1])*scales[0]+(Math.floor(arc)+scales[0])%scales[0];
        const facet = glitter[id];
        const fleck = 48*(facet-.5)+facet**12*52;
        const scale = (1-plate)*(.94-.42*Math.abs(c))*(fleck + 26*Math.exp(-36*(x-.22)**2) - 32*(x**7) - 38*Math.abs(y)**4);
        const groove = Math.exp(-((c-.055)**2)/.00026)*(1-plate);
        const shade = scale + (rand()-.5)*16 + 6*wash - 46*groove;
        const cheek = Math.exp(-((u-.817)**2/.0021+(c+.077)**2/.157));
        const snout = ease((u-.83)/.084)*ease((c+.51)/.37);
        const pearly = Math.sin(18*u+angle*18)*8;
        const cool = (1-plate)*(facet-.5)*24 + pearly;
        data[k]   = mix(mix(a[1],b[1],t)+shade+16*cheek,93+shade,c>.5?0:snout*ease((.5-c)/.42));
        data[k+1] = mix(mix(a[2],b[2],t)+shade-44*cheek+cool*.45,105+shade,snout*ease((.5-c)/.42));
        data[k+2] = mix(mix(a[3],b[3],t)+shade-26*cheek+cool,85+shade,snout*ease((.5-c)/.42));
        data[k+3]=255;
      }
    }
    for(let s=0;s<spots;s++) {
      const x=rand()*w, y=rand()*h, level=Math.cos(y/h*tau);
      if (x>w*.976 || rand() > ease((level+.47)/.82)) continue;
      const radius=mix(...spotRadius,rand()**1.2)*(.82+.2*level);
      mottle(data,w,h,x,y,radius,radius*(.62+rand()*.53),rand,.78+rand()*.22);
    }
  });
  map.wrapT=THREE.RepeatWrapping;
  return map;
}

// Texture space follows the spread of rays from the common attachment to the edge.
export function makeMembrane(seed,design) {
  const [w,h]=pigment.finResolution;
  const random = generator(seed);
  const {name,rays,marks,base,tip} = design;
  return tile(w,h,name,(data)=>{
    for(let j=0;j<h;j++) {
      for(let i=0;i<w;i++) {
        const p=(j*w+i)*4, u=(i+.5)/w, v=(j+.5)/h;
        const theta=tau*u*rays;
        const ridge=(.5+.5*Math.cos(theta))**3;
        const split=ease((v-.46)/.4)*(.5+.5*Math.cos(theta*2))**6;
        const edge=ease((.062-u)/.035);
        const hem=ease((v-.87)/.1);
        const shade=49*ridge - 15*Math.sin(theta) + 32*split - 21*hem + (random()-.5)*14;
        const ivory=.64*ease((.024-u)/.018);
        for(let c=0;c<3;c++) {
          data[p+c]=mix(mix(base[c],tip[c],v)+shade-edge*45,244,ivory);
        }
        data[p+3]=Math.min(255,174+47*ridge+35*edge+44*(1-v));
      }
    }
    for(let n=0;n<marks;n++) {
      const r=1+random()*4;
      mottle(data,w,h,w*(.035+.93*random()),h*(.15+.74*random()),r,r*(.72+random()*.6),random,.81);
    }
  });
}
