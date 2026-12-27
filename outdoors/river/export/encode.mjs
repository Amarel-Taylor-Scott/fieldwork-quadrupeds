import * as T from 'three'
import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js'
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js'
import {createSpecimen} from '../src/specimen.mjs'
import {setup, TAU} from '../src/control.mjs'

// Eight targets plus the base pose. The last key repeats the base pose exactly.
// Preserve the study's nominal stroke period, without moving the whole animal.
const spec = {
  targets:8, seconds:setup.seconds/setup.cycles, amplitude:1, steering:0,
  keysPerInterval:2, // verify the original keys and their interpolated midpoints
  keyTolerance:1e-5, midpointTolerance:0.025, minimumTailTravel:0.25,
  channels:['position','normal'], tail:'Caudal', body:'Surface'
}
const count = spec.targets + 1
const at = (actor,t) => actor.pose(TAU*t,spec.amplitude,spec.steering)
function requireCheck(truth,reason) {
  if (!truth) throw new Error(reason)
}
function makeActor() {
  const actor=createSpecimen()
  // Distinct bind names for mirrored and repeated parts.
  actor.root.children.forEach((part,i)=>part.name=part.name.replaceAll(' ','_')+'_'+i)
  return actor
}

async function encode() {
  const actor=makeActor()
  const parts=actor.root.children
  const times=[], weights=[]
  for(const mesh of parts) {
    for(const name of spec.channels) mesh.geometry.morphAttributes[name]=[]
  }
  for(let i=0;i<=count;i++) {
    times.push(spec.seconds*i/count)
    for(let k=1;k<=spec.targets;k++) weights.push(i===k ? 1 : 0)
    if(!i || i===count) continue
    at(actor,i/count)
    for(const mesh of parts) {
      const g=mesh.geometry
      for(const name of spec.channels) {
        const sample=g.getAttribute(name).clone()
        if (name==='normal') { const v=new T.Vector3(); for(let i=0;i<sample.count;i++){v.fromBufferAttribute(sample,i).normalize();sample.setXYZ(i,v.x,v.y,v.z)} }
        sample.name='Beat_'+i
        g.morphAttributes[name].push(sample)
      }
    }
  }
  at(actor,0)
  const tracks=parts.map(mesh=>{
    mesh.geometry.normalizeNormals()
    mesh.updateMorphTargets()
    return new T.NumberKeyframeTrack(mesh.name+'.morphTargetInfluences',times,weights)
  })
  const clip=new T.AnimationClip('Swim',spec.seconds,tracks)
  return new GLTFExporter().parseAsync(actor.root,{binary:true,animations:[clip]})
}

function inspectMaterial(mesh,ref,report) {
  const m=mesh.material,source=ref.material
  const colors=ref.geometry.attributes.color?.array
  requireCheck(m.color.equals(source.color),mesh.name+' pigment changed')
  if(colors) {
    const loaded=mesh.geometry.attributes.color?.array
    requireCheck(loaded?.length===colors.length && colors.every((v,i)=>loaded[i]===v),'Vertex colors changed')
    report.coloredVertices+=colors.length/mesh.geometry.attributes.color.itemSize
  }
  if(!source.map) return
  requireCheck(m.map?.colorSpace===T.SRGBColorSpace && m.transparent===source.transparent,'Missing pigment or opacity')
  const image=m.map.image, original=source.map.image
  requireCheck(image.width===original.width && image.height===original.height,'Texture dimensions changed')
  const canvas=document.createElement('canvas')
  canvas.width=image.width
  canvas.height=image.height
  const ctx=canvas.getContext('2d')
  ctx.drawImage(image,0,0)
  const {data}=ctx.getImageData(0,0,image.width,image.height)
  const channels=4,alpha=channels-1
  const palette=new Set()
  for(let i=0;i<data.length;i+=channels) {
    requireCheck(data[i+alpha]===original.data[i+alpha],'Opacity changed')
    if(mesh.name.startsWith(spec.body)) {
      requireCheck(data[i]===original.data[i] && data[i+1]===original.data[i+1] &&
        data[i+2]===original.data[i+2],'Body texture changed')
    }
    palette.add(data[i])
  }
  requireCheck(palette.size>1,'Missing color variation')
  report.texturedMeshes++
  if(source.transparent)report.translucentMeshes++
}

async function verify(data) {
  const {scene,animations}=await new GLTFLoader().parseAsync(data,'')
  const actor=makeActor()
  const parts=actor.root.children
  const clip=animations[0]
  requireCheck(animations.length===1 && clip.tracks.length===parts.length,'Missing tracks')
  requireCheck(Math.abs(clip.duration-spec.seconds)<spec.keyTolerance,'Wrong duration')
  const mixer=new T.AnimationMixer(scene)
  mixer.clipAction(clip).setLoop(T.LoopOnce,1).play().clampWhenFinished=true
  const report={bytes:data.byteLength,clip:clip.name,seconds:clip.duration,
    meshes:parts.length,targets:spec.targets,vertices:0,coloredVertices:0,
    texturedMeshes:0,translucentMeshes:0,keyError:0,midpointError:0,seamError:0}
  const loaded=parts.map(ref=>{
    const mesh=scene.getObjectByName(ref.name)
    requireCheck(mesh?.isMesh && mesh.geometry.attributes.position.count===ref.geometry.attributes.position.count,'Geometry missing')
    requireCheck(mesh.geometry.morphAttributes.normal.length===spec.targets,'Missing normal targets')
    report.vertices+=mesh.geometry.attributes.position.count
    inspectMaterial(mesh,ref,report)
    return mesh
  })
  const tail=parts.find(p=>p.name.startsWith(spec.tail))
  requireCheck(tail,'Missing tail')
  const tip=tail.geometry.attributes.position
  let end=0
  for(let i=0;i<tip.count;i++) if(tip.getX(i)<tip.getX(end)) end=i
  const point=new T.Vector3(), expected=new T.Vector3(), travel=[]
  const divisions=count*spec.keysPerInterval
  for(let i=0;i<=divisions;i++) {
    const fraction=i/divisions
    at(actor,i===divisions?0:fraction)
    mixer.setTime(clip.duration*fraction)
    const group=i===divisions ? 'seamError' : i%spec.keysPerInterval ? 'midpointError' : 'keyError'
    parts.forEach((ref,k)=>{
      const pos=ref.geometry.attributes.position
      for(let j=0;j<pos.count;j++) {
        loaded[k].getVertexPosition(j,point)
        expected.fromBufferAttribute(pos,j)
        report[group]=Math.max(report[group],point.distanceTo(expected))
        if(ref===tail && j===end)travel.push(point.z)
      }
    })
  }
  report.tailTravel=Math.max(...travel)-Math.min(...travel)
  requireCheck(report.keyError<=spec.keyTolerance && report.seamError<=spec.keyTolerance,'Bad keys '+JSON.stringify(report))
  requireCheck(report.midpointError<=spec.midpointTolerance && report.tailTravel>=spec.minimumTailTravel,'Bad motion '+JSON.stringify(report))
  return report
}

// GLTFExporter completes PNG jobs concurrently. Its trailing buffer views can
// arrive in any order. Store them in image-index order for repeatable builds.
function orderImages(buffer) {
  const chunkHeader=8, fileHeader=12
  const jsonStart=fileHeader+chunkHeader
  const jsonSize=new DataView(buffer).getUint32(fileHeader,true)
  const binStart=jsonStart+jsonSize+chunkHeader
  const gltf=JSON.parse(new TextDecoder().decode(new Uint8Array(buffer,jsonStart,jsonSize)))
  const bytes=new Uint8Array(buffer)
  const packed=bytes.slice()
  const start=gltf.bufferViews.length-gltf.images.length
  const ids=gltf.images.map(img=>img.bufferView)
  requireCheck(new Set(ids).size===ids.length && Math.min(...ids)===start &&
    Math.max(...ids)===gltf.bufferViews.length-1,'Unexpected image layout')
  const views=gltf.bufferViews.slice()
  let offset=views[start].byteOffset
  gltf.images.forEach((img,i)=>{
    const src=views[img.bufferView]
    const position=binStart+src.byteOffset
    packed.set(bytes.subarray(position,position+src.byteLength),binStart+offset)
    img.bufferView=start+i
    gltf.bufferViews[start+i]={...src,byteOffset:offset}
    offset+=src.byteLength
  })
  requireCheck(offset+binStart===packed.length,'Unexpected image alignment')
  const header=new TextEncoder().encode(JSON.stringify(gltf))
  requireCheck(header.length<=jsonSize,'Image metadata exceeded reserved space')
  packed.fill(' '.charCodeAt(0),jsonStart,jsonStart+jsonSize)
  packed.set(header,jsonStart)
  return packed.buffer
}

window.bake=async()=>{
  const binary=orderImages(await encode())
  const report=await verify(binary)
  const url=await new Promise((resolve,reject)=>{
    const reader=new FileReader()
    reader.onload=()=>resolve(reader.result)
    reader.onerror=()=>reject(reader.error)
    reader.readAsDataURL(new Blob([binary]))
  })
  return {report,bytes:url.split(',')[1]}
}
