import './animal-stage.mjs';
const get=id=>document.getElementById(id);
const viewer=document.querySelector('fieldwork-animal');
const layer=get('layer'),toggle=get('play'),range=get('reveal');
const pauseLabel=()=>{toggle.textContent=viewer.paused?'Play':'Pause'};
viewer.addEventListener('animalready',()=>{
 const {settings}=viewer.animal;
 const selected=get('species');
 if(!selected.options.length){
   for(const [id,s] of Object.entries(settings.profiles))selected.add(new Option(s.label,id));
   selected.value=viewer.getAttribute('species');
   for(const {id,name} of settings.dynamics.studies)get('action').add(new Option(name,id));
   get('action').value=viewer.getAttribute('action');
 }
 toggle.disabled=false;pauseLabel();
});
for(const id of ['species','view','action','rate']){
 get(id).addEventListener('change',()=>viewer.setAttribute(id,get(id).value));
}
layer.addEventListener('change',()=>{
 const bundles=['bundles','deep'].includes(layer.value);
 viewer.setAttribute('layer',bundles?'muscle':layer.value);
 viewer.setAttribute('dissection',bundles?layer.value:'surface');
 get('tissue').textContent=layer.selectedOptions[0].textContent;
});
toggle.addEventListener('click',()=>{
 if(viewer.paused)viewer.play();else viewer.pause();
 pauseLabel();
});
range.addEventListener('input',()=>{
 viewer.setAttribute('reveal',range.valueAsNumber/Number(range.max));
 get('viewport').style.setProperty('--cut',range.value+'%');
});
