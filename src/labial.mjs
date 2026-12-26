import {T,vec,lerp,clamp,ramp,X,Y,Z,color,SIDES} from './common.mjs';
import {chart,grid} from './surface.mjs';
import {muzzleLine} from './jaw.mjs';

// Each strip of mucosa spans the same live triangles as the whisker pads.
// The convex borders catch light. The dark crease widens over the jaw.
export function lips(parent,s,asset,d){
 const o=vec(...s.neck.origin),m=s.mouth,n=s.nose,l=d.lip;
 const start=n.center[2]*l.muzzle,end=m.end[1];
 const front=chart(asset,o,X,Y,vec(0,0,-1),Math.abs(n.center[2]));
 const local=vec(),dark=color(l.tone);
 const sides=[],strips=[];
 for(const side of SIDES){
   const axis=X.clone().multiplyScalar(side);
   const map=chart(asset,o,Z,Y,axis,Math.abs(n.center[2]));
   const band=[];
   // Locate the change of chart from front to side on the upper lip.
   for(let i=0;i<=d.mouthSteps;i++){
     const f=i/d.mouthSteps,z=lerp(start,end,f),y=muzzleLine(s,l,f);
     const shift=(d.variants[asset.id]?.parting??0)*s.skull[1]*(1-f)**2;
     const site=map(z,y-shift,false);
     if(site?.depth>0)band.push({site,y:y-shift,z,f});
   }
   if(band.length<d.mouthSteps/2)throw Error('Mouth does not intersect the muzzle');
   const transition=band[0].site.at(asset.positions).sub(o),bridge=[];
   for(let i=0;i<d.tubeSteps;i++){
     const a=i/d.tubeSteps,x=transition.x*a;
     const y=transition.y+n.radii[1]*(l.rise*(1-a)**2-l.arc*Math.sin(Math.PI*a)*l.tilt);
     const site=front(x,y,false);
     if(site)bridge.push({x,site,y,z:site.at(asset.positions).z-o.z,f:0});
   }
   const rows=bridge.concat(band);
   for(const [index,row] of rows.entries()){
     const {x,f,y,z,site}=row;
     const h=s.skull[1]*l.border*(l.blend+l.side*Math.sin(Math.PI*f))*
       ramp(1,l.transition,f);
     const find=delta=>(x!=null?front(x,y+delta,false):map(z,y+delta,false))??site;
     row.high=find(h);
     row.low=find(-h);
     row.fade=ramp(1,l.transition,f);
     row.normal=axis.clone().lerp(Z.clone().negate(),ramp(l.setback,0,index/rows.length)).addScaledVector(Y,-l.middle).normalize();
     row.highPoint=vec();row.lowPoint=vec();row.point=vec();
   }
   const edge=grid(parent,'Vermilion border '+side,rows.length-1,l.steps,
     new T.MeshStandardMaterial({vertexColors:true,side:T.DoubleSide,roughness:l.blend}));
   const high=color(l.upper),low=color(l.lower),pigment=color(0);
   sides.push({band,bridge,rows,map});
   strips.push({rows,edge,high,low,pigment});
 }
 function draw(positions,inverse,state){
   for(const {rows,edge,high,low,pigment} of strips){
     for(const row of rows){
       row.site.at(positions,row.point).applyMatrix4(inverse);
       row.high.at(positions,row.highPoint).applyMatrix4(inverse);
       row.low.at(positions,row.lowPoint).applyMatrix4(inverse);
     }
     edge.mutate((u,v,i)=>{
       const a=v*2-1,b=Math.abs(a),row=rows[Math.round(u*(rows.length-1))];
       const width=l.gap+state.jaw*l.pad*row.fade;
       const roll=Math.sin(Math.PI*clamp((b-width)/(1-width)));
       const lobe=a>0?1:l.fall;
       const rise=row.fade*(d.offset*l.side+m.depth*(lobe*roll+l.blend))-
                  m.depth*l.tuft*ramp(l.blend,1,b);
       local.copy(row.point).lerp(a>0?row.highPoint:row.lowPoint,b);
       local.addScaledVector(row.normal,rise).toArray(edge.pos,3*i);
       pigment.copy(dark).lerp(a>0?high:low,ramp(width,width+l.arch,b)).toArray(edge.color,3*i);
     });
   }
 }
 return {draw,sides,front};
}
