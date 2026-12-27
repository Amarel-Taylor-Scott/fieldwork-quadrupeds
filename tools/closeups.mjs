// Each public frame is rendered from the rig. The private plate accepts
// one local decoded video frame only after verification by tools.closeups.
import {encounter} from '../src/encounter.mjs';
import {session,windowAt} from '../src/headshot.mjs';
import {observation} from '../src/opening.mjs';
import {lerp,ramp} from '../src/common.mjs';

export async function study(lib,{width:w,height:h,detail,recipe,clean=false}){
 const s=lib.settings,c=recipe.labels,plate=recipe.comparison;
 const lab=await encounter(lib,{quality:detail,profile:recipe.profile});
 const out=document.createElement('canvas');
 out.width=w;out.height=h;
 const ink=out.getContext('2d',{alpha:false});
 const marks=new Map(Object.keys(s.blinks.events).map(key=>[key,observation(s,key)]));
 function paint(f,take,settings,x,y,width,height,opposite=false){
   if(lab.canvas.width!==width||lab.canvas.height!==height)lab.resize(width,height);
   const {angle,zoom,light,angleFromFront,above=0}=settings;
   const sign=session(s,take).calibration.side*(opposite?-1:1);
   const base=s.gaze.aim[angle].angle;
   const yaw=angle==='match'?0:sign*(angleFromFront??base)-base;
   const lighting={azimuth:sign*s.gaze.portrait.light.azimuth};
   lab.frame(f,{take,angle,zoom,light,yaw,pitch:above,lighting,rays:recipe.rays,finish:true});
   ink.drawImage(lab.canvas,x,y);
   return lab.animal.passes.stats.rays;
 }
 function text(label,x,y,size,font=c.textFace,color=c.color,bold=false){
   ink.fillStyle=color;
   ink.font=(bold?'bold ':'')+h*size+'px '+font;
   ink.fillText(label,x,y);
 }
 function credit(shot,take,seconds,left){
   const x=c.left*w;
   const speed=shot.scale===1?c.standard:c.slow;
   ink.save();
   const fade=shot.title?ramp(0,c.start,seconds)*ramp(0,c.end,left):1;
   ink.globalAlpha=fade;
   const grd=ink.createLinearGradient(0,h,0,shot.title?h/4:h*2/3);
   grd.addColorStop(0,c.gradient);grd.addColorStop(1,c.gradient+'00');
   ink.globalAlpha=fade*c.shade;
   ink.fillStyle=grd;ink.fillRect(0,0,w,h);
   ink.globalAlpha=fade;
   if(shot.title){
     const top=h*c.titleTop;
     text(recipe.byline,x,top,c.credit,c.textFace,c.accent,true);
     recipe.title.forEach((line,i)=>text(line,x,top+h*c.line*(i+1),c.title,c.titleFace));
     text(speed,x,c.base*h,c.small);
   }else{
     const caption=shot.caption??shot.captions?.[take];
     if(caption)text(caption,x,(c.base-c.baseline)*h,c.name,c.titleFace);
     text(speed,x,c.base*h,c.small,c.textFace,c.accent,true);
     ink.textAlign='right';text(c.brand,w-x,c.base*h,c.small,c.textFace,c.color,true);
   }
   ink.restore();
 }
 function frame({id,f,take,progress,seconds,left}){
   const shot=recipe.shots.find(r=>r.id===id);
   const opt={...shot,zoom:lerp(...shot.zoom,ramp(0,1,progress))};
   const width=shot.split?w/2:w;
   let rays=paint(f,take,opt,0,0,width,h);
   if(shot.split){
     rays+=paint(f,take,opt,width,0,width,h,true);
     ink.fillStyle=c.code;ink.fillRect(width-c.split*w/2,0,c.split*w,h);
   }
   if(!clean)credit(shot,take,seconds,left);
   if(shot.fade&&!clean){
     ink.save();ink.globalAlpha=1-ramp(0,c.end,left);
     ink.fillStyle=c.gradient;ink.fillRect(0,0,w,h);
     ink.restore();
   }
   return {rays,uri:out.toDataURL()};
 }
 async function pair({f,take,source}){
   const video=new Image();
   video.src='data:image/png;base64,'+source;
   await video.decode();
   const row=marks.get(take).point(f),width=w/2,bar=Math.round(h*plate.bar),height=h-2*bar;
   const patch=windowAt(s,take,width/height,plate.zoom);
   const scale=width/patch.width;
   ink.fillStyle=plate.ink;ink.fillRect(0,0,w,h);
   ink.save();ink.beginPath();ink.rect(0,bar,width,height);ink.clip();
   ink.translate(width/2,h/2);ink.scale(scale,scale);ink.translate(-patch.x,-patch.y);
   ink.drawImage(video,0,0);
   if(row.mark){
     for(const y of [row.mark.top,row.mark.bottom]){
       ink.fillStyle=row.state==='soft'?plate.soft:plate.clear;
       ink.lineWidth=h*plate.dot/scale;ink.strokeStyle=plate.ink;
       ink.beginPath();ink.arc(row.mark.x,y,h*plate.marker/scale,0,Math.PI*2);
       ink.fill();ink.stroke();
     }
   }
   ink.restore();
   const rays=paint(f,take,{angle:'match',light:'autumn',zoom:plate.zoom},width,bar,width,height);
   ink.fillStyle=plate.ink;ink.fillRect(width-c.split*w/2,0,c.split*w,h);
   const x=w*plate.inside,y=(bar+h*plate.size)/2;
   const data=s.blinks;
   const name=recipe.shots.find(entry=>entry.captions?.[take]||entry.caption&&entry.id==='one-blink'&&take==='turn');
   const title=name?.captions?.[take]??name?.caption??take;
   text(plate.reference+'  ·  '+data.credit+'  /  '+data.title,x,y,plate.size);
   text(plate.model+'  ·  '+title,width+x,y,plate.size);
   ink.textAlign='right';text(plate.label+'  '+f,w-x,y,c.credit,c.textFace,c.accent,true);
   ink.textAlign='left';
   const gap=row.observed===null?plate.without:row.observed+' px';
   text(plate.caption+'  ·  '+gap+'  /  '+row.state,x,h-bar+y,plate.size);
   text('Timing estimate  ·  '+row.predicted.fitted.toFixed(1)+' px',width+x,h-bar+y,plate.size);
   ink.textAlign='right';text(c.slow,w-x,h-bar+y,c.small,c.textFace,c.accent,true);
   ink.textAlign='left';
   return {rays,uri:out.toDataURL()};
 }
 return {frame,pair,dispose:lab.dispose};
}
