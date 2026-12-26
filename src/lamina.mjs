import {residual} from './projection.mjs';
import {vec,quat,lerp,ramp,clamp} from './common.mjs';

// Separate the caudal integument from the long-hair envelope. The taper
// and the coat grow from the same material coordinates, even on a curl.
function core(s,mesh,c){
 const {base,length,fullness,peak,rootWidth,tipWidth}=s.tail;
 const {vertices:n,positions:r}=mesh;
 const reference=r.slice(),radial=new Float32Array(r.length);
 const ratio=new Float32Array(n).fill(1),ids=[];
 if(length&&fullness){
   for(let i=0;i<n;i++){
     const k=3*i,z=r[k+2]-base[2],u=clamp(z/length);
     if(z<=c.start)continue;
     const v=Math.min(c.cap,u);
     const radius=lerp(rootWidth,tipWidth,v),brush=fullness*Math.sin(Math.PI*v**peak);
     const inset=ramp(c.start,c.end,z)*brush/(radius+brush)*c.fraction;
     if(!inset)continue;
     ratio[i]=1-inset;
     radial[k]=(r[k]-base[0])*inset;
     radial[k+1]=(r[k+1]-base[1])*inset;
     reference[k]-=radial[k];
     reference[k+1]-=radial[k+1];
     ids.push(i);
   }
 }
 return {reference,radial,ratio,ids:new Uint16Array(ids)};
}

// On a convex curve normals can meet before an inward offset reaches
// its nominal depth. Estimate that radius from normal divergence along
// each rest edge. This bound follows the point through motion.
function reach(mesh,graph,base,normals,skin,limit){
 const {vertices:n,thickness}=mesh;
 const {edges,index,ids}=graph;
 const {ratio,reference}=base;
 const factor=ratio.slice(),outer=vec(),d=vec(),tmp=vec();
 for(let k=0;k<edges.length;k+=2){
   const i=edges[k],j=edges[k+1];
   outer.fromArray(normals,i*3).sub(tmp.fromArray(normals,j*3));
   d.fromArray(reference,i*3).sub(tmp.fromArray(reference,j*3));
   const spread=outer.dot(d);
   if(spread<=0)continue;
   const radius=limit.curvature*d.lengthSq()/spread;
   for(const q of [i,j])factor[q]=Math.min(factor[q],radius/(skin+thickness[q]));
 }
 const work=factor.slice();
 for(let k=0;k<limit.smoothing;k++){
   for(let i=0;i<n;i++){
     let sum=0;
     for(let j=index[i];j<index[i+1];j++)sum+=factor[ids[j]];
     work[i]=Math.min(factor[i],lerp(factor[i],sum/(index[i+1]-index[i]),limit.neighbor));
   }
   factor.set(work);
 }
 return factor;
}

function signed(p,a,b,d,nx,ny,nz){
 const x=p[b]-p[a],y=p[b+1]-p[a+1],z=p[b+2]-p[a+2];
 const u=p[d]-p[a],v=p[d+1]-p[a+1],w=p[d+2]-p[a+2];
 return nx*(y*w-z*v)+ny*(z*u-x*w)+nz*(x*v-y*u);
}

export function lamina(s,mesh,graph,normal0,settings,input){
 const {skin:envelope,fat:under,inner:sheet,norm:n,rotation,goal}=input;
 const c=settings.structures.sections;
 const base=core(s,mesh,c.taper);
 const {reference,radial,ratio,ids:tails}=base;
 const {vertices:count,triangles:tri}=mesh;
 const factor=reach(mesh,graph,base,normal0,settings.material.tissue.skin,c);
 const skin=envelope.slice(),fat=under.slice(),inner=sheet.slice();
 const scale=factor.slice(),flag=new Uint8Array(count),spin=quat(),offset=vec();
 // Only the vertices in a long coat move inward. Keep the untapered
 // boundary fixed and measure area relative to the reduced circumference.
 const mobile=Float32Array.from(ratio,x=>x<1?1:0);
 const faces=[],areas=[];
 const incident=Array.from({length:count},()=>[]);
 for(let k=0;k<tri.length;k+=3){
   const i=tri[k],j=tri[k+1],h=tri[k+2];
   incident[i].push(k);incident[j].push(k);incident[h].push(k);
   if(mobile[i]||mobile[j]||mobile[h]){
     faces.push(i,j,h);
     areas.push(graph.area[k/3]*(ratio[i]+ratio[j]+ratio[h])/3);
   }
 }
 const adjust=residual({triangles:new Uint16Array(faces)},{area:new Float32Array(areas)},
     skin,n,mobile,settings.mechanics.projection);
 const queue=new Uint32Array(tri.length/3),seen=new Uint8Array(queue.length);
 const marked=new Uint16Array(count);
 const stats={};
 function fill(i){
   const end=3*i+3,k=scale[i];
   for(let j=end-3;j<end;j++){
     fat[j]=skin[j]+(under[j]-envelope[j])*k;
     inner[j]=skin[j]+(sheet[j]-envelope[j])*k;
   }
 }
 function step(){
   skin.set(envelope);
   for(const i of tails){
     const k=3*i;
     offset.fromArray(radial,k).applyQuaternion(spin.fromArray(rotation,i*4));
     skin[k]-=offset.x;skin[k+1]-=offset.y;skin[k+2]-=offset.z;
     const gain=1-ratio[i];
     for(let d=k;d<k+3;d++)skin[d]+=gain*(goal[d]-envelope[d]);
   }
   stats.taper=tails.length?adjust():0;
   scale.set(factor);
   for(let i=0;i<count;i++)fill(i);
   stats.reduced=0;
   let pending=tri.length/3;
   for(let pass=0;pass<c.passes;pass++){
     let found=0;
     for(let e=0;e<pending;e++){
       const k=pass?queue[e]:3*e;
       seen[k/3]=0;
       const a=3*tri[k],b=3*tri[k+1],d=3*tri[k+2];
       const x=n[a]+n[b]+n[d],y=n[a+1]+n[b+1]+n[d+1],z=n[a+2]+n[b+2]+n[d+2];
       const target=c.keep*signed(skin,a,b,d,x,y,z);
       if(signed(inner,a,b,d,x,y,z)>=target&&signed(fat,a,b,d,x,y,z)>=target)continue;
       for(let j=k;j<k+3;j++){
         const i=tri[j];
         if(!flag[i]){flag[i]=1;marked[found++]=i}
       }
     }
     stats.passes=pass+1;
     if(!found)break;
     stats.reduced+=found;
     pending=0;
     for(let j=0;j<found;j++){
       const i=marked[j];
       flag[i]=0;
       scale[i]*=c.reduce;
       fill(i);
       for(const k of incident[i]){
         if(!seen[k/3]){queue[pending++]=k;seen[k/3]=1}
       }
     }
   }
 }
 return {skin,fat,inner,step,factor,scale,ratio,reference,tails,stats};
}
