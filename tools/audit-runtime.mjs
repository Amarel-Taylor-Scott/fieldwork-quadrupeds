// Run a single stream of poses through the compiled and JS solvers.
// The timer measures deformation only. The equality test checks all values.
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
const c=JSON.parse(await readFile(new URL('../config/audit.json',import.meta.url))).runtime;

const median=rows=>rows.slice().sort((a,b)=>a-b)[Math.floor(rows.length/2)];

export function compare(a,b,config=c){
 const durations={native:[],fallback:[]},mismatch={};
 const modes=config.sequence.flatMap(([name,count])=>Array(count).fill(name));
 if(config.steps!==modes.length||config.warm>=config.steps)throw Error('Check comparison coverage');
 let bytes=null,elements=0;
 for(const [i,mode] of modes.entries()){
   const pose=a.rig.sample(i/config.rate,mode);
   if(i===config.reset){a.reset();b.reset()}
   for(const x of (i%2?[a,b]:[b,a])){
     const start=performance.now();
     x.solver.step(pose);
     if(i>=config.warm)durations[x===a?'native':'fallback'].push(performance.now()-start);
   }
   if(i>=config.warm&&bytes==null)bytes=a.accel.bytes;
   for(const key of config.fields){
     const left=a.solver[key],right=b.solver[key];
     if(!left?.length||left.length!==right.length)throw Error('Unequal fields for '+key);
     elements+=left.length;
     for(let j=0;j<left.length;j++){
       if(!Number.isFinite(left[j]+right[j]))throw Error('Nonfinite deformation in '+key);
       if(left[j]!==right[j]){
         const row=mismatch[key]??={count:0,max:0,first:[i,j,left[j],right[j]]};
         row.count++;row.max=Math.max(row.max,Math.abs(left[j]-right[j]));
       }
     }
   }
 }
 const medianMs=Object.fromEntries(Object.entries(durations).map(([k,v])=>[k,median(v)]));
 const growth=a.accel.bytes-bytes;
 return {count:modes.length,elements,fields:config.fields.length,mismatch,bytes,growth,medianMs,
   passed:Object.keys(mismatch).length===0&&growth===0};
}

export async function audit(names=[]){
 const both=await Promise.all([localLibrary(),localLibrary(false)]);
 const result={};
 for(const name of names.length?names:Object.keys(both[0].settings.profiles)){
   const [a,b]=await Promise.all(both.map(lib=>lib.create(name,{quality:c.resolution})));
   try{
     if(!a.accel?.fn?.deformTime||b.accel)throw Error('Could not compare independent paths');
     result[name]=compare(a,b);
     console.error(name,result[name].passed,result[name].medianMs);
   }finally{a.dispose();b.dispose()}
 }
 return result;
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const result=await audit(process.argv.slice(2));
 console.log(JSON.stringify(result,null,2));
 if(!Object.values(result).every(r=>r.passed))process.exitCode=1;
}
