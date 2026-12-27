"""Export one animated GLB and verify it in memory before writing to a new path."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import argparse,base64,hashlib,json,os,subprocess,shutil

here=Path(__file__).resolve().parent
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('output',type=Path)
args=p.parse_args()
if args.output.exists():
    p.error('Choose a new output path')
script=subprocess.run(['node','--input-type=module','-e',"""
import {build} from 'esbuild'
const result=await build({entryPoints:['encode.mjs'],write:false,bundle:true,format:'iife'})
process.stdout.write(result.outputFiles[0].text)
"""],cwd=here,capture_output=True,check=True,text=True).stdout
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('CHROME') or shutil.which('google-chrome-stable'),
        headless=True,args=['--disable-gpu','--disable-background-networking'])
    page=browser.new_page()
    page.on('pageerror',lambda e: print(e))
    page.add_script_tag(content=script)
    result=page.evaluate('()=>bake()')
    browser.close()
raw=base64.b64decode(result['bytes'],validate=True)
if raw[:4]!=b'glTF' or len(raw)!=result['report']['bytes']:
    raise ValueError('Binary transfer failed')
with args.output.open('xb') as f:
    f.write(raw)
print(json.dumps(dict(result['report'],sha256=hashlib.sha256(raw).hexdigest()),indent=2))
