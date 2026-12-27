import '../export/encode.mjs';
const link=document.querySelector('#save'),info=document.querySelector('#info');
window.bake().then(({report,bytes})=>{
 const file=Uint8Array.from(atob(bytes),c=>c.charCodeAt(0));
 if(file.length!==report.bytes)throw Error('Incomplete file');
 const url=URL.createObjectURL(new Blob([file],{type:'model/gltf-binary'}));
 link.href=url;link.hidden=false;
 info.textContent=report.meshes+' meshes · '+report.vertices.toLocaleString('en-US')+' vertices · '+(report.bytes/1000000).toFixed(2)+' MB. First and last pose checked.';
}).catch(()=>{info.textContent='This browser could not finish the model. Open the build notes below for the offline exporter.'});
