// The reference is a local Blob and is never uploaded or persisted.
export function referenceVideo(canvas,options,report){
 const panel=canvas.parentElement,ctx=canvas.getContext('2d');
 let video=null,identity='',url='',stamp=0,job=null,last=0;
 function detach(){
   if(url)URL.revokeObjectURL(url);
   if(video){video.removeAttribute('src');video.load()}
   video=null;identity=url='';job=null;stamp++;panel.hidden=true;
 }
 function draw(){
   if(!video||!job||video.seeking||video.readyState<2)return;
   if(Math.abs(job.time-video.currentTime)>.5/job.fps){seek();return}
   const w=canvas.width,h=canvas.height;
   const scale=Math.min(w/video.videoWidth,h/video.videoHeight);
   const x=(w-video.videoWidth*scale)/2,y=(h-video.videoHeight*scale)/2;
   ctx.fillStyle='#071412';ctx.fillRect(0,0,w,h);
   ctx.drawImage(video,x,y,w-2*x,h-2*y);
   const {mark,part}=job;
   if(mark){
     const fields={fore:['carpus','toe','fore'],hind:['hock','end','hind'],head:['withers','nose'],back:['back','withers']};
     for(const p of fields[part]){
       if(mark[p+'_x']==null)continue;
       ctx.beginPath();ctx.arc(x+mark[p+'_x']*scale,y+mark[p+'_y']*scale,5,0,2*Math.PI);
       ctx.fillStyle='#fff';ctx.strokeStyle='#102118';ctx.lineWidth=2;ctx.fill();ctx.stroke();
     }
   }
   last=job.frame;
 }
 function seek(){
   if(!video||!job||!video.readyState||video.seeking)return;
   if(Math.abs(job.time-video.currentTime)<.5/job.fps){draw();return}
   video.currentTime=job.time;
 }
 async function attach(file,record){
   detach();
   if(!file)return;
   const id=stamp;
   if(!globalThis.crypto?.subtle)throw Error('File verification needs a local file, localhost or HTTPS.');
   if(file.size>options.maxFile)throw Error('This file is larger than the supported references.');
   const bytes=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());
   const hash=Array.from(new Uint8Array(bytes),n=>n.toString(16).padStart(2,'0')).join('');
   if(id!==stamp)return;
   if(hash!==record.sha256)throw Error('This file differs from the marked video. Check the recording and edition below.');
   identity=hash;url=URL.createObjectURL(file);
   video=document.createElement('video');video.muted=true;video.playsInline=true;video.preload='auto';
   video.onseeked=video.onloadeddata=()=>{if(id===stamp)draw()};
   video.onerror=()=>{if(id===stamp){detach();report('This browser could not decode the local video.')}};
   video.src=url;panel.hidden=false;
 }
 function render(study,frame,part){
   if(!video)return;
   if(identity!==study.c.sha256){detach();return}
   job={time:(frame+options.sampleOffset)/study.fps,fps:study.fps,part,frame,mark:study.c.marks.find(r=>r.frame===frame)};
   seek();
 }
 return {attach,render,detach,get current(){return last}};
}
