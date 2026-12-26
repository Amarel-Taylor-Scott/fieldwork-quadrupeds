import {signalAt} from './signals.mjs';
import {vec,TAU} from './common.mjs';

const degrees=(y,x)=>Math.atan2(y,x)*360/TAU;
const tip=link=>link.paw.digits[Math.floor(link.paw.digits.length/2)].tip;

// Direction cosines along the stripe. The common projection factor
// cancels when the two lengths are divided.
export function along(r,c){
 const at=k=>c.carry*(r[k+'_x']+r.slope*r[k+'_y']);
 const a=at('tail'),b=at('nose'),p=at('fore');
 const length=b-a;
 if(![p,length].every(Number.isFinite)||length<c.minBody||length>c.maxBody)throw Error('Uncertain projected body axis');
 return {position:(p-(a+b)/2)/length,length};
}

export function recorded(r,c){
 if(c.kind==='stripe')return {crossing:along(r,c).position};
 const h=c.carry,span=h*(r.nose_x-r.tail_x);
 if(!(span>0))throw Error('Check facing direction and head markers');
 if(c.kind==='travel'){
   const center=(r.nose_x+r.tail_x)/2,values={};
   for(const [key,x,y] of [['fore','front','liftFront'],['hind','hind','liftHind']]){
     if(r[key+'_x']==null)continue;
     values[x]=h*(r[key+'_x']-center)/span;
     values[y]=(c.floor+c.gradient*r[key+'_x']-r[key+'_y'])/span;
   }
   return values;
 }
 const data={muzzle:(r.nose_y-r.withers_y)/span};
 if(r.back_x!=null)data.back=degrees(r.withers_y-r.back_y,-h*(r.back_x-r.withers_x));
 if(r.hock_x!=null)data.hock=-h*(r.hock_x-r.tail_x)/span;
 if(r.hock_y!=null&&r.back_y!=null)data.hockHeight=(r.hock_y-r.back_y)/span;
 if(r.end_x!=null)data.rearAngle=degrees(h*(r.end_x-r.hock_x),r.end_y-r.hock_y);
 if(r.toe_x!=null){
   data.frontAngle=degrees(r.toe_y-r.carpus_y,h*(r.toe_x-r.carpus_x));
   data.reach=h*(r.toe_x-r.withers_x)/span;
   data.wristHeight=(r.carpus_y-r.withers_y)/span;
 }
 return data;
}

export function projected(p,s,c){
 const nose=vec(...s.neck.origin).add(vec(...s.nose.center)).applyMatrix4(p.drive.head);
 const tail=p.tail[0],span=tail.z-nose.z,front=p.links[0],hind=p.links[2];
 const f=tip(front),r=tip(hind),w=front.wrist,h=hind.wrist,e=hind.foot;
 if(c.kind==='travel'){
   const center=.5*(nose.z+tail.z);
   return {metrics:{front:(center-f.z)/span,hind:(center-r.z)/span,liftFront:f.y/span,liftHind:r.y/span},
    points:{fore:[f],hind:[r]}};
 }
 if(c.kind==='stripe'){
   const digits=front.paw.digits;
   const pad=digits[Math.floor(digits.length/2)].pad;
   const center=front.foot.clone().lerp(pad,c.padFraction);
   return {metrics:{crossing:((nose.z+tail.z)/2-center.z)/span},points:{fore:[center]}};
 }
 const back=vec(...c.back).applyMatrix4(p.drive[c.spine]),collar=vec(...c.withers).applyMatrix4(p.drive[c.neck]);
 return {metrics:{
   frontAngle:degrees(w.y-f.y,w.z-f.z),rearAngle:degrees(h.z-e.z,h.y-e.y),
   back:degrees(back.y-collar.y,back.z-collar.z),reach:(collar.z-f.z)/span,
   hock:(h.z-tail.z)/span,hockHeight:(back.y-h.y)/span,wristHeight:(collar.y-w.y)/span,muzzle:(collar.y-nose.y)/span},
   points:{fore:[w,f],hind:[h,e],extension:[h,tail],drop:[h,back],back:[back,collar],head:[collar,nose]}};
}

export function setup(data,clips,id,index=0){
 const sequence=data.sequences[id],c=data.sets[sequence.set];
 const targets=[sequence.baseline,sequence.variants[index]].map(spec=>{
   const clip=clips.find(v=>v.id===spec.clip);
   if(!clip||clip.take!==c.sha256||clip.species!==sequence.species)throw Error('Wrong recording for this chart');
   return {...spec,record:clip};
 });
 const {fps,start,frames}=targets[0].record;
 const end=start+frames.length-1;
 if(!targets.every(({record:r})=>r.start===start&&r.fps===fps&&r.frames.length===frames.length))
   throw Error('Mismatched frame ranges');
 const marks=new Map(c.marks.map(row=>[row.frame,recorded(row,c)]));
 function input(frame,column){
   if(!Number.isInteger(frame)||frame<start||frame>end)throw Error('Invalid frame');
   const item=targets[column],time=(frame-start)/fps,clip=item.record;
   const signal=signalAt(clip,time);
   return [time,clip.action,{signal,transfer:item.weight,guide:false}];
 }
 function sample(animal){
   const curves=[];
   for(let frame=start;frame<=end;frame++){
     const values=targets.map((target,i)=>projected(animal.rig.sample(...input(frame,i)),animal.s,c).metrics);
     curves.push({frame,values,observed:marks.get(frame)??{}});
   }
   const rows=sequence.metrics.map(key=>{
     const points=curves.filter(r=>r.frame>=c.start&&r.observed[key]!=null);
     if(!points.length)throw Error('No visible landmarks');
     const errors=targets.map((_,j)=>points.reduce((sum,r)=>sum+Math.abs(r.values[j][key]-r.observed[key]),0)/points.length);
     if(!errors.every(Number.isFinite))throw Error('Invalid comparison');
     return {key,count:points.length,errors};
   });
   return {curves,rows};
 }
 return {sequence,c,targets,start,end,fps,marks,input,sample};
}
