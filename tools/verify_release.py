"""Test the exact local release bytes offline and measure changes in the WebGL canvas."""
from pathlib import Path
from tempfile import TemporaryDirectory
from argparse import ArgumentParser
from urllib.parse import urlsplit
import csv
import json
import os
import shutil
from .settings import configure, file_hash

SAMPLE = """([w,h,which])=>{
 const src=which==='portrait'?portrait.canvas:which==='current'?document.querySelector('#river'):which==='story'?storyStudio.film.canvas:which==='compare'?compare.surface:study.canvas;
 const out=document.createElement('canvas');out.width=w;out.height=h;
 const ctx=out.getContext('2d');ctx.drawImage(src,0,0,w,h);
 const rgb=ctx.getImageData(0,0,w,h).data;
 // Ignore the HTML title and controls. Sample rendered pixels only.
 let Y=[],n=0;
 for(let i=0;i<rgb.length;i+=4){
   const y=Math.round(.213*rgb[i]+.715*rgb[i+1]+.072*rgb[i+2]);
   Y.push(y);if(rgb[i+3])n++;
 }
 return {pixels:Y,opaque:n,range:Math.max(...Y)-Math.min(...Y),
   size:[src.width,src.height],webgl:!!src.getContext('webgl2')};
}"""


def compare(a,b,c):
    assert a['webgl'] and b['webgl'] and min(a['range'],b['range'])>=c['contrast'], 'No visible 3D frame'
    assert min(a['opaque'],b['opaque'])>0, 'Transparent'
    changes=[abs(i-j) for i,j in zip(a['pixels'],b['pixels'])]
    fraction=sum(x>=c['level'] for x in changes)/len(changes)
    average=sum(changes)/len(changes)
    if fraction<c['changed'] or average<c['minimumDelta']:
        raise AssertionError(f'Scene did not visibly change ({average}, {fraction})')
    return {'meanAbsLuma':average,'changedFraction':fraction,'range':b['range'],'size':b['size']}


STUDIOS={'story':'!!window.storyStudio','motion':'!!window.study','compare':'!!window.compare',
         'current':'!!window.channel','forecast':'!!document.querySelector("#scores tr")','portrait':'!!window.portrait'}


def check(filename,images=None,only=None):
    from playwright.sync_api import sync_playwright
    c=configure('audit')[1]['audit']['browser']
    exe=os.environ.get('FIELDWORK_CHROME') or shutil.which('google-chrome') or shutil.which('chromium')
    args=['--disable-background-networking','--disable-sync','--disable-extensions','--enable-webgl','--no-first-run']
    if os.environ.get('FIELDWORK_GL')=='desktop':
        args+=['--use-gl=angle','--use-angle=gl','--ozone-platform=x11','--enable-gpu']
    elif os.environ.get('FIELDWORK_GL')=='vulkan':
        movie=configure('current')[1]['current']['movie']
        args+=movie['browser']+movie['vulkan']
    elif os.environ.get('FIELDWORK_GL')=='software':
        args+=['--use-angle=swiftshader']
    report={'file':filename.name,'bytes':filename.stat().st_size,'sha256':file_hash(filename)}
    if images:
        images.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory() as temp,sync_playwright() as pw:
        exact=Path(temp)/filename.name
        shutil.copyfile(filename,exact)
        assert file_hash(exact)==report['sha256']
        browser=pw.chromium.launch(executable_path=exe,args=args)
        report['browser']=browser.version
        try:
            url=exact.resolve().as_uri()
            for studio in ([only] if only else STUDIOS):
                ctx=browser.new_context(offline=True,service_workers='block',viewport={'width':c['width'],'height':c['height']})
                errors=[];others=[];documents=[]
                pending=[url]
                def restrict(route):
                    req=route.request
                    if pending and req.url.split('#')[0]==pending[0] and req.is_navigation_request() and req.method=='GET':
                        documents.append(pending.pop(0))
                        return route.continue_()
                    others.append(urlsplit(req.url).scheme)
                    return route.abort()
                ctx.route('**/*',restrict)
                page=ctx.new_page()
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.on('console',lambda msg:errors.append(msg.text) if msg.type=='error' else None)
                page.set_default_timeout(c['timeout'])
                cdp=ctx.new_cdp_session(page)
                cdp.send('Network.enable')
                cdp.send('Network.emulateNetworkConditions',{'offline':True,'latency':0,'downloadThroughput':0,'uploadThroughput':0})
                cdp.send('Network.setCacheDisabled',{'cacheDisabled':True})
                cdp.send('Network.setBypassServiceWorker',{'bypass':True})
                cdp.send('Network.setBlockedURLs',{'urls':['http://*','https://*','ws://*','wss://*','ftp://*']})
                def shot(label):
                    if not images:return
                    page.screenshot(path=images/(studio+'-'+label+'.png'),animations='disabled')
                def pixels():
                    page.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
                    return page.evaluate(SAMPLE,[*c['probe'],studio])
                def visible():
                    return page.evaluate('''()=>{
                      const r=id=>document.getElementById(id).getBoundingClientRect();
                      return {overlap:r('screen').bottom-r('player').top,
                        overflow:document.body.scrollWidth-innerWidth,
                        width:r('screen').width,height:r('screen').height};
                    }''')
                page.goto(url+'#'+studio)
                try:
                    page.wait_for_function(STUDIOS[studio])
                except Exception:
                    if errors: raise RuntimeError(errors[:2])
                    raise
                result={'offline':not page.evaluate('navigator.onLine'),'cacheDisabled':True,'blocked':others}
                assert result['offline']
                if studio=='current':
                    if page.evaluate('channel.state().playing'):
                        page.click('#play')
                    page.click('[data-key="Glide"]')
                    a=pixels()
                    shot('coat')
                    revision=page.evaluate('channel.state().revision')
                    page.click('[data-key="cut"]')
                    assert page.evaluate('channel.state().revision')==revision
                    result['section']=compare(a,pixels(),c)
                    shot('cut')
                    page.click('[data-key="bone"]')
                    result['skeleton']=compare(a,pixels(),c)
                    t=page.evaluate('channel.state().t')
                    page.click('#next')
                    assert page.evaluate('channel.state().t')>t
                    page.select_option('#camera','Film')
                    page.click('#motion')
                    assert page.is_visible('#readout')
                    page.set_viewport_size(dict(zip(['width','height'],c['mobile'])))
                    pixels()
                    shot('phone')
                elif studio=='forecast':
                    first=page.inner_text('#frame')
                    page.click('#worst')
                    assert page.inner_text('#frame')!=first
                    page.click('#velocityChoice')
                    page.locator('#times button').first.click()
                    assert page.locator('#bars button').count()==page.evaluate('fieldworkBundle().forecast.horizons[0].count')
                    assert 'NaN' not in page.inner_html('#plot')
                    result['marks']=page.locator('#pick option').count()
                    shot('graph')
                    page.locator('#weights summary').click()
                    page.wait_for_selector('#trial')
                    assert page.inner_text('#trialMean')==page.inner_text('#learnedMean')
                    page.eval_on_selector_all('#inputs input', '''inputs=>inputs.forEach(el=>{
                        el.value=0;el.dispatchEvent(new Event("input"))})''')
                    assert page.inner_text('#trialMean')==page.inner_text('#driftMean')
                    result['afterZeroing']=page.inner_text('#trialMean')
                    with page.expect_download() as event:
                        page.locator('#save').click()
                    model=json.loads(Path(event.value.path()).read_text())
                    assert all(v==0 for v in model['scales'].values())
                    assert all(all(v==0 for v in pair) for pair in model['model']['coefficients'][1:])
                    page.locator('#reset').click()
                    assert page.inner_text('#trialMean')==page.inner_text('#learnedMean')
                    result['restored']=page.inner_text('#trialMean')
                    shot('weights')
                    page.set_viewport_size(dict(zip(['width','height'],c['mobile'])))
                    assert page.evaluate('document.body.scrollWidth<=innerWidth')
                    shot('phone')
                elif studio=='story':
                    page.evaluate('()=>{storyStudio.play(false);storyStudio.seek(.49)}')
                    a=pixels()
                    page.locator('#toggle').click()
                    page.wait_for_function('min=>storyStudio.time>min',arg=.49+c['rate'])
                    page.locator('#toggle').click()
                    b=pixels()
                    result['advance']=compare(a,b,c)
                    page.locator('.thumb').nth(c['scene']).click()
                    assert page.evaluate('storyStudio.film.now.index')==c['scene']
                    q=pixels();result['changeShot']=compare(b,q,c)
                    shot('player')
                    page.locator('#showEditor').click();page.locator('[data-tab="camera"]').click()
                    m=page.locator('#screen').bounding_box()
                    x,y=m['x']+.5*m['width'],m['y']+.5*m['height']
                    page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+m['width']*.14,y-25,steps=2);page.mouse.up()
                    result['orbit']=compare(q,pixels(),c)
                    shot('camera')
                    page.locator('#resetCamera').click()
                    page.locator('#hideEditor').click()
                    button=page.locator('#captions');button.click()
                    assert button.get_attribute('aria-pressed')=='true'
                    button.click()
                    page.set_viewport_size(dict(zip(['width','height'],c['mobile'])))
                    page.evaluate('()=>storyStudio.seek(1.47)')
                    pixels()
                    shot('phone')
                    result['phone']=visible()
                    assert result['phone']['overlap']<1 and result['phone']['overflow']<=0
                elif studio=='portrait':
                    scene=c['portrait']
                    click=lambda name,key:page.locator('[data-'+name+'="'+key+'"]').click()
                    seek=lambda frame:page.evaluate('f=>portrait.seek(f)',frame)
                    lids=lambda:page.evaluate('portrait.lab.animal.pose.state.face.lids')
                    trace=lambda:page.evaluate('portrait.lab.animal.passes.stats')
                    seek(scene['open'])
                    shot('open')
                    page.locator('#play').click()
                    page.wait_for_function('start=>portrait.playing&&portrait.frame>start',arg=scene['open'])
                    page.locator('#play').click()
                    seek(scene['open'])
                    click('view','eye')
                    a=pixels()
                    shot('eye')
                    seek(scene['shut'])
                    assert min(lids())==1
                    result['advance']=compare(a,pixels(),c)
                    shot('shut')
                    seek(scene['open'])
                    assert pixels()['pixels']==a['pixels'], 'Reverse seek changed the image'
                    page.locator('#inspect').click()
                    for shape in ['prior','measured']:
                        page.select_option('#shape',shape)
                        page.wait_for_function('!document.getElementById("shape").disabled')
                        q=pixels()
                        if shape=='prior':
                            result['outline']=compare(a,q,c)
                        else:
                            assert q['pixels']==a['pixels'], 'Restoring the eye changed the image'
                    click('view','face')
                    page.locator('#rays').check()
                    status=trace()
                    assert status['focus']=='face' and status['rays']>=status['hits']>0
                    result['rays']=status
                    shot('trace')
                    page.locator('#rays').uncheck()
                    assert trace()['rays']==0
                    base=pixels()['pixels']
                    result['passes']={}
                    for key in scene['passes']:
                        box=page.locator('#'+key)
                        box.uncheck()
                        diff=sum(m!=n for m,n in zip(base,pixels()['pixels']))
                        assert diff>0, 'Inactive coat control '+key
                        result['passes'][key]=diff
                        box.check()
                        assert pixels()['pixels']==base, 'Coat did not reset'
                    click('take','rest')
                    click('view','match')
                    seek(scene['one'])
                    assert lids()==[0,1]
                    a=pixels()
                    shot('single')
                    page.locator('#paired').uncheck()
                    assert lids()==[1,1]
                    result['independent']=compare(a,pixels(),c)
                    page.locator('#paired').check()
                    # Judge a timing change at the scale of the moving eyelid.
                    click('view','eye')
                    a=pixels()
                    click('clock','prior')
                    assert lids()[1]<1
                    result['timing']=compare(a,pixels(),c)
                    click('clock','fitted')
                    click('view','match')
                    with page.expect_download() as event:
                        page.locator('#csv').click()
                    with Path(event.value.path()).open(encoding='utf-8',newline='') as data:
                        rows=list(csv.DictReader(data))
                    excluded=[row for row in rows if row['visibility'] in {'obscured','repeat'}]
                    assert all(row['observed_gap_px']=='' for row in excluded)
                    assert all(row['observed_gap_px']!='' for row in rows if row not in excluded)
                    assert len(rows)==scene['rows'] and len(excluded)==scene['missing']
                    result['csvRows']=len(rows)
                    result['omissions']=len(excluded)
                    page.set_viewport_size(dict(zip(['width','height'],c['mobile'])))
                    page.locator('#inspect').click()
                    page.locator('#next').click()
                    current=page.evaluate('portrait.frame')
                    assert current==scene['one']+1
                    pixels()
                    result['phoneOverflow']=page.evaluate('document.body.scrollWidth-innerWidth')
                    assert result['phoneOverflow']<=0
                    shot('phone')
                    path=page.evaluate('portrait.stateUrl().href')
                    assert path.split('?')[0]==url and path.endswith('#portrait')
                    pending.append(path.split('#')[0])
                    page.goto(path)
                    page.wait_for_function('!!window.portrait')
                    assert page.evaluate('portrait.frame')==current
                    assert page.evaluate('portrait.stateUrl().href')==path
                    assert page.evaluate('portrait.study.name')=='rest' and lids()==[0,1]
                    assert not page.evaluate('portrait.video')
                    result['frameLink']=dict(frame=current,lids=lids())
                    shot('link')
                elif studio=='compare':
                    shot('open')
                    start=page.evaluate('compare.frame')
                    a=pixels()
                    page.locator('#play').click()
                    page.wait_for_function('n=>compare.frame!==n',arg=start)
                    page.locator('#play').click()
                    page.evaluate('()=>compare.seek(compare.study.start)')
                    result['advance']=compare(a,pixels(),c)
                    page.locator('#take').select_option('crossing')
                    page.wait_for_function("()=>compare.ready&&compare.study.sequence.species==='cat'")
                    q=pixels()
                    result['changeAnimal']=compare(a,q,c)
                    start=page.evaluate('compare.frame')
                    page.locator('#model').select_option('1')
                    assert page.evaluate('compare.frame')==start
                    result['timing']=compare(q,pixels(),c)
                    page.locator('#axis').select_option('hind')
                    with page.expect_download() as event:
                        page.locator('#csv').click()
                    rows=Path(event.value.path()).read_text(encoding='utf-8').splitlines()
                    assert len(rows)==page.evaluate('1+compare.study.sequence.metrics.length*(compare.study.end-compare.study.start+1)')
                    result['csvRows']=len(rows)-1
                    page.set_viewport_size(dict(zip(['width','height'],c['mobile'])))
                    page.locator('#view').select_option('bone')
                    result['phoneOverflow']=page.evaluate('document.body.scrollWidth-innerWidth')
                    assert result['phoneOverflow']<=0
                    pixels();shot('phone')
                    page.select_option('#take','posture')
                    page.wait_for_function("compare.ready && compare.study.targets[1].clip==='lever'")
                    page.select_option('#axis','rearAngle')
                    page.select_option('#lens','follow')
                    current=page.evaluate("""()=>compare.series.filter(r=>
                      r.frame>=compare.study.c.start && r.observed[compare.quantity]!=null
                    ).sort((a,b)=>Math.abs(b.values[0][compare.quantity]-b.values[1][compare.quantity])
                       -Math.abs(a.values[0][compare.quantity]-a.values[1][compare.quantity]))[0].frame""")
                    page.evaluate('n=>compare.seek(n)',current)
                    readings=page.locator('.readout strong').all_text_contents()
                    assert len(readings)==3 and readings[0]!=readings[1] and '—' not in readings
                    for k in ['earlier','later']:
                        if page.locator('#'+k).is_enabled():
                            page.locator('#'+k).click()
                            assert page.evaluate('compare.frame')!=current
                            page.locator('#'+('later' if k=='earlier' else 'earlier')).click()
                            assert page.evaluate('compare.frame')==current
                            break
                    else:
                        raise AssertionError('No neighboring observation')
                    assert page.evaluate('document.body.scrollWidth<=innerWidth')
                    shot('angle-phone')
                    path=page.locator('#frameLink').get_attribute('href')
                    assert path.split('?')[0]==page.url.split('#')[0].split('?')[0]
                    if page.url.startswith('file:'):
                        assert path.endswith('#compare')
                        pending.append(path.split('#')[0])
                    page.goto(path)
                    page.wait_for_function('!!window.compare')
                    assert page.evaluate('compare.frame')==current
                    assert page.locator('.readout strong').all_text_contents()==readings
                    assert page.locator('#frameLink').get_attribute('href')==path
                    assert page.locator('#film').is_hidden()
                    page.set_viewport_size({'width':c['width'],'height':c['height']})
                    q=pixels()
                    page.select_option('#view','fur')
                    result['closeUp']=compare(q,pixels(),c)
                    result['frameLink']=dict(frame=current,readings=readings)
                    shot('angle')
                else:
                    page.evaluate('()=>{study.toggle(false);study.seek(0)}')
                    a=pixels()
                    page.locator('#toggle').click()
                    page.wait_for_function('n=>study.frame>n',arg=c['frames'])
                    page.locator('#toggle').click()
                    b=pixels();result['advance']=compare(a,b,c)
                    shot('player')
                    page.locator('#layer-muscle').click()
                    result['muscle']=compare(b,pixels(),c)
                    shot('muscle')
                    page.locator('#species').select_option('cat')
                    page.wait_for_function("()=>!study.busy&&study.animal.asset.id==='cat'")
                    result['cat']=compare(b,pixels(),c)
                    page.set_viewport_size(dict(zip(['width','height'],c['mobile'])))
                    page.locator('#layer-fur').click()
                    page.locator('#source').select_option('sampled')
                    assert page.evaluate("study.animal.mode==='walk'&&study.animal.pose.state.walk.lag>0")
                    pixels()
                    result['phoneOverflow']=page.evaluate('document.body.scrollWidth-innerWidth')
                    assert result['phoneOverflow']<=0
                    shot('phone')
                if errors or others:
                    raise RuntimeError(str((errors[:3],others)))
                report[studio]=result
                ctx.close()
        finally:
            browser.close()
    report['passed']=True
    return report


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('filename',type=Path)
    p.add_argument('--images',type=Path)
    p.add_argument('--only',choices=STUDIOS)
    a=p.parse_args()
    print(json.dumps(check(a.filename,a.images,a.only),indent=2))
