import {withTravel} from '../src/signals.mjs';
import {T,openLibrary} from '../src/index.mjs';
import {habitat} from '../src/habitat.mjs';
import {cameraRig} from '../src/camera.mjs';

const canvas=document.querySelector('canvas'),g=canvas.getContext('2d');
const ink='#eef4e8',peach='#ffb071',mint='#8bdebb',faint='#b1c2b8',muted='#668980',line='#2b4c46';
function fill(x,y,w,h,col){
 g.fillStyle=col;g.fillRect(x,y,w,h);
}
function type(text,x,y,size,col=ink,face='sans-serif',weight=400){
 g.fillStyle=col;g.font=weight+' '+size+'px '+face;g.fillText(text,x,y);
}
function point(x,y,r,col){
 g.fillStyle=col;g.beginPath();g.arc(x,y,r,0,2*Math.PI);g.fill();
}
function mark(x,y,a,b,col,width){
 g.strokeStyle=col;g.lineWidth=width;g.beginPath();g.moveTo(x,y);g.lineTo(a,b);g.stroke();
}
function region(x,y,w,h,fn){
 g.save();g.translate(x,y);g.beginPath();g.roundRect(0,0,w,h,13);g.clip();
 fn(w,h);g.restore();
}

window.setup=async({key,c,render:r,stats,variants,hind})=>{
 const lib=await openLibrary(),settings=lib.settings;
 const surface=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
 surface.setSize(752,423,false);surface.shadowMap.enabled=true;surface.shadowMap.type=T.PCFShadowMap;
 canvas.width=r.width;canvas.height=r.height;
 g.scale(canvas.width/1600,canvas.height/1060);
 const scene=new T.Scene(),cam=cameraRig(settings),set=habitat(scene,settings.display,settings.stage);
 cam.camera.aspect=752/423;cam.camera.updateProjectionMatrix();
 const animals=await Promise.all([0,1].map(()=>lib.create(key,{quality:r.detail})));
 animals.forEach(a=>scene.add(a.root));set.change(r.stage);
 const [start,end]=[c.fit[0],c.check[1]],segments=['fit','review','check'];
 const plot=segments.flatMap(name=>stats[name].scores);
 const curves=[[],[]];
 function model(j,f){
   animals.forEach((a,i)=>{a.root.visible=i===j});
   const {cycle,transfer,travel,guide}=variants[j];
   const a=animals[j],phase=1+(f-c.swingCenter)/cycle;
   const t=phase/a.s.gait.trotHz;
   const input={transfer,guide:false,signal:travel?withTravel({phase,energy:1,guide},travel):null};
   const p=f===start?a.poseAt(t,c.action,input):a.step(t,c.action,input);
   const recorded=plot.find(x=>x.frame===f)?.[variants[j].id];
   if(recorded&&Math.abs(hind?recorded.timePoint-phase:recorded.time-t)>1e-6)throw Error('The chart and animation clocks differ');
   cam.set(c.camera,true);
   const v=settings.stage.camera;
   cam.orbit((r.azimuth-v.angles[c.camera][0])/v.orbitGain,(r.elevation-v.angles[c.camera][1])/v.orbitGain);
   cam.scale(r.zoom);cam.update(a);set.update(a,cam.camera,cam.elevation);
   for(let pass=0;pass<2;pass++){
     surface.render(scene,cam.camera);surface.getContext().finish();
   }
   const link=p.links[c.leg],w=link.wrist,tip=hind?link.foot:link.paw.digits[Math.floor(link.paw.digits.length/2)].tip;
   const angle=Math.atan2(w.y-tip.y,w.z-tip.z)*180/Math.PI;
   if(recorded&&Math.abs(recorded.angle-angle)>1e-6)throw Error('The chart and pose disagree');
   curves[j].push({frame:f,angle});
   const screen=v=>{const n=v.clone().project(cam.camera);return [(n.x+1)*376,(1-n.y)*211.5]};
   return [screen(w),screen(tip)];
 }
 function pair(a,b,col){
   mark(...a,...b,'#0c2424',6);
   mark(...a,...b,col,3);
   for(const [x,y] of [a,b]){point(x,y,6,'#0d1e1e');point(x,y,4,col)}
 }
 function badge(name,tint){
   g.font='600 17px sans-serif';g.fillStyle='rgba(7,24,22,.91)';
   g.beginPath();g.roundRect(17,17,Math.ceil(g.measureText(name).width)+34,36,18);g.fill();
   type(name,34,41,17,tint,'sans-serif',600);
 }
 function analysis(f){
   const x=q=>68+(q-start)/(end-start)*647,y=a=>207-a*.75;
   fill(0,0,752,423,'#142f2d');
   type(hind?'Lower hind leg':'Wrist to toes',29,40,26,ink,'Georgia,serif');
   type('●  Observed',242,38,16,ink);
   type('–  '+variants[0].title,387,38,16,peach);type('–  '+variants[1].title,552,38,16,mint);
   for(const u of [0,90,180]){
     mark(68,y(u),716,y(u),line,1);
     type(u+'°',16,y(u)+5,14,faint,'monospace');
   }
   for(const k of segments.slice(1))mark(x(c[k][0]),68,x(c[k][0]),210,muted,1);
   curves.forEach((curve,j)=>{
     let prev=null;
     for(const p of curve){
       const v=[x(p.frame),y(p.angle)];
       if(prev)mark(...prev,...v,j?mint:peach,2.7);
       prev=v;
     }
   });
   for(const row of plot)if(row.observed.angle!==undefined)point(x(row.frame),y(row.observed.angle),4.5,ink);
   mark(x(f),65,x(f),211,'#fcfaf2',1.5);
   for(const [i,name] of ['Fit','Review','Check'].entries()){
     const [a,b]=c[segments[i]];
     type(name,x(.5*(a+b))-25,235,17,f>=a&&f<=b?ink:muted,'sans-serif',600);
   }
   mark(29,253,722,253,line,1);
   type('Last stride   /   Mean absolute error',29,280,18,ink,'sans-serif',600);
   type(variants[0].title,421,280,16,peach);type(variants[1].title,584,280,16,mint);
   const metrics=hind?[['bend','Lower leg angle'],['extension','Horizontal position'],['hockDrop','Hock height'],['tilt','Back angle']]:
     [['angle','Angle'],['reach','Forward reach'],['wristDrop','Wrist height'],['noseDrop','Muzzle drop']];
   for(const [i,[key,label]] of metrics.entries()){
     const item=stats.check.errors[key],y=304+24*i;
     const unit=v=>['angle','bend','tilt'].includes(key)?v.toFixed(1)+'°':(100*v).toFixed(1)+'%';
     type(label,29,y,18,ink);type(item.pairs+' marks',288,y,16,faint);
     type(unit(item[variants[0].id]),421,y,18,peach,'monospace');type(unit(item[variants[1].id]),584,y,18,mint,'monospace');
   }
   type('Distances use the projected length from nose to tail base.',29,404,15,faint);
 }
 window.shot=async([f,raw,marks])=>{
   const source=new Image();source.src='data:image/png;base64,'+raw;await source.decode();
   fill(0,0,1600,1060,'#0a1d1d');
   type('Fieldwork',36,62,43,ink,'Georgia,serif');
   type('RED FOX    /    TROT',282,57,20,peach,'monospace',600);
   g.textAlign='right';
   type('Source frame '+f+'    /    '+(f/c.fps).toFixed(2)+' s    /    ¼ speed',1563,55,19,faint,'monospace');
   g.textAlign='left';
   region(36,96,752,423,(w,h)=>{
     g.drawImage(source,0,0,w,h);
     if(marks){const [x,y,u,v]=marks;pair([x*w/c.width,y*h/c.height],[u*w/c.width,v*h/c.height],ink)}
     g.translate(0,352);badge('01    '+c.title+'   ·   '+c.creator,ink);
   });
   for(const j of [1,0]){
     const pts=model(j,f);
     region(812,j?96:541,752,423,()=>{
       g.drawImage(surface.domElement,0,0);pair(...pts,j?mint:peach);
       badge((j?'02    ':'03    ')+variants[j].title,j?mint:peach);
     });
   }
   region(36,541,752,423,()=>analysis(f));
   fill(36,995,1528,3,line);fill(36,995,1528*(f-start)/(end-start),3,mint);
   type('Three strides from one recording. Dots mark visible pairs. Only the first two strides inform the fit and timing.',36,1035,18,faint);
   type('LOCAL STUDY',1418,1035,17,peach,'monospace');
   return canvas.toDataURL();
 };
};
