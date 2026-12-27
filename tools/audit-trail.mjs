// Recompute errors from the same articulated points used in the viewer.
// Every reading uses its own camera scale. A missing mark never scores zero.
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {localLibrary} from './local.mjs';
import {setup,bearingParts,heightKey,toeKey} from '../src/score.mjs';
import {footprints,median,summarize} from '../src/prints.mjs';

const read=async name=>JSON.parse(await readFile(new URL('../'+name+'.json',import.meta.url)));
const phases=['early','transition','later'];
const range=(c,n)=>n<=c.fitEnd?'early':n<c.start?'transition':'later';
const mean=arr=>arr.reduce((a,b)=>a+b,0)/arr.length;
const pairs=rows=>Object.fromEntries(rows);
const roles=['fore','hind'];

export function score(rows){
 if(!rows.length||rows.some(r=>r.length!==2||!r.every(Number.isFinite)))throw Error('Invalid comparison');
 const results=rows[0].map((_,j)=>{
   const d=rows.map(r=>r[j]),e=d.map(Math.abs);
   return {meanAbsolute:mean(e),meanSigned:mean(d),peak:Math.max(...e)};
 });
 const closer=rows.filter(([a,b])=>Math.abs(b)<Math.abs(a)).length;
 const farther=rows.filter(([a,b])=>Math.abs(b)>Math.abs(a)).length;
 return {count:rows.length,closer,farther,tied:rows.length-closer-farther,results};
}
const errors=(r,key,scale)=>r.values.map(v=>(v[key]-r.observed[key])*scale);
function body(study,curves){
 const {c}=study;
 return pairs(phases.map(interval=>{
   const scores=pairs(Object.values(bearingParts).map(key=>{
     const unit=['headSlope','dorsal'].includes(key)?'degrees':'px';
     const data=curves.flatMap((r,i)=>range(c,r.frame)===interval&&r.observed[key]!=null?
        [errors(r,key,unit==='degrees'?1:c.marks[i].span)]:[]);
     return [key,{unit,...score(data)}];
   }));
   return [interval,scores];
 }));
}
function flight(study,curves){
 const {c}=study,groups=new Map();
 for(const [i,r] of curves.entries()){
   const mark=c.marks[i],phase=range(c,r.frame);
   if(mark.frame!==r.frame)throw Error('Broken swing index');
   for(const [j,part] of c.parts.entries()){
     const key=toeKey(part),rise=heightKey(part);
     if(r.observed[key]==null)continue;
     const previous=mark[part+'_previous'],next=mark[part+'_next'];
     if(!(previous<r.frame&&r.frame<next&&r.observed[rise]!=null))throw Error('Incomplete swing');
     const id=[part,previous,next].join('/');
     if(!groups.has(id))groups.set(id,{phase,leg:j,part,previous,next,forward:[],up:[]});
     const g=groups.get(id);
     if(g.phase!==phase)throw Error('A swing spans two evaluation windows');
     g.forward.push(errors(r,key,mark.span));
     g.up.push(errors(r,rise,mark.span));
   }
 }
 function summary(g){
   return {forward:score(g.flatMap(r=>r.forward)),up:score(g.flatMap(r=>r.up))};
 }
 const rows=[...groups.values()];
 const swings=rows.map(({phase,part,previous,next,...rest})=>({phase,part,previous,next,...summary([rest])}));
 const splits=pairs(phases.filter(k=>k!=='transition').map(k=>[k,pairs(roles.map((name,role)=>{
   const selected=rows.filter(r=>r.phase===k&&Math.floor(r.leg/2)===role);
   return [name,{swings:selected.length,...summary(selected)}];
 }))]));
 return {unit:'px',splits,swings};
}
function prints(study,curves){
 const groups=footprints(study,curves);
 return pairs(phases.map(interval=>{
   const g=groups.filter(r=>r.interval===interval);
   for(const r of g){
     const ref=study.c.pairs.find(p=>p.pair===r.pair);
     if(Math.abs(ref.pan-r.gaps[0])>1e-8||Math.abs(ref.lower-r.near[0])>1e-8)
       throw Error('Print medians changed');
   }
   return [interval,{unit:'px',ids:g.map(r=>r.pair),observed:median(g.map(r=>r.gaps[0])),
      observedAbsolute:median(g.map(r=>Math.abs(r.gaps[0]))),
      lowerAbsolute:median(g.map(r=>Math.abs(r.near[0]))),...summarize(g)}];
 }));
}
const closer=r=>r.results[1].meanAbsolute<r.results[0].meanAbsolute;

export async function checkTrail(){
 const [lib,data,{clips},cfg]=await Promise.all([localLibrary(),read('assets/landmarks'),read('assets/studies'),read('config/trail')]);
 const {take,swing,foreSight,passage}=cfg;
 const actor=await lib.create(take.profile,{quality:data.view.quality});
 const result={source:take.sha256,first:take.first,last:take.last,fitEnd:take.fitEnd,reviewStart:take.reviewStart};
 const walk=passage.clip,arc=swing.clip,trace=foreSight.clip,sighted=cfg.pawTrack.clip;
 try{
   for(const [id,evaluate] of Object.entries({trail:prints,flight,walk:body})){
     const seq=data.sequences[id];
     const map=result[id]={baseline:seq.baseline.clip,comparisons:{}};
     for(const [j,v] of seq.variants.entries()){
       const study=setup(data,clips,id,j);
       if(study.start!==take.first||study.end!==take.last||study.c.sha256!==take.sha256||
           study.c.fitEnd!==take.fitEnd||study.c.start!==take.reviewStart)throw Error('Study interval changed');
       map.comparisons[v.clip]=evaluate(study,study.sample(actor).curves);
     }
   }
 }finally{actor.dispose()}
 const supports=result.trail.comparisons[trace].later;
 const swings=result.flight.comparisons;
 const through=swings[walk].splits.later;
 const signals=result.walk.comparisons[sighted].later;
 const observed=swings[sighted].splits.later;
 // Relative checks describe this shot. Keep all other splits and all
 // per-swing errors in the output, including measurements that get worse.
 result.gates={
   pairs:result.trail.comparisons[trace].early.ids.length===cfg.paws.fitPairs&&supports.ids.length>0,
   contacts:['front','hind','gap','alternate'].every(k=>closer(supports[k])),
   prior:roles.every(k=>closer(swings[arc].splits.later[k].forward)),
   recovery:roles.every(k=>closer(through[k].forward)&&closer(through[k].up)),
   posture:Object.values(signals).every(closer),
   tracked:roles.every(k=>observed[k].forward.count===through[k].forward.count&&
            observed[k].forward.results[1].meanAbsolute<through[k].forward.results[1].meanAbsolute)
 };
 result.passed=Object.values(result.gates).every(Boolean);
 return result;
}

if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){
 const report=await checkTrail();
 console.log(JSON.stringify(report));
 if(!report.passed)process.exitCode=1;
}
