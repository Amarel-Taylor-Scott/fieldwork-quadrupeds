import {lerp,clamp} from './common.mjs';

// Integrate a linearly changing stride. A contact anchor evaluated at its
// own mid-stance stays fixed even as the animal accelerates.
export function travelAt(t,p){
 const u=clamp((t-p.start)/(p.end-p.start)),extent=p.end-p.start;
 return t*p.a+(p.b-p.a)*(extent*u*u/2+Math.max(0,t-p.end));
}
export function withTravel(s,p){
 const length=lerp(p.a,p.b,clamp((s.phase-p.start)/(p.end-p.start)));
 return Object.assign(s,{distance:travelAt(s.phase,p)-travelAt(p.origin,p),
   travel:p,step:length,speed:length*p.rate,duty:p.duty});
}

export function signalAt(clip,time){
 const v=clamp(time*clip.fps,0,clip.frames.length-1);
 const t=Math.abs(v-Math.round(v))<=Number.EPSILON*Math.max(1,v)?Math.round(v):v;
 const lower=Math.floor(t),upper=Math.ceil(t);
 const a=clip.frames[lower],b=clip.frames[upper];
 const q=t-lower;
 const s={};
 for(const key of ['walk','energy','speed','step','phase','duty','distance','pitch','neck','bob','spine']){
   s[key]=lerp(a[key]??0,b[key]??0,q);
 }
 if(clip.arrival!=null)s.arrival=clip.arrival;
 if(a.cycle!=null)s.cycle=lerp(a.cycle,b.cycle,q);
 if(a.clock!=null)s.clock=lerp(a.clock,b.clock,q);
 s.activity=a.activity;
 if(clip.support)s.support=clip.support.kind;
 if(clip.guide)s.guide=clip.guide;
 if(a.limbs)s.limbs=a.limbs.map((x,i)=>{
   const y=b.limbs[i],during=x.down===y.down;
   // At a boundary the open interval belongs to swing. Start from
   // toe-off or ease into landing without traversing a second stance.
   const progress=during?lerp(x.progress??0,y.progress??0,q):
     x.down?q===0?x.progress:lerp(0,y.progress??0,q):
           q===1?y.progress:lerp(x.progress??0,1,q);
   return {offset:lerp(x.offset,y.offset,q),height:lerp(x.height,y.height,q),
     down:during?x.down:(q===0?x.down:q===1&&y.down),progress,
     ...(x.pitch!=null?{pitch:lerp(x.pitch,y.pitch,q)}:{}),
     ...(x.bend!=null?{bend:lerp(x.bend,y.bend,q)}:{})};
 });
 return clip.travel?withTravel(s,clip.travel):s;
}
