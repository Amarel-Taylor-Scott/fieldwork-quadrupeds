"""Exercise authoring, undo, import and the browser's real video and still exports."""
from .screen import screen, probe
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import math
import shutil
import subprocess
import argparse


def check(folder):
    from playwright.sync_api import expect
    folder.mkdir(exist_ok=True,parents=True)
    with screen('story.html?paused&time=16.61',1400,850,'!!window.storyStudio') as p:
        p.on('pageerror',lambda e:print(str(e)[:260],flush=True))
        def wait():
            p.wait_for_function('()=>!storyStudio.busy')
        def at(s):
            return p.evaluate('()=>storyStudio.'+s)
        def click(k):
            p.locator('#'+k).click();wait()
        def tab(key):
            p.locator('[data-tab="'+key+'"]').click()
        def hit(text):
            p.get_by_role('button',name=text,exact=True).click()
            wait()
        def value(name,text):
            node=p.get_by_label(name,exact=True)
            node.fill(str(text));node.press('Enter');node.blur()
            wait()
        def download(name,action):
            path=folder/name
            if path.exists():raise FileExistsError(path)
            with p.expect_download(timeout=180000) as d:
                action()
            d.value.save_as(path)
            assert d.value.failure() is None
            return path
        def note(msg):
            print(msg,flush=True)
        before=at('doc');total=len(before['shots'])
        click('showEditor');hit('Split here')
        assert len(at('doc.shots'))==total+1
        click('back');assert at('doc')==before
        click('ahead');assert len(at('doc.shots'))==total+1
        click('back');hit('Duplicate');hit('Move left')
        assert at('doc.shots[5].id')!=before['shots'][5]['id']
        hit('Remove')
        assert at('doc')==before
        note('Split, undo, redo, duplicate, reorder and remove passed.')
        value('Shot title','A glint');value('Length (s)',2.75)
        assert at('doc.shots[5].title')=='A glint' and at('doc.shots[5].duration')==2.75
        tab('camera')
        rect=p.locator('#screen').bounding_box()
        x,y=rect['x']+rect['width']*.5,rect['y']+rect['height']*.5
        p.mouse.move(x,y);p.mouse.down();p.mouse.move(x+70,y+20,steps=2);p.mouse.up()
        assert at('camera') is not None
        hit('Set start view')
        assert at('doc.shots[5].eye')!=before['shots'][5]['eye']
        tab('cast')
        p.get_by_label('Actor',exact=True).select_option('fern')
        p.get_by_label('Turn head',exact=True).fill('0.35');wait()
        assert any(v.get('x')==.35 for v in at('doc.cast[1].gestures'))
        p.get_by_label('Finish',exact=True).select_option('rain');wait()
        assert at('doc.cast[1].finish')=='rain'
        p.get_by_label('Part jaw',exact=True).fill('0.31');wait()
        assert any(v.get('jaw')==.31 for v in at('doc.cast[1].gestures'))
        current=at('time')
        p.wait_for_function('()=>storyStudio.previewsLeft===0')
        assert at('time')==current and at('film.now.t')==current
        p.wait_for_function("()=>Array.from(document.querySelectorAll('#strip img')).every(i=>i.naturalWidth>0)")
        assert p.locator('#strip img').count()==total
        note('Timing, camera, fur, head, jaw and full storyboard refresh passed.')
        tab('film')
        value('Film title','The second acorn')
        file=download('scene.json',lambda:hit('Save story'))
        assert json.loads(file.read_text())==at('doc')
        click('open');click('newStory')
        assert len(at('doc.cast'))==1
        click('open');p.locator('#files').evaluate('(e)=>e.close()')
        p.locator('#file').set_input_files(file)
        p.wait_for_function("()=>storyStudio.doc.title==='The second acorn'&&!storyStudio.busy")
        assert at('doc')==json.loads(file.read_text())
        p.evaluate("()=>storyStudio.go(5)")
        note('Story download, blank story and import passed.')
        hit('Edit JSON')
        p.locator('#json').fill('{"title":"broken"}')
        p.locator('#apply').click()
        expect(p.locator('#sourceWarning')).to_have_text('Check story format version')
        p.keyboard.press('Escape')
        assert at('doc')==json.loads(file.read_text())
        shot=download('still.png',lambda:click('snapshot'))
        assert probe(shot)[0]['width']>0
        note('Invalid document protection and PNG export passed.')
        click('save');click('saveVideo')
        p.locator('#videoSize').select_option('960')
        p.locator('#videoFps').select_option('12')
        output=download('scene.webm',lambda:p.locator('#begin').click())
        wait()
        streams=probe(output)
        assert len(streams)==1 and streams[0]['codec_name']=='vp8'
        assert streams[0]['width']==960 and streams[0]['height']==540
        command=['ffmpeg','-v','error','-nostdin','-i',str(output),'-f','framehash','-']
        rows=[line for line in subprocess.check_output(command,text=True).splitlines() if line and not line.startswith('#')]
        assert len(rows)==math.ceil(12*2.75)
        assert len({line.split(',')[-1] for line in rows})>1
        p2=p.context.browser.new_page(service_workers='block')
        location=output.resolve().as_uri()
        p2.route('**/*',lambda r:r.continue_() if r.request.url==location else r.abort())
        p2.goto(location)
        p2.wait_for_function('()=>document.querySelector("video").readyState>=2')
        end=p2.evaluate('''()=>new Promise((resolve,reject)=>{
           const v=document.querySelector('video');v.pause();
           v.addEventListener('error',()=>reject(Error('Video unavailable')));
           v.addEventListener('seeked',()=>resolve([v.videoWidth,v.videoHeight,v.currentTime,v.duration]));
           v.currentTime=2.32;
        })''')
        assert end[:2]==[960,540] and abs(end[2]-2.32)<.02 and abs(end[3]-2.75)<.02
        p2.close()
        note({'webm':streams,'frames':len(rows),'seek':end})
        return True

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    if args.out:check(args.out)
    else:
        with TemporaryDirectory() as tmp:check(Path(tmp))
