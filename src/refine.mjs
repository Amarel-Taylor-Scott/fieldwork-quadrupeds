import {T,clamp,ramp} from './common.mjs';

// Loop subdivision uses the two faces incident to each edge. The exact same
// stencil is applied to muscle, fat and skin so the layers stay coherent.
export function refine(asset,graph,c,accel){
 const {vertices:n,positions,triangles,indices,influences}=asset;
 const {edges,index,ids}=graph;
 const count=n+edges.length/2;
 if(count>65535)throw Error('Choose a smaller cage before subdividing');
 const id=(a,b)=>a<b?a*n+b:b*n+a;
 const edgeSlots=new Map(),tri=new Uint16Array(triangles.length*4);
 const opposite=new Uint16Array(edges.length),incident=new Uint8Array(edges.length/2);
 const rule=new Float32Array(n),fixed=new Float32Array(n),binding=new Uint8Array(count);
 for(let i=0;i<n;i++){
   const degree=index[i+1]-index[i];
   // Loop's original extraordinary vertex rule.
   rule[i]=(.625-(.375+.25*Math.cos(2*Math.PI/degree))**2)/degree;
   binding[i]=indices[i*influences];
   const name=asset.drivers[binding[i]];
   fixed[i]=name==='head'?c.preserveFace:name.startsWith('limb')&&name.endsWith('3')?c.preserveSole:0;
   rule[i]*=1-fixed[i];
 }
 for(let k=0;k<edges.length;k+=2){
   const a=edges[k],b=edges[k+1],slot=k/2;
   edgeSlots.set(id(a,b),slot);
   binding[n+slot]=asset.weights[a*influences]>asset.weights[b*influences]?binding[a]:binding[b];
 }
 function midpoint(i,j,k){
   const t=edgeSlots.get(id(i,j));
   if(t===undefined||incident[t]===2)throw Error('An edge is missing or non-manifold');
   opposite[t*2+incident[t]++]=k;
   return n+t;
 }
 for(let k=0;k<triangles.length;k+=3){
   const a=triangles[k],b=triangles[k+1],d=triangles[k+2];
   const ab=midpoint(a,b,d),bd=midpoint(b,d,a),da=midpoint(d,a,b);
   tri.set([a,ab,da,b,bd,ab,d,da,bd,ab,bd,da],k*4);
 }
 if(incident.some(x=>x!==2))throw Error('Refinement requires a closed surface');
 const fraction=new Float32Array(edges.length/2);
 for(let k=0;k<edges.length;k+=2)fraction[k/2]=(1-Math.max(fixed[edges[k]],fixed[edges[k+1]]))*.125;
 function apply(input,out,dim=3){
   for(let i=0;i<n;i++){
     const lo=index[i],hi=index[i+1],r=rule[i],own=1-r*(hi-lo),offset=dim*i;
     for(let d=0;d<dim;d++){
       let sum=0;
       for(let k=lo;k<hi;k++)sum+=input[ids[k]*dim+d];
       out[offset+d]=input[offset+d]*own+sum*r;
     }
   }
   for(let k=0;k<edges.length;k+=2){
     const f=fraction[k/2],a=edges[k]*dim,b=edges[k+1]*dim,x=opposite[k]*dim,y=opposite[k+1]*dim;
     const j=(n+k/2)*dim;
     for(let d=0;d<dim;d++)out[j+d]=(.5-f)*(input[a+d]+input[b+d])+f*(input[x+d]+input[y+d]);
   }
   return out;
 }
 const surface={id:asset.id,vertices:count,triangles:tri,indices:binding,influences:1,drivers:asset.drivers,
  positions:apply(positions,new Float32Array(count*3)),pin:apply(asset.pin,new Float32Array(count),1)};
 const native=accel?.subdivision(index,ids,edges,opposite,rule,fraction);
 return {surface,apply:(input,out,dim=3)=>native&&dim===3?native(input,out):apply(input,out,dim)};
}
