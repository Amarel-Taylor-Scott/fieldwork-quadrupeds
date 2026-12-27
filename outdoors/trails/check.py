"""Chromium integration tests with the network disabled. Input snippets are test fixtures."""
from pathlib import Path
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parent
errors=[]
requests=[]
with sync_playwright() as p:
    browser=p.chromium.launch(args=['--disable-gpu'])
    page=browser.new_page(viewport={'width':1280,'height':720},offline=True)
    page.set_default_timeout(5000)
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.on('request',lambda req: requests.append(req.url) if req.url.startswith('http') else None)
    page.goto((root/'index.html').as_uri())
    page.evaluate('background.decode()')
    assert page.evaluate('background.naturalWidth===1536')
    assert page.locator('#lines option').count()==4
    for i in range(4):
        page.select_option('#lines',str(i))
        assert page.evaluate('state.track.hasZ && state.track===archive[$("lines").value]')
        assert page.evaluate('state.track.points.every(p=>{const [x,y]=project(p);return x>=0 && y>=0 && x<=view.width && y<=view.height})')
    page.select_option('#lines','0')
    page.click('#play')
    page.wait_for_function('state.position>0 && state.mode==="running"')
    page.click('#play')
    assert page.evaluate('state.mode==="idle"')
    page.locator('#bar').press('End')
    assert page.text_content('#percent')=='100%'
    page.locator('#plot').click()
    assert abs(page.evaluate('state.position')-0.5)<0.01
    page.click('#plus')
    assert page.evaluate('state.zoom>1')
    page.click('#fit')
    assert page.evaluate('state.zoom===1')
    page.get_by_role("button",name="mi",exact=True).click()
    assert page.text_content('#total').endswith('mi') and page.text_content('#height').endswith('ft')

    def upload(payload):
        page.set_input_files('#file',{'name':'test.gpx','mimeType':'application/gpx+xml','buffer':payload.encode()})

    upload('''<gpx xmlns="http://www.topografix.com/GPX/1/1">
    <trk><name>Test</name>
    <trkseg><trkpt lat="0" lon="0"><ele>42</ele></trkpt><trkpt lat="0" lon="0.1"><ele>73</ele></trkpt></trkseg>
    <trkseg><trkpt lat="0" lon="170"/><trkpt lat="0" lon="170.01"/></trkseg>
    </trk>
    <rte><name>Local</name><rtept lat="2" lon="1"/><rtept lat="2" lon="2"/></rte>
    </gpx>''')
    page.wait_for_function('state.track.name==="Test · 1"')
    assert page.evaluate('state.track.total<12000 && state.track.points[0].z===42')
    assert page.is_hidden('#credit')
    page.select_option('#lines','1')
    assert page.text_content('#height')=='Unavailable'
    page.select_option('#lines','2')
    assert page.text_content('#name')=='Local'
    for invalid in ['<!DOCTYPE gpx><gpx/>','<gpx><rte><rtept/><rtept/></rte></gpx>','<gpx>','{"foo":1}']:
        page.evaluate('text("message","")')
        upload(invalid)
        page.wait_for_function('$("message").textContent.length>0')
        assert page.text_content('#name')=='Local'
    page.set_input_files('#file',str(root/'sample.geojson'))
    page.wait_for_function('state.track.name==="Bright Angel" && !state.track.source')
    assert page.is_hidden('#credit')
    page.select_option('#lines','reset')
    assert page.is_visible('#credit')
    page.set_viewport_size({'width':375,'height':812})
    page.wait_for_function('view.width===375')
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert not errors and not requests,(errors,requests)
    print('Offline browser checks passed. No page errors or HTTP requests.')
    browser.close()
