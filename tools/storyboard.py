"""Build small WebP thumbnails from the actual shot cameras."""
from .screen import screen
from .render import read_story
from .settings import ROOT, configure, file_hash
import base64
import json

def main():
    c=configure('acting')[1]['acting']['edit']
    src=ROOT/'stories/a-small-return.json'
    doc=read_story(src)
    width,height=c['thumbnail']
    folder=ROOT/'assets'/'storyboard'
    folder.mkdir(exist_ok=True)
    manifest={'source':file_hash(src),'images':{}}
    with screen('tools/frames.html',width*2,height*2,'!!window.prepare') as page:
        meta=page.evaluate('p=>prepare(p)',[doc,'studio'])
        for q in meta['shots']:
            t=q['start']+(q['end']-q['start'])*c['sampleAt']
            uri=page.evaluate('''([t,w,h,quality])=>{
              film.frame(t,{finish:true,titles:false,rays:'off'});
              const asset=document.createElement('canvas');
              asset.width=w;asset.height=h;
              asset.getContext('2d').drawImage(film.canvas,0,0,w,h);
              return asset.toDataURL('image/webp',quality);
            }''',[t,width,height,c['thumbQuality']])
            name=q['shot']['id']
            path=folder/(name+'.webp')
            path.write_bytes(base64.b64decode(uri.split(',')[1],validate=True))
            manifest['images'][name]=file_hash(path)
            print(name,path.stat().st_size,flush=True)
    (folder/'index.json').write_text(json.dumps(manifest,indent=2)+'\n')

if __name__=='__main__':
    main()
