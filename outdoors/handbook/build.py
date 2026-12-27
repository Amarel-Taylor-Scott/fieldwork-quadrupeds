"""Build HTML pages and a reproducible worksheet pack from this folder."""
import json,re,zipfile,html
from pathlib import Path
from markdown_it import MarkdownIt
here=Path(__file__).resolve().parent
books=json.loads((here/'catalog.json').read_text())
md=MarkdownIt('commonmark',{'html':False}).enable('table')
e=html.escape
labels={'discovery':'Customer interview','pilot':'Paid pilot scope','estimate':'Effort estimate','handoff':'Company handoff','operating-review':'Operating review','asset-handoff':'Asset delivery','paired-study':'Experiment record','release':'Release checks','review':'Paired video review'}
templates=sorted((here/'templates').glob('*.*'))
with zipfile.ZipFile(here/'worksheets.zip','w') as z:
 for f in templates:
  zi=zipfile.ZipInfo('Fieldwork/'+f.name)
  z.writestr(zi,f.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
def link(f):
 return f'<a download href="templates/{f.name}">{e(labels[f.stem])} ↓</a>'
def write(name,title,desc,body):
 page=f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)} · Fieldwork</title><meta name="description" content="{e(desc)}"><link rel="stylesheet" href="style.css"></head>
<body><header><a class="brand" href="index.html"><svg viewBox="0 0 45 36" aria-hidden="true"><path d="M3 25 Q9 18 16 6 Q21-2 28 10 L41 26 Q44 35 31 32 Q20 29 13 32 Q-1 35 3 25ZM10 24 Q14 20 19 11 Q21 7 25 14 L34 25 Q36 29 27 23 Q20 19 14 25ZM17 22 L22 16 L27 23 Z"/></svg>Fieldwork</a>
<nav><a href="index.html#chapters">Chapters</a><a href="brief.html">Brief builder</a><a href="index.html#worksheets">Worksheets</a><a href="../river/index.html">3D studio ↗</a></nav></header>
<main>{body}</main><footer><a href="../index.html">Fieldwork Outdoors</a><a href="https://github.com/Amarel-Taylor-Scott/fieldwork-quadrupeds/tree/main/outdoors/handbook">Read the source ↗</a></footer></body></html>'''
 (here/(name+'.html')).write_text(page)
entries=''
for i,(name,title,desc,template) in enumerate(books):
 text=(here/(name+'.md')).read_text()
 entries+=f'<a class="entry" href="{name}.html"><span class="num">{i+1:02}</span><span><strong>{e(title)}</strong><small>{e(desc)}</small></span><span aria-hidden="true">↗</span></a>'
 side=''.join(f'<a href="{k}.html" '+('aria-current="page"' if name==k else '')+f'><span>{j+1:02}</span>{e(t)}</a>' for j,(k,t,*_) in enumerate(books))
 rendered=md.render(text).replace('<table>','<div class="scroll" role="region" aria-label="Comparison" tabindex="0"><table>').replace('</table>','</table></div>')
 rendered=re.sub('href="([a-z]+)\\.md"',r'href="\1.html"',rendered)
 other=books[i+1][:2] if i+1<len(books) else ('brief','Write a brief')
 end=f'<div class="links end"><a class="cta" href="{other[0]}.html">{e(other[1])} →</a>'+(link(here/'templates'/template) if template else '')+'<button onclick="window.print()">Print chapter</button></div>'
 write(name,title,desc,f'<div class="reading"><aside aria-label="Chapters"><a class="tag" href="index.html">Studio handbook</a>{side}</aside><article><span class="tag">Chapter {i+1:02} / {len(books):02}</span>{rendered}{end}</article></div>')
links=''.join(link(t) for t in templates)
write('index','The studio handbook','A practical guide to starting and running a procedural animation studio. Work through real films, open models and field experiments.',f'''
<div class="hero"><div><span class="tag">Fieldwork / Studio handbook</span>
<h1>From a first brief<br> to a <em>working studio.</em></h1>
<p>Choose a pilot, make a film and hand over a model someone else can use. Follow one trout from its first swimming stroke to a finished cut.</p>
<div class="links"><a class="cta" href="startup.html">Start reading →</a><a href="brief.html">Build a project brief</a><a href="Studio-Handbook.pdf" download>PDF ↓</a></div></div>
<figure><a href="../river/compare/index.html"><img src="../river/cover.jpg" alt="A spotted rainbow trout swimming in a sunlit river"></a><figcaption>Practical exercise · <a href="../river/compare/index.html">What changes when the tail stops moving?</a></figcaption></figure></div>
<div class="heading" id="chapters"><h2>Eight field guides</h2><input aria-label="Filter chapters" placeholder="Filter chapters" type="search" id="search"></div>
<div class="list">{entries}</div><p hidden id="empty" role="status">No matching chapter. Try “studio”, “motion” or “sound”.</p>
<div id="worksheets" class="band"><span class="tag">Working files</span><h2>Take a worksheet</h2><p>Use one with a collaborator, or download the whole set. The estimates are editable examples. The worksheets contain no client data.</p>
<p><a class="cta" href="worksheets.zip" download>Save all {len(templates)} worksheets ↓</a></p><div class="index">{links}</div></div>
<script>document.querySelector('#search').oninput=event=>{{
 let count=0;const q=event.target.value.trim().toLowerCase();for(const entry of document.querySelectorAll('.entry')){{entry.hidden=!entry.textContent.toLowerCase().includes(q);if(!entry.hidden)count++}}
 document.querySelector('#empty').hidden=count>0
}}</script>''')
