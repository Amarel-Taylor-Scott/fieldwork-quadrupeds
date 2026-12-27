// Audit the same projections and matched camera controls used in the comparison.
import {readFile} from 'node:fs/promises';
import {localLibrary} from './local.mjs';
import {comparisonCamera,orientCamera,planDetail,aimDetail} from '../src/detail.mjs';
import {projected,setup} from '../src/score.mjs';
import {register} from '../src/registration.mjs';

const read=async name=>JSON.parse(await readFile(new URL('../assets/'+name+'.json',import.meta.url)));
const [lib,data,{clips}]=await Promise.all([localLibrary(),read('landmarks'),read('studies')]);
const v=data.view,cam=comparisonCamera(lib.settings,v),camera=cam.camera;
const actors=new Map(),cases=[];
const safety=data.registration.ring+data.registration.weight;
const minDistance=point=>{
 const q=point.clone().project(camera);
 if(!Number.isFinite(q.x+q.y+q.z)||Math.abs(q.z)>=1)throw Error('Unprojectable point');
 return Math.min((1-Math.abs(q.x))*v.width,(1-Math.abs(q.y))*v.height)/2;
};

try{
 for(const [id,sequence] of Object.entries(data.sequences)){
   const key=sequence.species;
   if(!actors.has(key))actors.set(key,await lib.create(key,{quality:v.quality}));
   const animal=actors.get(key);
   for(const [i,variant] of sequence.variants.entries()){
     const study=setup(data,clips,id,i);
     orientCamera(cam,lib.settings,v,study.c);
     const records=new Map(study.c.marks.map(m=>[m.frame,m]));
     animal.poseAt(...study.input(study.start,0));
     cam.update(animal,0,true);
     const parts=new Set(sequence.metrics.map(k=>data.metrics[k].part));
     for(const part of parts){
       const metrics=sequence.metrics.filter(k=>data.metrics[k].part===part);
       const track=planDetail(animal,study,part,camera,v);
       let full=Infinity,detail=Infinity,rings=0,centers=0,paired=0;
       const w=track[0].width,videoWidth=track[0].source?.width;
       if(!(w>0&&videoWidth>0))throw Error('Empty lens in '+id+' '+part);
       for(const [n,r] of track.entries()){
         const f=study.start+n;
         if(r.width!==w||r.source?.width!==videoWidth||!Number.isFinite(r.source.x+r.source.y))
           throw Error('Lens scale changed or missing video plan');
         const mark=records.get(f),observed=study.marks.get(f);
         const count=metrics.filter(k=>observed?.[k]!=null).length;
         if(count!==0&&count!==metrics.length)throw Error('Unequal observation coverage');
         for(const j of [0,1]){
           const p=animal.rig.sample(...study.input(f,j));
           const group=projected(p,animal.s,study.c).points[part];
           const targets=register(p,animal.s,study.c,mark,part,group);
           if(targets.length!==(count?group.length:0))throw Error('Observation mismatch '+[id,part,f]);
           centers+=group.length;rings+=targets.length;
           if(count)paired++;
           aimDetail(camera,null,v);
           for(const pt of [...group,...targets])full=Math.min(full,minDistance(pt));
           aimDetail(camera,r,v);
           for(const pt of [...group,...targets])detail=Math.min(detail,minDistance(pt));
         }
       }
       aimDetail(camera,null,v);
       if(!paired||track.length!==study.end-study.start+1)throw Error('Missing lens samples');
       cases.push({id,variant:variant.clip,part,frames:track.length,centers,rings,paired,full,detail});
     }
   }
 }
}finally{for(const a of actors.values())a.dispose()}
const sum=k=>cases.reduce((n,r)=>n+r[k],0);
const nearest=k=>Math.min(...cases.map(v=>v[k]));
const full=nearest('full'),detail=nearest('detail');
const stats={sequences:Object.keys(data.sequences).length,plans:cases.length,frames:sum('frames'),
    centers:sum('centers'),rings:sum('rings'),full,detail,safety};
console.log(JSON.stringify({stats,passed:full>=safety&&detail>=safety,cases}));
