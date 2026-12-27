// The two controlled switches are measured on the render recipe, never inferred from filenames outside this set.
export const recipes={river:[1,1],simple:[0,0],rigid:[0,1],flat:[1,0]};
export const contrasts=['simple','rigid','flat'];
export const example={version:1,reviews:contrasts.map((id,i)=>({
 id,left:'river.mp4',right:id+'.mp4',pull:'left',push:'right',
 reasons:[['motion','depth'],['motion'],['lighting','depth']][i],
 notes:['For a river sequence, look for connected body motion and parallax.','A rigid body slides even when its surroundings move.','The plain background isolates the fins but loses the sense of place.'][i],time:8
}))};
export function fromHash(hash){
 const tokens=decodeURIComponent(hash.replace(/^#review=/,'')).split(',');
 return {version:1,reviews:tokens.map(token=>{
  const [id,pull]=token.split(':');
  return {id,left:'river.mp4',right:id+'.mp4',pull,push:pull==='left'?'right':'left'}
 })};
}
export function validate(data){
 if(!data||data.version!==1||!Array.isArray(data.reviews))throw Error('Use a version 1 review export.');
 const ids=new Set();
 for(const row of data.reviews){
  if(!row||typeof row.id!=='string'||ids.has(row.id))throw Error('Each pair needs one unique ID.');
  ids.add(row.id);
  if(contrasts.includes(row.id)){
   if(row.left!=='river.mp4'||row.right!==row.id+'.mp4')throw Error('A named comparison must use its original clips.');
  }else if(!/^custom-[a-zA-Z0-9_-]+$/.test(row.id))throw Error('Unknown comparison.');
  if(!((row.pull===null&&row.push===null)||(row.pull==='left'&&row.push==='right')||(row.pull==='right'&&row.push==='left')))throw Error('Choose opposite sides or leave both neutral.');
 }
 return data.reviews;
}
export function fitProfile(data){
 const rows=validate(data).filter(r=>r.pull&&contrasts.includes(r.id));
 const vote=rows.map(r=>recipes.river.map((x,i)=>(x-recipes[r.id][i])*(r.pull==='left'?1:-1)));
 const weights=recipes.river.map((_,i)=>vote.reduce((w,v)=>w+v[i],0));
 // Neutral axes retain the full scene. An explicit negative preference disables that axis.
 const bits=weights.map(w=>Number(w>=0));
 const variant=Object.keys(recipes).find(k=>recipes[k].every((value,i)=>bits[i]===value));
 return {variant,weights,pairs:rows.length,ignored:data.reviews.length-rows.length,
   conflicts:weights.map((w,i)=>vote.some(v=>v[i]>0)&&vote.some(v=>v[i]<0))}
}
