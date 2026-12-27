import {stage} from './stage.mjs';
const canvas=document.querySelector('canvas');
const app=stage(canvas);
window.view=app;
window.take=(name,t,w,h)=>{
 if(canvas.width!==w||canvas.height!==h)app.resize(w,h);
 app.state.variant=name;app.draw(t);
 return canvas.toDataURL('image/jpeg',.96).split(',')[1]
};
