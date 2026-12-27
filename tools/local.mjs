import {readFile} from 'node:fs/promises';
import {decode,library,compileSurface,decodeForms} from '../src/index.mjs';

const root=new URL('../',import.meta.url);
const read=path=>readFile(new URL(path,root));
export async function localLibrary(useNative=true){
 const files=['display','profiles','material','dynamics','stage','finish','mechanics','structures','visibility','transfer','coordination','strides','acting','woods','gaze','lids','blinks','attention','orientation'];
 const settings=Object.fromEntries(await Promise.all(files.map(async name=>[name,JSON.parse(await read('config/'+name+'.json'))])));
 const module=useNative?await compileSurface(()=>read('assets/surface.wasm')):null;
 if(useNative&&!module)throw Error('Missing surface module');
 return library(settings,async key=>decode(await read('assets/'+key+'.mesh')),module,decodeForms(await read('assets/forms.bin')));
}
