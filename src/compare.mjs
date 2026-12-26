import {T,openLibrary} from './index.mjs';
import {habitat} from './habitat.mjs';
import {cameraRig} from './camera.mjs';
import {setup,projected} from './score.mjs';
import {inks,display,paint,save} from './chart.mjs';
import {referenceVideo} from './reference.mjs';

const id=key=>document.getElementById(key);
const say=text=>{id('loading').textContent=text;id('loading').hidden=!text};
const put=(key,text)=>{id(key).textContent=text};
const read=name=>fetch(new URL('../assets/'+name+'.json',import.meta.url)).then(r=>r.json());
const option=(key,title,value)=>id(key).add(new Option(title,value));
const query=new URLSearchParams(location.search);
function failure(e){
 console.error(e);
 say('The comparison could not load. Check WebGL 2 and open the complete Fieldwork HTML file.');
}

async function main(){
 const lib=await (window.fieldworkBundle?window.fieldworkBundle():openLibrary());
 const [data,{clips}]=await Promise.all([lib.landmarks??read('landmarks'),lib.studies??read('studies')]);
 const v=data.view,w=v.width,h=v.height,settings=lib.settings;
 const scene=new T.Scene(),cam=cameraRig(settings),stage=habitat(scene,settings.display,settings.stage);
 const gl=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
 gl.shadowMap.enabled=true;gl.shadowMap.type=T.PCFShadowMap;gl.setSize(w,h,false);
 cam.camera.aspect=w/h;cam.camera.updateProjectionMatrix();stage.change(v.stage);
 cam.set(v.pose,true);
 const cc=settings.stage.camera;
 cam.orbit((-Math.PI/2-cc.angles[v.pose][0])/cc.orbitGain,(v.tilt-cc.angles[v.pose][1])/cc.orbitGain);
 cam.scale(v.zoom);
 const panels=['before','after','clip'].map(name=>{
   const canvas=id(name);canvas.width=w;canvas.height=h;
   return canvas.getContext('2d');
 });
 const local=referenceVideo(id('clip'),v,say);
 let warm=false,study,curves,rows,animal,frame,key,map,tab=0,busy=false,playing=false,then=0;
 const input=id('scrub'),plot=id('chart');
 for(const name of ['red','reach','profile','crossing'])option('take',data.sequences[name].title,name);
 id('take').value=Object.hasOwn(data.sequences,query.get('take'))?query.get('take'):'red';
 id('speed').value=String(v.rate);
 function chart(){
   if(!study||busy)return;
   map=paint(plot,study,curves,key,data.metrics[key],frame);
   const marks=curves[frame-study.start];
   plot.setAttribute('aria-label',[...marks.values.map((r,j)=>study.targets[j].title+' '+display(data.metrics[key],r[key])),
    marks.observed[key]==null?'No visible mark':'Observed '+display(data.metrics[key],marks.observed[key])].join(', '));
 }
 function show(){
   if(!study||busy)return;
   const part=data.metrics[key].part;
   for(const j of [0,1]){
     const p=animal.poseAt(...study.input(frame,j));
     const {metrics,points}=projected(p,animal.s,study.c);
     if(Math.abs(metrics[key]-curves[frame-study.start].values[j][key])>v.heightLimit)
       throw Error('Plot and pose disagree');
     cam.update(animal,0,true);stage.update(animal,cam.camera,cam.elevation);
     if(!warm){
       gl.render(scene,cam.camera);
       gl.getContext().finish();
       warm=true;
     }
     gl.render(scene,cam.camera);
     const ctx=panels[j],flip=study.c.carry>0;
     ctx.save();
     if(flip){ctx.translate(w,0);ctx.scale(-1,1)}
     ctx.drawImage(gl.domElement,0,0);
     const items=points[part].map(point=>{
       const q=point.clone().project(cam.camera);
       return [(q.x+1)*w/2,(1-q.y)*h/2];
     });
     ctx.strokeStyle='#0e211c';ctx.fillStyle=inks[j];ctx.lineJoin=ctx.lineCap='round';
     function line(color,width){
       ctx.beginPath();ctx.moveTo(...items[0]);ctx.lineTo(...items.at(-1));
       ctx.lineWidth=width;ctx.strokeStyle=color;ctx.stroke();
     }
     if(items.length>1){line('#0e211c',8);line(inks[j],4)}
     ctx.lineWidth=2.5;ctx.strokeStyle='#0c201d';
     for(const q of items){
       ctx.beginPath();ctx.arc(...q,6,0,2*Math.PI);ctx.fill();ctx.stroke();
     }
     ctx.restore();
   }
   input.value=frame;put('clock','Frame '+frame);chart();local.render(study,frame,part);
 }
 function measure(name){
   key=name;id('axis').value=key;
   const metric=data.metrics[key];
   put('unit',metric.label+(metric.unit==='%'?', as a percentage of nose-to-tail-base length.':', in degrees.')+' Horizontal axis shows source frames.');
   for(const tr of id('metrics').children)tr.classList.toggle('active',tr.dataset.key===key);
   show();
 }
 function controls(){
   const {sequence,targets,c,start,end}=study;
   id('model').replaceChildren();
   for(const [i,item] of sequence.variants.entries())option('model',item.title,i);
   id('model').value=String(tab);id('model').hidden=sequence.variants.length===1;
   put('single',id('model').hidden?targets[1].title:'');
   put('interval',sequence.summary);
   for(const name of ['left','a0','early'])put(name,targets[0].title);
   for(const name of ['right','a1'])put(name,targets[1].title);
   put('note',targets[1].note);
   input.min=start;input.max=end;
   id('source').href=c.url;put('source',c.name+' ↗');
   put('summary','  ·  Frames '+start+'–'+end+'  ·  Side view');
   put('fingerprint',c.sha256);
   id('metrics').replaceChildren();id('axis').replaceChildren();
   for(const row of rows){
     const metric=data.metrics[row.key];
     option('axis',metric.title,row.key);
     const tr=id('metrics').insertRow();tr.dataset.key=row.key;
     const b=document.createElement('button');b.textContent=metric.title;b.onclick=()=>measure(row.key);
     tr.insertCell().append(b);
     tr.insertCell().textContent=row.count;
     row.errors.forEach((value,j)=>{
       const cell=tr.insertCell();
       cell.className=j?'after':'before';cell.textContent=display(metric,value);
     });
   }
 }
 function play(on){
   playing=on;then=0;
   id('symbol').setAttribute('d',on?'M5 4h5v16H5zM14 4h5v16h-5z':'M7 3v18l14-9z');
   id('play').setAttribute('aria-label',on?'Pause':'Play');
 }
 async function select(index=0,preserve=false){
   if(busy)return;
   play(false);busy=true;say('Preparing the two poses…');
   for(const name of ['take','view','reference','model','axis','scrub','play','next','prev','csv'])id(name).disabled=true;
   tab=index;
   const next=setup(data,clips,id('take').value,index);
   if(study?.c.sha256!==next.c.sha256)local.detach();
   if(!animal||animal.asset.id!==next.sequence.species){
     if(animal){scene.remove(animal.root);animal.dispose()}
     warm=false;
     animal=await lib.create(next.sequence.species,{quality:v.quality,layer:id('view').value});
     scene.add(animal.root);
   }
   const result=next.sample(animal);
   curves=result.curves;rows=result.rows;study=next;controls();
   if(!preserve)frame=study.sequence.at;
   say('');busy=false;
   for(const name of ['take','view','reference','model','axis','scrub','play','next','prev','csv'])id(name).disabled=false;
   measure(preserve?key:rows[0].key);
 }
 function seek(value){
   if(!study||busy||!Number.isFinite(value))return;
   play(false);frame=Math.max(study.start,Math.min(study.end,Math.round(value)));show();
 }
 function tick(time){
   if(playing&&!document.hidden&&!busy){
     const period=1000/study.fps/Number(id('speed').value);
     if(!then)then=time;
     if(time-then>=period){
       const count=Math.floor((time-then)/period);
       then+=count*period;
       frame=study.start+(frame-study.start+count)%(study.end-study.start+1);show();
     }
   }
   requestAnimationFrame(tick);
 }
 id('take').onchange=()=>select().catch(failure);
 id('view').onchange=e=>{animal.show(e.target.value);warm=false;show()};
 id('model').onchange=e=>select(+e.target.value,true).catch(failure);
 id('axis').onchange=e=>measure(e.target.value);
 id('play').onclick=()=>play(!playing);
 id('prev').onclick=()=>seek(frame-1);id('next').onclick=()=>seek(frame+1);
 input.oninput=e=>seek(+e.target.value);
 id('csv').onclick=()=>save(study,curves,data);
 id('reference').onchange=async e=>{
   play(false);say('');
   try{await local.attach(e.target.files[0],study.c);show()}
   catch(error){say(error.message)}
   e.target.value='';
 };
 id('detach').onclick=()=>{local.detach();say('')};
 plot.onpointerdown=e=>{plot.setPointerCapture(e.pointerId);seek(map(e))};
 plot.onpointermove=e=>{if(plot.hasPointerCapture(e.pointerId))seek(map(e))};
 window.addEventListener('keydown',e=>{
   if(e.defaultPrevented||e.ctrlKey||e.metaKey||e.altKey||busy||e.target.matches('input,select,button,summary,a'))return;
   if(e.code==='Space')play(!playing);
   else if(e.key==='ArrowLeft'||e.key==='ArrowRight')seek(frame+(e.key==='ArrowLeft'?-1:1));
   else return;
   e.preventDefault();
 });
 document.addEventListener('visibilitychange',()=>{then=0});
 new ResizeObserver(chart).observe(plot);
 await select();
 window.compare={select,seek,surface:gl.domElement,get ready(){return !busy},get frame(){return frame},get study(){return study},get local(){return local.current}};
 requestAnimationFrame(tick);
}
main().catch(failure);
