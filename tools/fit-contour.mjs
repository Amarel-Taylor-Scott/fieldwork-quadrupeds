// Rank settings before measuring the last interval. Distances are
// sagittal fractions of body length, angles are in degrees.
import {readFile,writeFile} from 'node:fs/promises';
import {localLibrary} from './local.mjs';
import {posture as cfg,profile,measured,trial,evaluate} from './measure-pair.mjs';
import {withTravel} from '../src/signals.mjs';
const lib=await localLibrary(),a=await lib.create(cfg.profile,{quality:'compact'});
const read=async name=>JSON.parse(await readFile(new URL('../studies/'+name+'.json',import.meta.url)));
const second=process.argv.includes('--refine');
const label=second?'refinement':'tuning';
const guide=await read('path'),params=Object.keys(cfg.gain),c=second?{...cfg.tune,...cfg.refinement}:cfg.tune;
const rows=await measured(['fit','review']);
if(guide.sha256!==profile.sha256||guide.frames[1]>=profile.check[0])throw Error('Incorrect input reference');
function* combinations(i=0,fields={}){
 if(i===params.length){yield {...fields};return}
 const key=params[i];
 for(const x of c[key])yield* combinations(i+1,{...fields,[key]:x});
}

function quality(gain){
 const hz=a.s.gait.trotHz,profileGuide={...guide,gain};
 let prev,velocity,jerk=0,peak=0,lower=0,chain=0;
 const n=Math.ceil(c.cycles*c.checkHz/hz);
 for(let j=0;j<=n;j++){
   const phase=trial.origin+j*hz/c.checkHz;
   const p=a.rig.sample(phase/hz,profile.action,{signal:withTravel({phase,energy:1,guide:profileGuide},trial)});
   const {foot,wrist}=p.links[cfg.leg];
   const current=[foot.clone(),wrist.clone()];
   if(prev){
     const speed=current.map((point,k)=>point.distanceTo(prev[k])*c.checkHz);
     peak=Math.max(peak,...speed);
     if(velocity)jerk=Math.max(jerk,...speed.map((v,k)=>Math.abs(v-velocity[k])));
     velocity=speed;
   }
   lower=Math.min(lower,p.support);
   chain=Math.max(chain,p.overlay.chainError,p.overlay.correction);
   prev=current;
 }
 const cost=c.speedCost*Math.max(0,peak-c.speedLimit)+c.verticalCost*Math.max(0,c.lowerLimit-lower)+
       c.changeCost*jerk;
 return {peak,jerk,lower,chain,cost};
}
const group=[];
for(const gain of combinations()){
 const {result}=evaluate(a,rows,{...guide,gain});
 const cost=Object.values(result).reduce((sum,x)=>sum+Object.entries(c.metricWeights)
    .reduce((score,[key,w])=>score+x.metrics[key].mae*w,0),0)/Object.keys(result).length;
 group.push({gain,cost});
}
group.sort((a,b)=>a.cost-b.cost);
const finalists=group.slice(0,c.shortlist);
for(const item of finalists){
 item.check=quality(item.gain);item.score=item.cost+item.check.cost;
}
finalists.sort((a,b)=>a.score-b.score);
const best=finalists.find(x=>x.check.chain<cfg.regression.tolerance);
if(!best||!Number.isFinite(best.score))throw Error('No accepted movement');
const selected={profile:cfg.profile,fit:guide.frames,rows:rows.length,count:group.length,finalists:finalists.length,...best};
if(process.argv.includes('--save'))await writeFile(new URL('../studies/'+label+'.json',import.meta.url),JSON.stringify(selected,null,2)+'\n',{flag:'wx'});
if(process.argv.includes('--verify')){
 const frozen=await read(label);
 if(JSON.stringify(frozen)!==JSON.stringify(selected))throw Error('Different chosen setting');
}
console.log(JSON.stringify({selected,...(process.argv.includes('--detail')?{group}:{})},null,2));
a.dispose();
