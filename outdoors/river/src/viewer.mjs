import {stage} from './stage.mjs';
import {setup,result,target,read,wrap,clamp,advance,crossings} from './control.mjs';
import {fitProfile,fromHash,recipes} from './preference.mjs';
const $=id=>document.getElementById(id);
const canvas=$('view'), audio=$('score'), seconds=setup.seconds;
const parameters={renderScale:1.6,angle:Math.PI*.34,tilt:.52,near:1.37,steerRate:1.1,settle:.45};
const hints={watch:'Drag to orbit. Pause to study a stroke.',study:'Drag for a closer look. Switch the light or save a frame.',play:'Move up and down or use the arrow keys. Pass through the gold rings.'};
function save(blob,name){
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
function begin(app){
 const state=app.state;
 const modes=Object.keys(hints);
 let running=!matchMedia('(prefers-reduced-motion: reduce)').matches, t=0, then=performance.now(),mode='watch',dirty=true,sound=false,pressed=new Set(),drag,aim=0,points=0,tried=0,finished=false;
 function resize(){
  const rect=canvas.getBoundingClientRect(),r=Math.min(devicePixelRatio,parameters.renderScale);
  app.resize(Math.max(1,Math.round(rect.width*r)),Math.max(1,Math.round(rect.height*r)));dirty=true;
 }
 new ResizeObserver(resize).observe(canvas);resize();
 function playback(active){
  running=active;then=performance.now();dirty=true;
  const label=active?'Pause':'Play';
  $('pause').setAttribute('aria-label',label);$('pause').querySelector('span').textContent=label;
  $('symbol').setAttribute('d',active?'M8 4v16M16 4v16':'M6 5L18 12L6 19Z');
  if(active&&sound){
   audio.currentTime=wrap(t)*seconds;
   audio.play().catch(()=>{sound=false;setAudio();$('hint').textContent='Audio is unavailable. Try the film link above.'});
  }else audio.pause();
 }
 function setAudio(){
  $('audio').setAttribute('aria-pressed',String(sound));$('audio').textContent=sound?'Sound on':'Sound off';
 }
 $('audio').onclick=()=>{sound=!sound;setAudio();playback(running||sound)};
 $('pause').onclick=()=>finished?choose('play'):playback(!running);
 $('seek').oninput=e=>{if(state.steering)return;t=Math.min(1-Number.EPSILON,Number(e.target.value)/seconds);dirty=true;if(sound)audio.currentTime=t*seconds};
 function cameraReset(){
  state.yaw=state.elevation=0;state.zoom=1;$('zoom').textContent='Close up';dirty=true;
 }
 $('zoom').onclick=()=>{state.zoom=state.zoom===1?parameters.near:1;$('zoom').textContent=state.zoom===1?'Close up':'Wider';dirty=true};
 $('reset').onclick=cameraReset;
 $('light').onchange=e=>{state.style=e.target.value;dirty=true};
 $('expand').hidden=!document.fullscreenEnabled;
 $('expand').onclick=async()=>{if(document.fullscreenElement)await document.exitFullscreen();else await $('stage').requestFullscreen()};
 $('still').onclick=()=>{app.draw(t);canvas.toBlob(b=>{if(b)save(b,'current-'+(t*seconds).toFixed(2)+'.png')})};
 function hud(){$('hud').textContent=points+' / '+setup.course.length+' rings   ·   '+Math.ceil(seconds*(1-t))+' s'}
 function choose(id){
  mode=id;finished=false;state.steering=id==='play';$('hud').hidden=!state.steering;$('result').hidden=true;
  $('hint').textContent=hints[id];$('seek').disabled=state.steering;
  $('editor').hidden=$('diagnostics').hidden=state.steering;
  for(const k of modes)$(k).setAttribute('aria-pressed',String(id===k));
  cameraReset();
  if(state.steering){
   points=tried=t=aim=state.height=state.lean=0;pressed.clear();hud();canvas.focus({preventScroll:true});playback(true);
  }
  if(id==='study'){state.style='print';playback(false)}
  else state.style='day';
  $('light').value=state.style;
  if(id==='watch')playback(true);
 }
 for(const m of modes)$(m).onclick=()=>choose(m);
 function steer(e){
  const r=canvas.getBoundingClientRect();
  const vertical=app.camera.position.z*Math.tan(app.camera.fov*Math.PI/360);
  aim=clamp((1-2*(e.clientY-r.top)/r.height)*vertical,-setup.halfHeight,setup.halfHeight)
 }
 canvas.onpointerdown=e=>{
  drag={x:e.clientX,y:e.clientY,a:state.yaw,b:state.elevation};canvas.setPointerCapture(e.pointerId);
  if(state.steering)steer(e)
 };
 canvas.onpointermove=e=>{
  if(state.steering){if(drag||e.pointerType==='mouse')steer(e);return}
  if(!drag)return;
  state.yaw=drag.a+(e.clientX-drag.x)/canvas.clientWidth*Math.PI;
  state.elevation=clamp(drag.b+(e.clientY-drag.y)/canvas.clientHeight*parameters.angle,-parameters.tilt,parameters.tilt);
  dirty=true;
 };
 canvas.onlostpointercapture=()=>drag=null;
 document.addEventListener('keydown',e=>{
  if(['INPUT','SELECT','TEXTAREA','BUTTON','A'].includes(e.target.tagName))return;
  if(e.key===' '){e.preventDefault();if(!e.repeat)$('pause').click()}
  if(['ArrowDown','ArrowUp','ArrowLeft','ArrowRight'].includes(e.key)){
   e.preventDefault();pressed.add(e.key);
   if(!state.steering){
    if(e.key==='ArrowDown'||e.key==='ArrowUp')state.elevation=clamp(state.elevation+(e.key==='ArrowUp'?.08:-.08),-parameters.tilt,parameters.tilt);
    else state.yaw+=e.key==='ArrowRight'?.09:-.09;
    dirty=true
   }
  }
 });
 document.addEventListener('keyup',e=>{pressed.delete(e.key);if(state.steering)aim=state.height});
 window.addEventListener('blur',()=>pressed.clear());
 document.addEventListener('visibilitychange',()=>{if(document.hidden)playback(false)});
 function drawCurve(fn){
  const n=setup.samplesPerKnot*setup.course.length;
  return Array.from({length:n+1},(_,i)=>(i?'L':'M')+(600*i/n).toFixed(2)+' '+(80-fn(i/n)*105).toFixed(2)).join(' ')
 }
 $('original').setAttribute('d',drawCurve(target));
 const best=result.weights;
 function controls(resetWeight=false){
  const k=Number($('rank').value);
  const chosen=k?result.log.find(r=>r.k===k).proposal:[[0,0]];
  state.weights=chosen.map(v=>[...v]);
  $('weight').disabled=k<3;
  if(resetWeight)$('weight').value=String(chosen[3]?.[1]||0);
  if(!resetWeight&&k>=3)state.weights[3][1]=Number($('weight').value);
  $('coefficient').textContent=k>=3?state.weights[3][1].toFixed(3):'Off';
  $('terms').textContent=String(k);
  const shown=t=>clamp(read(t,state.weights),-setup.halfHeight,setup.halfHeight);
  const n=result.selected.check.count;
  let rms=0;
  for(let i=0;i<n;i++){const a=(i+.5)/n;rms+=(shown(a)-target(a))**2/n}
  $('error').textContent=Math.sqrt(rms).toFixed(4);
  $('line').setAttribute('d',drawCurve(shown));
  $('report').textContent='The fit kept '+result.log.filter(r=>r.retained).length+' of '+result.log.length+' trials. Starting from level motion, it reduced RMS height error from '+result.start.check.rms.toFixed(4)+' to '+result.selected.check.rms.toFixed(4)+' scene units across '+n+' intermediate times. Try fewer terms or edit a weight. The displayed swim stays within the course bounds.';
  dirty=true
 }
 function amplitude(){
  state.amount=Number($('amplitude').value)/100;
  $('amount').textContent=$('amplitude').value+'%';dirty=true;
 }
 $('weight').oninput=()=>controls();$('rank').oninput=()=>controls(true);
 $('amplitude').oninput=amplitude;
 $('best').onclick=()=>{$('rank').value=String(best.length-1);controls(true)};
 $('save').onclick=()=>save(new Blob([JSON.stringify({version:1,seconds,weights:state.weights,amplitude:state.amount,style:state.style},null,2)],{type:'application/json'}),'swim-weights.json');
 function apply(data){
  const r=fitProfile(data);
  if(!r.pairs)throw Error('Choose at least one built-in pair. Custom pairs are available for offline scoring.');
  const [moving,river]=recipes[r.variant];
  $('amplitude').value=moving?'100':'0';amplitude();
  state.style=$('light').value=river?'day':'print';
  $('reviewStatus').textContent='Applied '+r.pairs+' pair'+(r.pairs===1?'':'s')+'. Motion weight '+r.weights[0]+', setting weight '+r.weights[1]+'. '+(moving?'Body wave':'Rigid body')+' on '+(river?'the river.':'paper.')+(r.conflicts.some(Boolean)?' Choices disagree. Ties keep the original setting.':'')+(r.ignored?' Skipped '+r.ignored+' custom or neutral pairs.':'');
 }
 function applyHash(){if(location.hash.startsWith('#review='))try{apply(fromHash(location.hash))}catch(e){$('reviewStatus').textContent=e.message}}
 $('load').onclick=()=>$('reviews').click();
 $('reviews').onchange=async e=>{try{const f=e.target.files[0];if(!f)return;apply(JSON.parse(await f.text()))}catch{$('reviewStatus').textContent='Load a review export with a choice for at least one built-in comparison.'}finally{e.target.value=''}};
 controls(true);amplitude();$('hint').textContent=hints.watch;applyHash();window.addEventListener('hashchange',applyHash);
 function frame(now){
  const dt=Math.max(0,(now-then)/1000);then=now;
  if(running){
   const prev=t;t+=dt/seconds;
   if(state.steering){
    t=Math.min(t,1);
    const old=state.height;
    const key=Number(pressed.has('ArrowUp'))-Number(pressed.has('ArrowDown'));
    if(key)aim=old+key*parameters.steerRate*Math.max(dt,.12);
    state.height=advance(old,aim,dt);
    state.lean=(state.height-old)/Math.max(.01,dt)*.21;
    for(const hit of crossings(prev,t,old,state.height)){points+=Number(hit.hit);tried++}
    hud();
    if(t>=1){
     finished=true;playback(false);const el=$('result');
     el.textContent=points+' of '+tried+' rings. ';const btn=document.createElement('button');btn.textContent='Swim again';btn.onclick=()=>choose('play');el.append(btn);el.hidden=false;
    }
   }else t=wrap(t);
   if(sound&&!audio.paused&&Math.abs(audio.currentTime-t*seconds)>.22)audio.currentTime=t*seconds;
  }
  if(running||dirty){
   dirty=false;app.draw(t);$('seek').value=String(t*seconds);$('time').textContent=(t*seconds).toFixed(1)+' / '+seconds+' s';
   $('cursor').setAttribute('transform','translate('+(t*600)+' 0)');
  }
  requestAnimationFrame(frame)
 }
 playback(running);requestAnimationFrame(frame);
}
try{begin(stage(canvas))}
catch(e){
 console.error(e);$('fallback').hidden=false;
 for(const id of ['view','controls','editor','diagnostics','expand','load'])$(id).hidden=true;
 document.querySelector('.rail').hidden=true;
 $('reviewStatus').textContent='Live 3D requires WebGL 2. You can play the film and compare the recorded cuts here.'
}
