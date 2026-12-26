// Surface orientation relative to transported normals, and the order of
// corresponding material points. These are local tests of the base cage.
import {readFile} from 'node:fs/promises';
import {localLibrary} from './local.mjs';
import {meshCheck} from './audit-story.mjs';

const c=JSON.parse(await readFile(new URL('../config/audit.json',import.meta.url)));
const args=process.argv.slice(2),lib=await localLibrary();
const list=args.filter(x=>!x.startsWith('--')),brief=args.includes('--quick');
const config=brief?{...c.tissue,modes:c.face.modes}:c.tissue;
const result={};
const stats=()=>({surfaces:0,triangles:0,reversed:0,badFrames:0,byDriver:{},min:Infinity,first:[]});
for(const id of list.length?list:Object.keys(lib.settings.profiles)){
 const actor=await lib.create(id,{quality:'compact'});
 const {solver,asset}=actor;
 const r=result[id]={skin:stats(),fat:stats(),inner:stats(),depth:[Infinity,Infinity],crossed:[0,0]};
 const steps=brief?1:config.steps;
 for(const mode of config.modes){
   actor.reset();
   for(let i=0;i<steps;i++){
     const t=(i+.5)/steps*config.duration;
     actor.step(t,mode,{},false);
     const tissue=solver;
     for(const name of ['skin','fat','inner']){
       meshCheck({asset,solver:{skin:tissue[name],graph:solver.graph,norm:solver.norm}},r[name],t);
     }
     for(let k=0;k<2;k++){
       const a=k?tissue.fat:tissue.skin,b=k?tissue.inner:tissue.fat,n=solver.norm;
       for(let j=0;j<n.length;j+=3){
         const width=(a[j]-b[j])*n[j]+(a[j+1]-b[j+1])*n[j+1]+(a[j+2]-b[j+2])*n[j+2];
         r.depth[k]=Math.min(r.depth[k],width);
         if(!(width>0))r.crossed[k]++;
       }
     }
   }
 }
 actor.dispose();
 r.passed=!(r.skin.reversed+r.fat.reversed+r.inner.reversed+r.crossed[0]+r.crossed[1]);
 console.error(id,...[r.skin,r.fat,r.inner].map(x=>x.reversed),r.crossed,...r.depth);
}
console.log(JSON.stringify(result,null,2));
if(!Object.values(result).every(x=>x.passed))process.exitCode=1;
