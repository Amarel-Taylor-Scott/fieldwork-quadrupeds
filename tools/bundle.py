"""Build a portable viewer from local source modules, config, data and meshes."""
from pathlib import Path, PurePosixPath
import posixpath
import argparse
import re
import json
import gzip
import base64
from .settings import ROOT, DATA, encode, configure, read, file_hash, digest

IMPORT = re.compile(r"""(\bfrom\s*|\bimport\s*)['"](\.{1,2}/[^'"]+)['"]""")
BOOT = """
<script>
(async()=>{
 const bytes=async s=>new Uint8Array(await new Response(new Blob([Uint8Array.from(atob(s),c=>c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
 const unpack=async s=>JSON.parse(new TextDecoder().decode(await bytes(s)));
 const archive=await unpack('@@PAYLOAD@@');
 const requested=location.hash.slice(1);
 const screen=Object.hasOwn(archive.entries,requested)?requested:archive.first;
 if(screen!==archive.first){
   document.title=archive.screens[screen].title;
   document.getElementById('studioCss').textContent=archive.screens[screen].css;
   document.body.innerHTML=archive.screens[screen].body;
 }
 const imports={};
 for(const [id,src] of Object.entries(archive.scripts))
   imports[id]=URL.createObjectURL(new Blob([src],{type:'text/javascript'}));
 const map=document.createElement('script');
 map.type='importmap';map.textContent=JSON.stringify({imports});document.head.append(map);
 const core=await import('fieldwork/src/index.mjs');
 const forms=core.decodeForms(await bytes(archive.forms));
 const native=await core.compileSurface(()=>bytes(archive.surface));
 window.fieldworkBundle=()=>({
    ...core.library(archive.settings,async id=>core.decode(await bytes(archive.meshes[id])),native,forms),
    current:archive.current,paddling:archive.paddling,forecast:archive.forecast,
    studies:archive.studies,landmarks:archive.landmarks,story:archive.story,thumbs:archive.thumbs
 });
 window.addEventListener('hashchange',()=>{
   const dest=location.hash.slice(1)||archive.first;
   if(dest!==screen&&Object.hasOwn(archive.entries,dest))location.reload();
 });
 await import('fieldwork/src/'+archive.entries[screen]+'.mjs');
})().catch(e=>{document.getElementById('loading').textContent='This file needs a modern browser with WebGL 2 and gzip support.';console.error(e)});
</script>
"""


def compressed(raw):
    return base64.b64encode(gzip.compress(raw,compresslevel=6,mtime=0)).decode()


def modules():
    scripts={}
    def collect(name):
        if name in scripts:
            return
        if not name.startswith(('src/','vendor/')) or '..' in PurePosixPath(name).parts:
            raise ValueError('Unsupported module import')
        scripts[name]=''
        def replace(match):
            child=posixpath.normpath(posixpath.join(posixpath.dirname(name),match.group(2)))
            collect(child)
            return match.group(1)+json.dumps('fieldwork/'+child)
        scripts[name]=IMPORT.sub(replace,(ROOT/name).read_text(encoding='utf-8'))
    for name in PAGES.values():
        collect('src/'+name[2]+'.mjs')
    return {'fieldwork/'+k:s for k,s in scripts.items()}


PAGES={'motion':('index','studio','studio'),'story':('story','story','editor'),'compare':('compare','compare','compare'),
       'current':('current','current','current'),'forecast':('forecast','forecast','forecast'),
       'portrait':('portrait','portrait','portrait')}


def shell(name):
    page,style,entry=PAGES[name]
    html=(ROOT/(page+'.html')).read_text()
    css=(ROOT/(style+'.css')).read_text()
    html=html.replace(f'<link rel="stylesheet" href="./{style}.css">','<style id="studioCss">\n'+css+'</style>')
    html=html.replace(f'<script type="module" src="./src/{entry}.mjs"></script>','@@BOOT@@')
    for target,(path,_,_) in PAGES.items():
        html=html.replace(f'href="./{path}.html"',f'href="#{target}"')
    return html,css


def build(out,first='motion',studies=None):
    html,_=shell(first)
    screens={}
    for name in PAGES:
        if name==first:
            continue
        alternate,css=shell(name)
        screens[name]={'body':alternate.split('<body>')[1].split('</body>')[0].replace('@@BOOT@@',''),
                       'title':alternate.split('<title>')[1].split('</title>')[0],'css':css}
    story_path=ROOT/'stories/a-small-return.json'
    thumbs={}
    folder=ROOT/'assets/storyboard'
    manifest=read(folder/'index.json')
    if manifest['source']!=file_hash(story_path):
        raise ValueError('Refresh the thumbnails with python3 -m tools.storyboard')
    for row in read(story_path)['shots']:
        name=row['id']
        src=folder/(name+'.webp')
        if file_hash(src)!=manifest['images'].get(name):
            raise ValueError('Storyboard differs from its manifest')
        thumbs[name]='data:image/webp;base64,'+base64.b64encode(src.read_bytes()).decode('ascii')
    _,settings=configure('profiles','material','display','dynamics','stage','finish','mechanics','structures','visibility','transfer','coordination','strides','acting','woods','gaze','lids','blinks','attention','orientation')
    receipts=read(ROOT/'assets'/'index.json')
    meshes={}
    for key,spec in settings['profiles'].items():
        path=ROOT/'assets'/(key+'.mesh')
        row=receipts[key]
        if file_hash(path)!=row['sha256'] or digest([spec,settings['material']])!=row['source']:
            raise ValueError('Mesh and profile differ. Run python3 -m tools.envelope for '+key)
        meshes[key]=compressed(path.read_bytes())
    _,parts=configure('profiles','forms')
    forms=ROOT/'assets'/'forms.bin'
    if read(forms.with_suffix('.json')) != dict(source=digest(parts),sha256=file_hash(forms)):
        raise ValueError('Regenerate the load-bearing shapes with python3 -m tools.structure')
    if studies and not out.resolve().is_relative_to(DATA):
        raise ValueError('Keep research viewers in the private data folder')
    clips=read(studies or ROOT/'assets/studies.json')
    if not studies and any(c.get('support',{}).get('kind')=='activity' for c in clips['clips']):
        raise ValueError('The public bundle includes local research previews')
    from .marks import build as observations
    landmarks=observations()
    if read(ROOT/'assets/landmarks.json')!=landmarks:
        raise ValueError('Refresh observation data with python3 -m tools.marks')
    payload=dict(first=first,entries={key:row[2] for key,row in PAGES.items()},
                 current=read(ROOT/'config/current.json'),paddling=read(ROOT/'config/paddling.json'),
                 forecast=read(ROOT/'studies/forecast.json'),screens=screens,thumbs=thumbs,story=read(story_path),forms=compressed(forms.read_bytes()),
                 surface=compressed((ROOT/'assets'/'surface.wasm').read_bytes()),settings=settings,
                 scripts=modules(),meshes=meshes,studies=clips,landmarks=landmarks)
    content=BOOT.replace('@@PAYLOAD@@',compressed(encode(payload)))
    if html.count('@@BOOT@@')!=1:
        raise ValueError('Cannot resolve the startup script')
    html=html.replace('@@BOOT@@',content)
    licenseText=(ROOT/'vendor/THREE-LICENSE.txt').read_text()+'\n'+(ROOT/'LICENSE').read_text()+'\n'+(ROOT/'vendor/LIFELIKE-NOTICE.txt').read_text()
    html=html.replace('</body>','<!--\n'+licenseText+'-->\n</body>')
    if '@@PAYLOAD@@' in html or 'src="./src/' in html:
        raise ValueError('Unresolved resources')
    out.parent.mkdir(exist_ok=True,parents=True)
    out.write_text(html,encoding='utf-8')
    print(out.name,out.stat().st_size,'bytes',len(meshes),'models',len(payload['scripts']),'modules',file_hash(out))
    return out


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'dist/Fieldwork.html')
    first=parser.add_mutually_exclusive_group()
    for name in PAGES:
        first.add_argument('--'+name,dest='first',action='store_const',const=name,
                           help=f'Open {name} first. All views are included.')
    parser.add_argument('--research',type=Path,help='Path to private study tracks')
    args=parser.parse_args()
    build(args.output,args.first or 'motion',args.research)
