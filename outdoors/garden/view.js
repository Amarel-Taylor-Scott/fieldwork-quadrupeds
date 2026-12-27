const byId=id=>document.getElementById(id)
const canvas=byId('drawing'), form=byId('inputs'), slider=byId('growth')
const {art,fields}=settings
canvas.width=art.size;canvas.height=art.height
slider.max=art.maxStage;slider.value=art.maxStage
byId('reference').href=settings.source
for(const [name,f] of Object.entries(fields)){
  const label=document.createElement('label')
  label.textContent=f.label+(f.unit?' ('+f.unit+')':'')
  const el=document.createElement(f.choices?'select':'input')
  el.name=name
  if(f.choices) for(const [id,description] of Object.entries(f.choices)) el.add(new Option(description,id))
  else {el.type='number';el.min=f.min;el.max=f.max;el.required=true}
  el.value=f.initial
  label.append(el);form.append(label)
}
let selected='best',result,frame
function redraw(){
  const c=canvas.getContext('2d')
  c.clearRect(0,0,canvas.width,canvas.height)
  illustration.draw(c,result.d,result[selected],slider.value/art.maxStage,byId('style').value,byId('show').checked)
}
function display(key){
  selected=key
  const {best,baseline,attempts,maxima}=result,plan=result[key],delta=best.count-baseline.count
  for(const k of ['best','baseline']) byId(k).setAttribute('aria-pressed',key===k)
  byId('count').textContent=plan.count
  byId('gain').textContent=key==='baseline'?
    'Starting square grid. The best plan fits '+best.count+'.':
    best.name+'. '+(delta?delta+' more than the starting grid of '+baseline.count+'.':'The starting grid tied for the highest count.')
  byId('report').textContent='We checked '+attempts+' layouts. Best counts by pattern were '+Object.entries(maxima).map(([name,count])=>count+' for '+name.toLowerCase()).join(', ')+'.'
  canvas.setAttribute('aria-label',plan.name+' with '+plan.count+' planting spots, '+result.d.s/settings.grid.unit+' inches apart or more.')
  redraw()
}
function solveInput(){
  const issue=byId('issue')
  try{
    const vals={}
    for(const el of form.elements) {
      if(!el.validity.valid) throw new Error(fields[el.name].label+' needs a whole number from '+el.min+' to '+el.max+'.')
      vals[el.name]=el.type==='number'?el.valueAsNumber:el.value
    }
    result=placement.solve(vals)
    issue.hidden=true;byId('download').disabled=false
    display(selected)
  }catch(e){
    issue.textContent=e.message+' Showing the previous plan.'
    issue.hidden=false;byId('download').disabled=true
  }
}
function pause(){
  cancelAnimationFrame(frame);frame=null;byId('animate').textContent='Play growth'
}
function play(){
  if(frame){pause();return}
  if(+slider.value===art.maxStage) slider.value=0
  const start=performance.now()-slider.value/art.maxStage*art.duration
  function draw(t) {
    slider.value=Math.max(0,Math.round((t-start)/art.duration*art.maxStage))
    redraw()
    if(+slider.value>=art.maxStage) pause()
    else frame=requestAnimationFrame(draw)
  }
  byId('animate').textContent='Pause growth'
  frame=requestAnimationFrame(draw)
}
byId('download').onclick=()=>{
  const target=document.createElement('a')
  target.href=URL.createObjectURL(new Blob([placement.csv(result[selected].points)],{type:'text/csv'}))
  target.download='positions-'+selected+'.csv'
  target.click()
  setTimeout(()=>URL.revokeObjectURL(target.href),0)
}
byId('reset').onclick=()=>{
  pause();slider.value=art.maxStage
  byId('style').selectedIndex=0;byId('show').checked=true
  for(const el of form.elements) el.value=fields[el.name].initial
  selected='best';solveInput()
}
form.onsubmit=e=>e.preventDefault()
form.oninput=solveInput
for(const key of ['best','baseline'])byId(key).onclick=()=>display(key)
byId('style').onchange=byId('show').onchange=redraw
byId('animate').onclick=play
slider.oninput=()=>{pause();redraw()}
solveInput()
