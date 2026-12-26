// Local capture helper. The animation, marks and optional video are the
// same canvases as in the interactive comparison. Never fetch any media.
window.plate=({config:c,video})=>{
 const canvas=document.createElement('canvas');
 canvas.width=c.width;canvas.height=c.height;
 const g=canvas.getContext('2d',{alpha:false});
 const {study,metric,quantity:key,series}=compare;
 const {start,end,targets,sequence}=study;
 const values=series.flatMap(row=>[row.observed[key],...row.values.map(v=>v[key])]).filter(Number.isFinite);
 const lo=Math.min(...values),hi=Math.max(...values);
 const score=compare.summary.find(k=>k.key===key);
 const number=(value,digits=c.digits)=>value==null?'—':(value*(metric.unit==='%'?100:1)).toFixed(digits)+metric.unit;
 const ref=video?['clip']:[];
 const panes=['before','after',...ref].map(k=>document.getElementById(k));
 const titles=targets.map(t=>t.title);
 if(video)titles.push(study.c.name);
 const maxWidth=1920,maxHeight=1080;
 const left=70,right=maxWidth-left,span=right-left;
 const n=panes.length,gap=22,box=(span-(n-1)*gap)/n;
 const height=box*panes[0].height/panes[0].width;
 const chartTop=video?692:818;
 const ticks=c.ticks;
 const x=f=>left+104+(f-start)/(end-start)*1136;
 const y=v=>925-(v-lo)/Math.max(c.minRange,hi-lo)*(925-chartTop);
 const cream=c.ink[2];
 const words=(s,x,y,font,fill,align='left',width=span)=>{
   g.fillStyle=fill;g.font=font;g.textAlign=align;g.fillText(s,x,y,width);
 };
 const label=(s,x,y,color=c.secondary,align='left',width=span)=>words(s,x,y,'600 21px system-ui',color,align,width);
 const line=(x0,y0,x1,y1,w,color)=>{
   g.strokeStyle=color;g.lineWidth=w;g.beginPath();g.moveTo(x0,y0);g.lineTo(x1,y1);g.stroke();
 };
 const dot=(x,y,r,color)=>{
   g.beginPath();g.arc(x,y,r,0,Math.PI*2);g.fillStyle=color;g.fill();
   g.strokeStyle=c.paper;g.lineWidth=2;g.stroke();
 };
 const card=(x,y,w,h,color)=>{
   g.fillStyle=color;g.beginPath();g.roundRect(x,y,w,h,c.radius);g.fill();
 };
 function draw(frame){
   if(frame!==compare.frame||(video&&compare.local!==frame))throw Error('Frames differ');
   const item=series[frame-start];
   const observed=item.observed[key];
   g.setTransform(c.width/maxWidth,0,0,c.height/maxHeight,0,0);
   const bg=g.createLinearGradient(0,0,0,maxHeight);
   bg.addColorStop(0,c.color.top);bg.addColorStop(1,c.color.bottom);
   g.fillStyle=bg;g.fillRect(0,0,maxWidth,maxHeight);
   g.lineJoin=g.lineCap='round';
   const layer=document.getElementById('view').selectedOptions[0].textContent;
   const lens=document.getElementById('lens').value==='follow'?'DETAIL':'SIDE';
   label('FIELDWORK    /    '+lens+'    /    '+layer.toUpperCase(),left,63,c.ink[0]);
   if(targets[1].legend)label(targets[1].legend,maxWidth/2,63,cream,'center',870);
   words(sequence.title,left,133,'58px Georgia,serif',cream);
   label('FRAME   '+String(frame).padStart(String(end).length,'0')+'    /    '+end,right,65,cream,'right');
   words(metric.title,right,132,'38px Georgia,serif',cream,'right');
   line(left,159,right,159,1.4,c.grid);
   panes.forEach((image,i)=>{
     const x=left+i*(box+gap),y=240;
     const value=i===2?observed:item.values[i][key];
     dot(x+8,y-37,8,c.ink[i]);
     words(titles[i],x+31,y-27,'600 27px system-ui',c.ink[i],'left',box*.63);
     words(number(value),x+box,y-27,'26px monospace',c.ink[i],'right',box*.31);
     g.save();card(x,y,box,height,c.paper);g.clip();
     g.drawImage(image,x,y,box,height);g.restore();
   });
   const titleY=video?635:791;
   label('RECORDED',left,titleY,cream);
   words(number(observed),left+152,titleY,'23px monospace',cream);
   words(metric.label+(metric.unit==='%'?' · % of body length':''),left+1240,titleY,
     '23px system-ui',c.secondary,'right',880);
   const cut=study.c.start;
   if(cut>start){
     g.fillStyle=c.tint;g.fillRect(x(cut),chartTop-10,x(end)-x(cut),935-chartTop);
   }
   for(let i=0;i<=ticks;i++){
     const value=lo+i/ticks*(hi-lo);
     if(video||i%2===0){
       line(x(start),y(value),x(end),y(value),1.3,c.grid);
       words(number(value,0),left+77,y(value)+6,'19px monospace',c.secondary,'right');
     }
     const k=Math.round(start+(end-start)*i/ticks);
     words(String(k),x(k),964,'19px monospace',c.secondary,'center');
   }
   for(const j of [0,1]){
     g.beginPath();g.lineWidth=4;g.strokeStyle=c.ink[j];
     for(const r of series)g.lineTo(x(r.frame),y(r.values[j][key]));
     g.stroke();
   }
   line(x(frame),chartTop-9,x(frame),937,2,cream);
   for(const r of series)if(r.observed[key]!=null)dot(x(r.frame),y(r.observed[key]),5.6,cream);
   for(const j of [0,1])dot(x(frame),y(item.values[j][key]),8,c.ink[j]);
   const top=video?608:767;
   card(1370,top,right-1370,975-top,c.tint);
   const title=video?'Mean absolute error':'Absolute error · mean';
   words(title,1404,top+46,'30px Georgia,serif',cream);
   label(sequence.summary+'   /   '+score.count+' marks',1404,top+83);
   score.errors.forEach((e,i)=>{
     const y=video?top+172+i*74:top+131+i*44;
     words(targets[i].title,1404,y,'22px system-ui',c.ink[i],'left',238);
     words(number(e),right-33,y,'600 26px monospace',c.ink[i],'right',159);
   });
   if(video)words('One point per visible observation',1404,top+322,'21px system-ui',c.secondary);
   line(left,996,right,996,1.5,c.grid);
   const note=video?'Local comparison   /   '+study.c.name:'Source measurements   /   '+study.c.name;
   words(note,left,1042,'21px system-ui',c.secondary,'left',840);
   words('Side projection     ·     Blank values indicate missing observations',right,1042,'21px system-ui',c.secondary,'right',913);
 }
 window.saveFrame=async frame=>{
   draw(frame);
   const blob=await new Promise(done=>canvas.toBlob(done,'image/png'));
   if(!blob)throw Error('No plate');
   const a=document.createElement('a');
   const url=URL.createObjectURL(blob);
   a.href=url;a.download='comparison.png';a.click();
   return url;
 };
 return [start,end];
};
