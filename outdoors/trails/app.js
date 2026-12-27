'use strict';
const kernel=geometry(settings), $=key=>document.getElementById(key);
const {frame,animation,units,geodesy:G}=settings;
const archive=kernel.parseGeoJSON(sampleData,'',true);
const state={items:archive, track:archive[0], unit:units[0], position:animation.start,
  speed:0, mode:'idle', zoom:1, cx:0,cy:0, lastTime:0, request:0, file:''};
const style={ink:'#102e2c',mist:'#fff9e9',mark:'#ac3722',mint:'#5cffe1',neutral:'#ced2ba',
  grid:'#ffffff30',label:'bold 11px monospace',caption:'13px Arial',pin:8,stub:4,outline:8,
  profile:2,halo:18,padding:10,tap:5,tick:6,plotPadding:8,precision:1};
const sheet=$('sheet'), plot=$('plot'), staticMap=document.createElement('canvas');
const text=(key,value)=>$(key).textContent=value;
const position=(x,y)=>[view.width/2+(x-state.cx)*view.scale,view.height/2+(state.cy-y)*view.scale];
const project=p=>position(p.x,p.y);
const asDistance=m=>(m/state.unit.distance).toFixed(G.digits)+' '+state.unit.name;
const asHeight=z=>Math.round(z/state.unit.height).toLocaleString('en-US')+' '+state.unit.elevation;
const coordinate=(v,pos,neg)=>Math.abs(v).toFixed(G.coordinates)+'°'+(v<0?neg:pos);
const view={};
function resize(canvas,width,height) {
  const dpr=Math.min(window.devicePixelRatio,frame.dpr);
  canvas.width=Math.round(width*dpr);canvas.height=Math.round(height*dpr);
  canvas.getContext('2d').scale(dpr,dpr);
}
function stroke(ctx,path,color,width,dashes=[]) {
  ctx.strokeStyle=color;ctx.lineWidth=width;ctx.setLineDash(dashes);
  ctx.lineJoin='round';ctx.lineCap='round';ctx.stroke(path);ctx.setLineDash([]);
}
function dot(ctx,x,y,r,fill){
  ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fillStyle=fill;ctx.fill();
}
function grid(ctx,w,h,spacing,dx,dy) {
  const lines=new Path2D();
  for(let x=dx%spacing;x<w;x+=spacing){lines.moveTo(x,0);lines.lineTo(x,h);}
  for(let y=dy%spacing;y<h;y+=spacing){lines.moveTo(0,y);lines.lineTo(w,y);}
  stroke(ctx,lines,style.grid,1);
}
function endpoint(ctx,p,label) {
  const [x,y]=project(p), r=style.stub;
  dot(ctx,x,y,r+2,style.ink);dot(ctx,x,y,r,style.mist);
  const dy=label==='A'?1:-1;
  ctx.fillStyle=style.ink;dot(ctx,x,y+dy*r*5,r*3,style.ink);
  ctx.textAlign='center';ctx.textBaseline='middle';ctx.font=style.label;
  ctx.fillStyle=style.mist;ctx.fillText(label,x,y+dy*r*5);
}
function drawBase() {
  const {width:w,height:h,scale,indices}=view;
  const t=state.track, ctx=staticMap.getContext('2d');
  ctx.fillStyle=style.ink;ctx.fillRect(0,0,w,h);
  const [west,south,east,north]=source.surface.extent;
  const [left,top]=position(west,north);
  const [right,bottom]=position(east,south);
  const phi=Math.atan(Math.sinh(state.cy/G.mercatorRadius));
  const pxPerMeter=scale/Math.cos(phi);
  const maximum=frame.scaleWidth/pxPerMeter;
  const scaleUnit=state.unit.scale.findLast(v=>v<=maximum) ??
    10**Math.floor(Math.log10(maximum));
  const width=scaleUnit*pxPerMeter;
  $('scale').style.width=width+'px';
  const converted=scaleUnit/state.unit.distance;
  text('scale',state.unit===units[0] && converted<1 ? Number(scaleUnit.toPrecision(2))+' m' :
    Number(converted.toPrecision(3))+' '+state.unit.name);
  const [ox,oy]=project(t.points[0]);
  grid(ctx,w,h,frame.gridPx,ox,oy);
  if(t.source && background.naturalWidth) ctx.drawImage(background,left,top,right-left,bottom-top);
  const route=new Path2D();
  for(const i of indices) route.lineTo(...project(t.points[i]));
  stroke(ctx,route,style.ink,style.outline);
  stroke(ctx,route,style.mist,style.stub,[style.tick,style.tick]);
  endpoint(ctx,t.points[0],'A');endpoint(ctx,t.points.at(-1),'B');
}
function refresh(resizeAll=false) {
  if(resizeAll){
    view.width=sheet.clientWidth;view.height=sheet.clientHeight;
    for(const canvas of [sheet,staticMap])resize(canvas,view.width,view.height);
    resize(plot,plot.clientWidth,plot.clientHeight);
  }
  const scale=state.zoom*kernel.fit(state.track,view.width,view.height);
  if (scale!==view.scale || state.track!==view.track){
    view.indices=kernel.optimize(state.track,scale).indices;
    view.track=state.track;view.scale=scale;
  }
  drawBase(); paint();
}
function paintProfile(q){
  const {points,lo,hi,total,hasZ}=state.track, ctx=plot.getContext('2d');
  const w=plot.clientWidth,h=plot.clientHeight,pad=style.plotPadding;
  const x=s=>s/total*w, y=z=>hi>lo?pad+(h-2*pad)*(hi-z)/(hi-lo):h/2;
  ctx.clearRect(0,0,w,h);
  const curve=new Path2D();
  if(hasZ) {
    points.forEach(p=>curve.lineTo(x(p.s),y(p.z)));
    stroke(ctx,curve,style.ink,style.profile);
    curve.lineTo(w,h);curve.lineTo(0,h);curve.closePath();
    const fill=ctx.createLinearGradient(0,0,0,h);
    fill.addColorStop(0,'#405e4b75');fill.addColorStop(1,'#64826714');
    ctx.fillStyle=fill;ctx.fill(curve);
    ctx.save();ctx.beginPath();ctx.rect(x(q.s),0,w,h);ctx.clip();
    ctx.fillStyle='#f8f4eaa0';ctx.fill(curve);ctx.restore();
  } else {
    ctx.fillStyle=style.ink;ctx.font=style.caption;ctx.textAlign='center';
    ctx.fillText('No complete elevation series',w/2,h/2);
  }
  ctx.fillStyle=style.mark;ctx.fillRect(x(q.s),0,1,h);
  if(hasZ){dot(ctx,x(q.s),y(q.z),style.tick,style.mist);dot(ctx,x(q.s),y(q.z),style.stub,style.mark);}
}
function paint(){
  const {position:f,track:t}=state, q=kernel.sample(t,f);
  const ctx=sheet.getContext('2d'), path=new Path2D();
  ctx.drawImage(staticMap,0,0,view.width,view.height);
  for(const i of view.indices){
    if(i>q.index)break;
    path.lineTo(...project(t.points[i]));
  }
  const [x,y]=project(q);
  path.lineTo(x,y);
  stroke(ctx,path,style.ink,style.outline);
  stroke(ctx,path,style.mint,style.stub);
  dot(ctx,x,y,style.halo,'#68ffe858');
  dot(ctx,x,y,style.pin+style.stub,style.ink);
  dot(ctx,x,y,style.pin,style.mist);dot(ctx,x,y,style.stub,style.mark);
  paintProfile(q);
  text('where',coordinate(q.lat,'N','S')+'  '+coordinate(q.lon,'E','W'));
  text('distance',asDistance(q.s)); text('remaining',asDistance(t.total-q.s)+' left');
  text('height',t.hasZ?asHeight(q.z):'Unavailable');
  text('percent',Math.round(f*100)+'%');$('bar').value=f;
  document.querySelector('#progress i').style.width=f*100+'%';
  text('play',state.mode==='running'?'Ⅱ  Pause':f>=1?'↻  Replay':'▶  Play');
}
function transition(action){
  state.mode=settings.modes[state.mode][action];
  cancelAnimationFrame(state.request);
  if(state.mode==='running'){
    if(state.position>=1)state.position=0;
    state.lastTime=performance.now();state.request=requestAnimationFrame(tick);
  }
  paint();
}
function tick(now){
  state.position=Math.min(1,state.position+Math.max(0,now-state.lastTime)*animation.speeds[state.speed]/(animation.duration*animation.ms));
  state.lastTime=now;
  if(state.position>=1) transition('end');
  else {paint();state.request=requestAnimationFrame(tick);}
}
function seek(f){state.position=kernel.clamp(f,0,1);transition('seek');}
function reset(){
  const t=state.track;
  state.cx=(t.minX+t.maxX)/2;state.cy=(t.minY+t.maxY)/2;state.zoom=1;
}
function labels(){
  const {track:t}=state;
  text('name',t.name);$('name').classList.toggle('long',t.name.length>13);
  text('region',t.source?'Grand Canyon National Park · AZ':'Local file · Route only');
  text('total',asDistance(t.total));
  const change=t.points.at(-1).z-t.points[0].z;
  text('change',t.hasZ&&change<0?'Net drop':t.hasZ&&change>0?'Net rise':'Net change');
  text('delta',t.hasZ?asHeight(Math.abs(change)):'Unknown');
  text('surface',t.source?'Terrain estimate':'File elevation');
  $('credit').hidden=!t.source;
  text('warning',t.source?'Historical map for study only. No live conditions.':'For study only. The grid has no terrain or trail conditions.');
  Array.from($('units').children).forEach((btn,i)=>btn.setAttribute('aria-pressed',units[i]===state.unit));
}
function select(){
  if($('lines').value==='reset'){load(archive);return;}
  state.track=state.items[Number($('lines').value)];
  reset();labels();refresh(true);seek(0);
}
function load(lines){
  state.items=lines;
  $('lines').replaceChildren(...lines.map((t,i)=>new Option((i+1)+'  /  '+t.name,i)));
  if(lines!==archive) $('lines').add(new Option('Grand Canyon samples','reset'));
  $('lines').value=0;select();
}
function zoom(ratio,x=view.width/2,y=view.height/2){
  const factor=kernel.clamp(state.zoom*ratio,1,frame.maxZoom)/state.zoom;
  state.cx+=(x-view.width/2)*(1-1/factor)/view.scale;
  state.cy-=(y-view.height/2)*(1-1/factor)/view.scale;
  state.zoom*=factor;refresh();
}
function nearest(x,y){
  const t=state.track;
  let best=Infinity, position=state.position;
  for(let i=1;i<t.points.length;i++){
    const a=t.points[i-1], b=t.points[i], [u,v]=project(a),[xx,yy]=project(b);
    const dx=xx-u,dy=yy-v;
    const f=kernel.clamp(((x-u)*dx+(y-v)*dy)/(dx*dx+dy*dy),0,1);
    const d=Math.hypot(x-u-f*dx,y-v-f*dy);
    if(d<best){best=d;position=(a.s+f*(b.s-a.s))/t.total;}
  }
  if(best<=style.halo)seek(position);
}
async function openFile(file){
  if(!file)return;
  state.file=file;
  try{
    const lines=kernel.parseFile(await file.text(),file.name);
    if(state.file===file){load(lines); text('message','');}
  }catch(error){
    if(state.file===file)text('message','Could not open this file. '+error.message);
  }
}
let drag=null;
sheet.onpointerdown=e=>{
  sheet.setPointerCapture(e.pointerId);drag={x:e.offsetX,y:e.offsetY,cx:state.cx,cy:state.cy,moved:false};
};
sheet.onpointermove=e=>{
  if(!drag)return;
  const dx=e.offsetX-drag.x,dy=e.offsetY-drag.y;
  if(!drag.moved && Math.hypot(dx,dy)<style.tap)return;
  drag.moved=true;state.cx=drag.cx-dx/view.scale;state.cy=drag.cy+dy/view.scale;refresh();
};
sheet.onpointerup=e=>{if(drag && !drag.moved)nearest(e.offsetX,e.offsetY);drag=null;};
sheet.onpointercancel=()=>{drag=null;};
sheet.onwheel=e=>{e.preventDefault();zoom(frame.zoom**-Math.sign(e.deltaY),e.offsetX,e.offsetY);};
sheet.onkeydown=e=>{if(e.key==='+'||e.key==='=')zoom(frame.zoom);if(e.key==='-')zoom(1/frame.zoom);};
plot.onpointerdown=e=>{plot.setPointerCapture(e.pointerId);seek(e.offsetX/plot.clientWidth);};
plot.onpointermove=e=>{if(plot.hasPointerCapture(e.pointerId)) seek(e.offsetX/plot.clientWidth);};
$('bar').oninput=e=>seek(Number(e.target.value));
$('play').onclick=()=>transition(state.mode==='running'?'pause':'play');
$('speed').onclick=()=>{
  state.speed=(state.speed+1)%animation.speeds.length;
  text('speed',animation.speeds[state.speed]+'×');
};
$('open').onclick=()=>$('file').click();
$('file').onchange=e=>{openFile(e.target.files[0]);e.target.value='';};
$('lines').onchange=select;
$('plus').onclick=()=>zoom(frame.zoom);$('minus').onclick=()=>zoom(1/frame.zoom);
$('fit').onclick=()=>{reset();refresh();};
$('nps').href=source.lines.catalog;$('usgs').href=source.surface.catalog;
for(const unit of units){
  const button=document.createElement('button');button.textContent=unit.name;
  button.onclick=()=>{state.unit=unit;labels();refresh();};$('units').appendChild(button);
}
document.ondragover=e=>e.preventDefault();
document.ondrop=e=>{e.preventDefault();openFile(e.dataTransfer.files[0]);};
if(location.hash==='#film')document.body.classList.add('movie');
load(archive);seek(animation.start);
new ResizeObserver(()=>refresh(true)).observe($('map'));
background.decode().then(()=>refresh(true));
