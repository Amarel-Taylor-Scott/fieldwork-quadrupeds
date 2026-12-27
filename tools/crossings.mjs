// Test selected triangles of each limb on the deformed surface. A single
// distance between digit centers cannot catch a bent wrist or a heel strike.
import {vec} from '../src/common.mjs';

const triple=()=>[vec(),vec(),vec()];
// Face normals, cross products of edge pairs and in-plane edge normals.
// The last group separates disjoint coplanar triangles. Tangency counts.
export function triangleTest(){
 const a=triple(),b=triple(),n=vec(),m=vec(),axis=vec();
 function edges(p,d){
   for(let i=0;i<3;i++)d[i].subVectors(p[(i+1)%3],p[i]);
 }
 return (left,right)=>{
   function separated(u){
     const l=left[0].dot(u),v=left[1].dot(u),w=left[2].dot(u);
     const r=right[0].dot(u),s=right[1].dot(u),t=right[2].dot(u);
     return Math.max(l,v,w)<Math.min(r,s,t)||Math.max(r,s,t)<Math.min(l,v,w);
   }
   edges(left,a);edges(right,b);
   n.crossVectors(a[0],a[1]);m.crossVectors(b[0],b[1]);
   if(!n.lengthSq()||!m.lengthSq())throw Error('Degenerate test triangle');
   if(separated(n)||separated(m))return false;
   for(const u of a)for(const v of b)if(separated(axis.crossVectors(u,v)))return false;
   for(const u of a)if(separated(axis.crossVectors(n,u)))return false;
   for(const v of b)if(separated(axis.crossVectors(m,v)))return false;
   return true;
 };
}

function disjoint(a,b){
 return a.x0>b.x1||a.x1<b.x0||a.y0>b.y1||a.y1<b.y0||a.z0>b.z1||a.z1<b.z0;
}

// Split once in rest space. Refit every node to the live surface on each
// sample. A leg is a set of faces with three matching primary limb drivers
// and at least one point belonging to the lower segment, wrist or foot.
export function limbPairs(surface,links,{proximal=false,within=false}={}){
 const {positions,indices,influences,triangles,drivers}=surface;
 const parts=drivers.map(name=>{
   const match=/^limb(\d)(\d)$/.exec(name);
   return match?{leg:Number(match[1]),segment:Number(match[2])}:null;
 });
 const groups=links.map(()=>[]);
 for(let i=0;i<triangles.length;i+=3){
   const a=triangles[i],b=triangles[i+1],c=triangles[i+2];
   const v=parts[indices[a*influences]],w=parts[indices[b*influences]],z=parts[indices[c*influences]];
   if(!v||v.leg!==w?.leg||v.leg!==z?.leg||!(proximal||v.segment||w.segment||z.segment))continue;
   groups[v.leg].push({face:i/3,a:a*3,b:b*3,c:c*3,count:1});
 }
 const nodes=[];
 function tree(rows){
   if(!rows.length)throw Error('No triangles for a lower leg');
   if(rows.length===1){nodes.push(rows[0]);return rows[0]}
   const min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];
   const center=(r,k)=>positions[r.a+k]+positions[r.b+k]+positions[r.c+k];
   for(const row of rows)for(let k=0;k<3;k++){
     const m=center(row,k);min[k]=Math.min(m,min[k]);max[k]=Math.max(m,max[k]);
   }
   const size=max.map((v,i)=>v-min[i]),k=size.indexOf(Math.max(...size));
   rows.sort((a,b)=>center(a,k)-center(b,k));
   const j=rows.length>>1;
   const parent={l:tree(rows.slice(0,j)),r:tree(rows.slice(j)),count:rows.length};
   nodes.push(parent);
   return parent;
 }
 const roots=groups.map(tree);
 function fit(p){
   for(const node of nodes){
     if(node.count===1){
       const {a,b,c}=node;
       node.x0=Math.min(p[a],p[b],p[c]);node.x1=Math.max(p[a],p[b],p[c]);
       node.y0=Math.min(p[a+1],p[b+1],p[c+1]);node.y1=Math.max(p[a+1],p[b+1],p[c+1]);
       node.z0=Math.min(p[a+2],p[b+2],p[c+2]);node.z1=Math.max(p[a+2],p[b+2],p[c+2]);
     }else{
       const {l,r}=node;
       node.x0=Math.min(l.x0,r.x0);node.x1=Math.max(l.x1,r.x1);
       node.y0=Math.min(l.y0,r.y0);node.y1=Math.max(l.y1,r.y1);
       node.z0=Math.min(l.z0,r.z0);node.z1=Math.max(l.z1,r.z1);
     }
   }
 }
 const left=triple(),right=triple(),test=triangleTest();
 function get(p,row,t){
   t[0].fromArray(p,row.a);t[1].fromArray(p,row.b);t[2].fromArray(p,row.c);
   return t;
 }
 function meet(u,v,p){
   if(disjoint(u,v))return null;
   if(u.count===1&&v.count===1){
     // Adjacent triangles already meet by construction. An inversion
     // of those cells is checked separately against transported normals.
     if(u.a===v.a||u.a===v.b||u.a===v.c||u.b===v.a||u.b===v.b||u.b===v.c||
        u.c===v.a||u.c===v.b||u.c===v.c)return null;
     return test(get(p,u,left),get(p,v,right))?[u.face,v.face]:null;
   }
   if(u.count>=v.count)return meet(u.l,v,p)??meet(u.r,v,p);
   return meet(u,v.l,p)??meet(u,v.r,p);
 }
 // A pair of faces in one limb has a unique lowest common ancestor.
 // Visit each pair of sibling subtrees once. Stop at the first witness.
 function single(node,p){
   if(node.count===1)return null;
   return meet(node.l,node.r,p)??single(node.l,p)??single(node.r,p);
 }
 function query(p){
   if(p.length!==positions.length)throw Error('Mismatched collision surface');
   fit(p);
   const hits=[];
   for(let i=0;i<roots.length;i++)for(let j=i+1;j<roots.length;j++){
     const pair=meet(roots[i],roots[j],p);
     if(pair)hits.push({legs:[i,j],faces:pair});
   }
   if(within)for(const [j,root] of roots.entries()){
     const pair=single(root,p);
     if(pair)hits.push({legs:[j,j],faces:pair});
   }
   return hits;
 }
 return {faces:groups.map(g=>g.length),query};
}
