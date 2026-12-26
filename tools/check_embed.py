"""Smoke-test the two embeddable examples in Chromium with only local assets."""
import argparse
from pathlib import Path
import json
from .screen import screen
from .settings import configure


def check(images=None):
    c=configure('audit')[1]['audit']['browser']
    result={}
    if images:
        images.mkdir(exist_ok=True,parents=True)
    for name in ('sections','starter'):
        with screen('examples/'+name+'.html', c['width'],c['height'],
                    "document.querySelector('fieldwork-animal')?.animal && !document.querySelector('button').disabled") as page:
            page.evaluate("window.rig=document.querySelector('fieldwork-animal'); void 0")
            page.wait_for_function("rig.currentTime>0")
            page.locator('button').click()
            page.wait_for_function("rig.paused")
            def still(label):
                capture=page.locator('fieldwork-animal').screenshot()
                if images:
                    (images/(name+'-'+label+'.png')).write_bytes(capture)
                return capture
            def update(code):
                page.evaluate("""source=>{window.rendered=false;
                  rig.addEventListener('animalframe',()=>window.rendered=true,{once:true});}""",None)
                page.evaluate(code)
                page.wait_for_function('window.rendered')
            update("rig.currentTime=0.19")
            a=still('plate')
            result[name]=dict(t=page.evaluate('rig.currentTime'),pixels=len(a))
            if name=='sections':
                page.locator('#reveal').focus()
                page.keyboard.press('End')
                page.wait_for_function("rig.getAttribute('reveal')==='1'")
                b=still('reveal')
                page.keyboard.press('Home')
                page.wait_for_function("rig.getAttribute('reveal')==='0'")
                d=still('covered')
                assert len({a,b,d})==3
                assert page.evaluate('rig.currentTime')==result[name]['t']
                update("""()=>{const slider=document.querySelector('#reveal');
                  slider.value=50;slider.dispatchEvent(new Event('input'))}""")
                page.select_option('#layer','deep')
                page.wait_for_function("rig.animal.pose.state.controls.dissection==='deep'")
                page.select_option('#species','cat')
                page.wait_for_function("rig.animal.asset.id==='cat'")
                page.select_option('#action','walk')
                page.wait_for_function("rig.animal.mode==='walk'")
                page.set_viewport_size(dict(zip(('width','height'),c['mobile'])))
                page.wait_for_function("rig.shadowRoot.querySelector('canvas').width<innerWidth*2")
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                if images:
                    page.screenshot(path=images/'sections-phone.png',full_page=True)
                result[name].update(split=True,alternate='cat',mobile=True)
            page.locator('button').click()
            page.wait_for_function('rig.currentTime>0.19')
            page.evaluate("()=>{const p=rig.parentElement;rig.remove();p.appendChild(rig)}")
            page.wait_for_function("!!rig.animal&&rig.shadowRoot.querySelectorAll('canvas').length===1")
            result[name]['remounted']=True
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--images',type=Path)
    print(json.dumps(check(parser.parse_args().images),indent=2))
