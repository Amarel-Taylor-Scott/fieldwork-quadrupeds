from pathlib import Path
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import json,base64
from urllib.parse import urljoin
root=Path(__file__).resolve().parent
public='https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/outdoors/handbook/'
catalog=json.load(open(root/'catalog.json'))
home='<section class="cover"><b>FIELDWORK &nbsp; / &nbsp; STUDIO HANDBOOK</b><h1>From a first brief<br> to a <i>working studio.</i></h1><img src="data:image/jpeg;base64,'+base64.b64encode((root.parent/'river/cover.jpg').read_bytes()).decode()+'"><p>Eight guides to building a small procedural animation studio. Use the linked experiments and worksheets alongside the chapters.</p><a href="'+public+'">Open the handbook and project brief builder ↗</a></section>'
part='<section><b>FIELDWORK &nbsp; / &nbsp; CONTENTS</b><h2>Choose a first exercise</h2>'
body=''
for i,(slug,title,desc,form) in enumerate(catalog):
 s=BeautifulSoup((root/(slug+'.html')).read_text(),'html.parser').article
 s.select_one('.end').decompose()
 for a in s.select('a[href]'):a['href']=urljoin(public,a['href'])
 part+=f'<div><a href="#{slug}">{i+1:02} &nbsp; {title}</a><p>{desc}</p></div>'
 body+=f'<section id="{slug}">{s}</section>'
part+=f'<a href="{public}worksheets.zip">Download the nine worksheets ↗</a></section>'
css="""@page{size:A4;margin:18mm 19mm 19mm}body{color:#183d34;font:10.7pt/1.49 system-ui,sans-serif;margin:0}section{break-before:page}section:first-child{break-before:auto}section.cover h1{font-size:49pt}section.cover img{height:auto;width:100%}section.cover p{font:18pt/1.35 Georgia}i,b,.tag{color:#935c2c}b,.tag{font:600 10pt/1.5 monospace;letter-spacing:1.3px;text-transform:uppercase}h1,h2,h3{font:400 30pt/1.11 Georgia;letter-spacing:-.6pt;margin:14pt 0 12pt;break-after:avoid}h2{font-size:21pt}h3{font-size:15pt}p,li{widows:3;orphans:3;overflow-wrap:anywhere}li{padding-left:3pt;margin:4pt 0}div>a{font:17pt Georgia}div>p{margin:1mm 0 4mm}a{color:#0c6859;text-underline-offset:2pt}pre{white-space:pre-wrap;overflow-wrap:anywhere;padding:10pt;background:#edf2e8;break-inside:avoid}code{font:9pt/1.33 monospace}blockquote{border-left:2pt solid #986333;padding-left:12pt;margin:0}table{border-collapse:collapse;text-align:left;font-size:9.5pt}tr{break-inside:avoid}td,th{border-bottom:1px solid #bccabc;padding:6pt;vertical-align:top}th{background:#e6ecdd}"""
data=f'<!doctype html><meta charset="utf-8"><title>Fieldwork • The studio handbook</title><style>{css}</style>'+home+part+body
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/opt/google/chrome/chrome',headless=True,args=['--disable-gpu'])
 p=b.new_page();p.set_content(data)
 p.pdf(path=str(root/'Studio-Handbook.pdf'),format='A4',display_header_footer=True,print_background=True,prefer_css_page_size=True,header_template='<div></div>',footer_template='<div style="font:9px sans-serif;color:#40554e;width:100%;margin:0 19mm;display:flex;justify-content:space-between"><span>FIELDWORK    /    STUDIO HANDBOOK</span><span class="pageNumber"></span></div>')
 b.close()
