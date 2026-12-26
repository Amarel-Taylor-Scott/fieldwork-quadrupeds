// Use from an ordinary page with <script type="module">. A library shares
// immutable assets. Each element owns its rig, clock, GPU context and views.
import {T,openLibrary} from '../src/index.mjs';
import {habitat} from '../src/habitat.mjs';
import {cameraRig} from '../src/camera.mjs';

let shared;
function library(){
 return shared??=openLibrary().catch(error=>{shared=null;throw error});
}
const bounded=(value,low,high,defaultValue)=>{
 const n=Number(value);
 return value!=null&&Number.isFinite(n)?Math.min(high,Math.max(low,n)):defaultValue;
};
const choose=(name,values,otherwise)=>values.includes(name)?name:otherwise;
const css=`
:host{display:block;position:relative;aspect-ratio:16/9;isolation:isolate;background:#19362f;color:linen;overflow:hidden}
canvas{display:block;position:absolute;inset:0;width:100%;height:100%}
output{display:grid;place-items:center;position:absolute;inset:0;padding:1em;font:1rem system-ui;text-align:center}
output:empty{display:none}
`;

export class AnimalStage extends HTMLElement {
 static observedAttributes=['species','quality','layer','action','view','coat','finish','rate','paused','stage','reveal','dissection','detail'];
 #ticket=0;#time=0;#previous=null;#reload=true;#visible=false;#next=0;#dirty=false;
 #layout;#visibility;#renderer;#world;#camera;#habitat;#library;#animal;#note;
 #width=0;#height=0;
 #motion=matchMedia('(prefers-reduced-motion: reduce)');
 constructor(){
   super();
   const root=this.attachShadow({mode:'open'}),style=document.createElement('style');
   this.#note=document.createElement('output');
   style.textContent=css;
   root.append(style,this.#note);
 }
 get currentTime(){return this.#time}
 set currentTime(t){
   if(!Number.isFinite(t)||t<0)throw new RangeError('Use seconds from zero');
   this.#time=t;this.#animal?.reset();this.#refresh();
 }
 get animal(){return this.#animal}
 get paused(){return this.hasAttribute('paused')||(!this.hasAttribute('playing')&&this.#motion.matches)}
 play(){this.setAttribute('playing','');this.removeAttribute('paused');this.#refresh()}
 pause(){this.removeAttribute('playing');this.setAttribute('paused','')}
 connectedCallback(){
   this.#layout=new ResizeObserver(this.#refresh);
   this.#layout.observe(this);
   this.#motion.addEventListener('change',this.#refresh);
   document.addEventListener('visibilitychange',this.#refresh);
   this.#visibility=new IntersectionObserver(([entry])=>{
     this.#visible=entry.isIntersecting;
     if(this.#visible&&(!this.#renderer||this.#reload))this.#load();
     this.#refresh();
   });
   this.#visibility.observe(this);
 }
 disconnectedCallback(){
   this.#ticket++;this.#cancel();this.#visible=false;
   this.#layout?.disconnect();this.#visibility?.disconnect();
   this.#motion.removeEventListener('change',this.#refresh);
   document.removeEventListener('visibilitychange',this.#refresh);
   this.#animal?.dispose();this.#animal=null;
   this.#habitat?.destroy();
   if(this.#renderer){
     this.#renderer.domElement.remove();this.#renderer.dispose();this.#renderer.forceContextLoss();
   }
   this.#renderer=this.#world=this.#camera=this.#habitat=null;
   this.#width=this.#height=0;
 }
 attributeChangedCallback(name,old,next){
   if(old===next)return;
   if(name==='species'||name==='quality'){
     this.#reload=true;
     if(this.#visible&&this.isConnected)this.#load();
   }else if(this.#visible&&this.isConnected)this.#refresh();
 }
 async #load(){
   const ticket=++this.#ticket;this.#reload=false;
   this.#note.textContent='Preparing the study…';
   try{
     const lib=this.#library=await library();
     if(ticket!==this.#ticket)return;
     const key=this.getAttribute('species')??'fox';
     const quality=this.getAttribute('quality')??'compact';
     const animal=await lib.create(key,{quality});
     if(ticket!==this.#ticket){animal.dispose();return}
     if(!this.#renderer){
       const cfg=lib.settings,view=this.#renderer=new T.WebGLRenderer({antialias:true});
       view.shadowMap.enabled=true;view.shadowMap.type=T.PCFShadowMap;
       this.#world=new T.Scene();
       this.#camera=cameraRig(cfg);
       this.#habitat=habitat(this.#world,cfg.display,cfg.stage);
       this.shadowRoot.prepend(view.domElement);
     }
     this.#animal?.dispose();
     this.#animal=animal;this.#world.add(animal.root);
     this.#renderer.domElement.setAttribute('aria-label',animal.s.label+' motion study');
     this.#note.textContent='';
     this.#refresh();
     this.dispatchEvent(new CustomEvent('animalready',{detail:{species:key,quality}}));
   }catch(error){
     if(ticket!==this.#ticket)return;
     this.#note.textContent=String(error.message);
     this.dispatchEvent(new CustomEvent('animalerror',{detail:error}));
   }
 }
 #cancel(){cancelAnimationFrame(this.#next);this.#next=0;this.#previous=null}
 #refresh=()=>{
   this.#cancel();this.#dirty=true;
   if(this.#visible&&this.#animal&&!document.hidden)this.#next=requestAnimationFrame(this.#tick);
 };
 #tick=now=>{
   const rig=this.#animal,cfg=this.#library.settings;
   const view=this.#renderer,kit=this.#camera,stage=this.#habitat;
   const w=this.clientWidth,h=this.clientHeight;
   if(!w||!h||!rig||!this.isConnected||document.hidden||!this.#visible)return;
   const attr=name=>this.getAttribute(name);
   if(w!==this.#width||h!==this.#height){
     view.setPixelRatio(Math.min(devicePixelRatio,cfg.stage.land.pixelRatio));
     view.setSize(w,h,false);kit.camera.aspect=w/h;kit.camera.updateProjectionMatrix();
     this.#width=w;this.#height=h;
   }
   const dt=this.#previous==null?0:Math.min((now-this.#previous)/1000,cfg.dynamics.clock.maxElapsed);
   this.#previous=now;
   if(!this.paused)this.#time+=dt*bounded(attr('rate'),0,4,1);
   const action=choose(attr('action'),cfg.dynamics.studies.map(v=>v.id),'trot');
   const layer=choose(attr('layer'),[...cfg.material.mesh.palette.map(x=>x.toLowerCase()),'pins','cut','organs'],'fur');
   if(this.#dirty){
     const preset=choose(attr('stage'),Object.keys(cfg.stage.presets),'studio');
     const style=Math.floor(bounded(attr('coat'),0,rig.s.styles.length-1,0));
     if(style!==rig.style)rig.coat(style);
     stage.change(preset);
     kit.set(choose(attr('view'),Object.keys(cfg.stage.camera.angles),'side'),true);
     rig.fur.texture(choose(attr('finish'),Object.keys(cfg.finish.coats),'field'));
     const hair=attr('detail');
     rig.passes.set(kit.camera,{down:hair!=='base'&&hair!=='guards',guards:hair!=='base'&&hair!=='down'});
     this.#dirty=false;
   }
   const dissection=choose(attr('dissection'),['deep','bundles','surface'],'surface');
   rig.step(this.#time,action,{dissection},false);
   kit.update(rig,0,true);
   const split=attr('reveal');
   const seam=Math.round(w*bounded(split,0,1,1));
   view.setScissorTest(split!=null);
   const draw=(name,start,end)=>{
     if(start===end)return;
     if(name!==rig.layer)rig.show(name);else rig.draw();
     if(split!=null)view.setScissor(start,0,end-start,h);
     stage.update(rig,kit.camera,kit.elevation);
     view.render(this.#world,kit.camera);
   };
   draw(layer,0,seam);draw('fur',seam,w);
   view.setScissorTest(false);
   this.dispatchEvent(new CustomEvent('animalframe',{detail:{time:this.#time,action,layer}}));
   if(!this.paused)this.#next=requestAnimationFrame(this.#tick);
 };
}
if(!customElements.get('fieldwork-animal'))customElements.define('fieldwork-animal',AnimalStage);
