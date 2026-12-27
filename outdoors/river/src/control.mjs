// Normalized loop time and heights in model units. The course is an authored animation.
export const TAU=Math.PI*2;
export const setup=Object.freeze({
 seconds:16, cycles:21, amplitude:.75, halfHeight:.61,
 course:[-.05,.43,.52,-.24,-.52,-.26,.44,.36,-.36,-.43,.33,.12],
 crossing:.16, ring:.26, lead:3.15, spacing:1.52,
 playerRate:8, playerMax:1.75, samplesPerKnot:16,
 frequencies:[1,2,3,4,5,6], meshSize:2, captureSamples:12
});
export const wrap=x=>x-Math.floor(x);
export const clamp=(n,lo,hi)=>Math.max(lo,Math.min(hi,n));
const N=setup.course.length;
export function target(t){
 const x=wrap(t)*N, i=Math.floor(x), a=x-i;
 const v=offset=>setup.course[(i+offset+N)%N];
 const A=v(-1),B=v(0),C=v(1),D=v(2);
 return (B+.5*a*(C-A+a*(2*A-5*B+4*C-D+a*(3*(B-C)+D-A)))) ;
}
export function read(t,weights){
 return weights.reduce((h,[cos,sin],k)=>h+cos*Math.cos(k*t*TAU)+sin*Math.sin(k*t*TAU),0);
}
export function assess(weights,offset){
 let error=0,worst=0,maxHeight=0;
 const count=N*setup.samplesPerKnot;
 for(let i=0;i<count;i++){
   const t=(i+offset)/count,y=read(t,weights),e=Math.abs(target(t)-y);
   error+=e*e; worst=Math.max(worst,e); maxHeight=Math.max(maxHeight,Math.abs(y))
 }
 return {rms:Math.sqrt(error/count),worst,maxHeight,count};
}
export function train(){
 const count=N*setup.samplesPerKnot;
 let weights=[[0,0]], log=[];
 const assessBoth=w=>({fit:assess(w,0),check:assess(w,.5)});
 let previous=assessBoth(weights);
 const start=previous;
 for(const k of setup.frequencies){
  const proposal=Array.from({length:k+1},(_,h)=>{
    let cos=0,sin=0;
    for(let j=0;j<count;j++){
      const t=j/count, f=TAU*h*t, a=target(t)*(h?2:1)/count;
      cos+=a*Math.cos(f); sin+=a*Math.sin(f)
    }
    return [cos,sin];
  });
  const metrics=assessBoth(proposal);
  const retained=['fit','check'].every(s=>metrics[s].rms<previous[s].rms&&metrics[s].worst<=previous[s].worst&&metrics[s].maxHeight<=setup.halfHeight);
  if(retained){previous=metrics; weights=proposal}
  log.push({k,retained,metrics,proposal,active:weights.length-1})
 }
 return {start,log,weights,selected:previous};
}
export const result=train();
export function sample(t,weights,amount=1) {
 const a=t*TAU, pulse=(1-Math.cos(a))*.5, dash=pulse**4;
 const phase=a*setup.cycles-2.6*Math.sin(a)+.55*Math.sin(2*a);
 const y=clamp(read(t,weights),-setup.halfHeight,setup.halfHeight);
 const slope=weights.reduce((s,[c,d],k)=>s+TAU*k*(d*Math.cos(k*a)-c*Math.sin(k*a)),0)/setup.seconds;
 return {phase,y,slope,amplitude:amount*(setup.amplitude+dash*.48),bend:.18*Math.sin(3*a),yaw:.16*Math.sin(a)-.17-.09*dash,roll:.055*Math.sin(2*a),x:-.07-.16*Math.cos(a),dash};
}
export function advance(y,aim,dt){
 const diff=clamp(aim,-setup.halfHeight,setup.halfHeight)-y;
 return y+clamp(diff*(1-Math.exp(-setup.playerRate*dt)),-dt*setup.playerMax,dt*setup.playerMax);
}
export function gate(i,t){
 return {x:(i-t*N)*setup.spacing, y:setup.course[(i%N+N)%N]};
}
export function crossings(prev,now,y0,y1){
 const hits=[];
 if(now<=prev)return hits;
 for(let i=Math.floor(prev*N)+1;i<=Math.floor(now*N);i++){
  const value=y0+(y1-y0)*(i/N-prev)/(now-prev);
  const miss=Math.abs(gate(i,now).y-value);
  hits.push({i,value,miss,hit:miss<=setup.crossing})
 }
 return hits;
}
