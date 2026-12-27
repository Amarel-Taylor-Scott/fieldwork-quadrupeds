// Procedural ink drawing. No model, images or fonts are loaded.
const illustration=(()=>{
  const {art,grid,movie}=settings
  const ink='#183d31', paper='#f6f0e1', brick='#b65035'
  const smooth=x=>{ x=Math.max(0,Math.min(1,x)); return x*x*(3-2*x) }
  const wave=(x,a,b)=>smooth((x-a)/(b-a))
  const text=(c,label,x,y,font,color=ink,align='center')=>{
    c.fillStyle=color;c.font=font;c.textAlign=align;c.textBaseline='middle';c.fillText(label,x,y)
  }
  function line(c,x1,y1,x2,y2,color,width=1){
    c.beginPath();c.moveTo(x1,y1);c.lineTo(x2,y2);c.lineWidth=width;c.strokeStyle=color;c.stroke()
  }
  function hash(v) {
    let a=Math.imul(v^art.seed,0x45d9f3b)
    a=Math.imul(a^(a>>>16),0x45d9f3b)
    return ((a^(a>>>16))>>>0)/4294967296
  }
  function leaf(c,palette,n,stage) {
    c.save()
    c.rotate(hash(n)*Math.PI*2)
    c.lineJoin='round'
    for(const [level,layer] of art.layers.entries()){
      const open=wave(stage,layer.start,layer.finish)
      if(!open)continue
      const length=layer.length*Math.sqrt(open)
      const leaves=Math.max(2,Math.ceil(layer.count*open))
      for(let i=0;i<leaves;i++){
        c.save()
        const seed=n+17*i+37*level, dir=hash(seed)
        c.rotate(i*Math.PI*2/layer.count + level*2.4 + dir*.28)
        const radius=length*(.87+.13*dir)
        c.scale(radius,radius)
        c.beginPath()
        c.moveTo(0,.05)
        c.bezierCurveTo(-.01,-.08,-.38,-.29,-.30,-.49)
        c.bezierCurveTo(-.45,-.57,-.42,-.74,-.30,-.78)
        c.bezierCurveTo(-.38,-.93,-.18,-.96,-.10,-.92)
        c.bezierCurveTo(-.04,-1.04,.14,-1,.17,-.89)
        c.bezierCurveTo(.30,-.94,.46,-.78,.33,-.69)
        c.bezierCurveTo(.44,-.59,.35,-.43,.26,-.43)
        c.quadraticCurveTo(.27,-.27,0,.05)
        c.fillStyle=palette[level+1];c.fill()
        c.strokeStyle=palette[0];c.lineWidth=.033;c.stroke()
        c.beginPath();c.moveTo(0,0);c.quadraticCurveTo(.12,-.43,-.02,-.91)
        c.quadraticCurveTo(.28,-.57,0,0)
        c.fillStyle=palette[level+2];c.fill()
        c.strokeStyle=palette[level+2];c.lineWidth=.026;c.stroke()
        for(const k of [-1,1]) {
          line(c,.05,-.38,k*.19,-.57,palette[level+2],.019)
          line(c,.04,-.59,k*.23,-.76,palette[level+2],.019)
        }
        c.restore()
      }
    }
    c.restore()
  }

  function hatch(c,x,y,w,h,tone,stroke) {
    c.save()
    c.fillStyle=tone;c.fillRect(x,y,w,h)
    c.beginPath();c.rect(x,y,w,h);c.clip()
    for(let i=-h;i<w;i+=14) line(c,x+i,y+h,x+i+h,y,stroke,2)
    c.restore()
  }

  function draw(c,d,plan,stage,style,showDiscs) {
    const palette=art.palettes[style],{w,h,r,a,b,reach,access}=d
    const scale=Math.min((art.size-160)/w,(art.height-146)/h)
    const W=w*scale,H=h*scale,R=r*scale, left=(art.size-W)/2,top=(art.height-H)/2
    c.save()
    c.translate(left,top)
    c.fillStyle='#b7a581';c.fillRect(-12,-6,W+30,H+29)
    c.fillStyle='#905d3d';c.fillRect(-14,-14,W+28,H+28)
    c.fillStyle='#cb9461';c.fillRect(-11,-11,W+22,H+22)
    c.fillStyle='#432d24';c.fillRect(-3,-3,W+6,H+6)
    c.fillStyle='#664638';c.fillRect(0,0,W,H)
    for(const x of [-7,W+7])for(const y of [-7,H+7]){
      c.beginPath(); c.arc(x,y,2.6,0,Math.PI*2);c.fill()
    }
    for(let i=0;i<W*H/200;i++){
      const x=hash(i*23)*W,y=hash(31*i)*H
      line(c,x,y,x+3,y+(hash(i)-.5)*5,i%3?'#815e48':'#49342b',2.5)
    }
    const start=access==='front'?0:Math.min(reach,h), end=access==='back'?h:Math.max(0,h-reach)
    if(start<end) hatch(c,0,start*scale,W,(end-start)*scale,'#444342','#636062')
    if(b>a) {
      const gap=(b-a)*scale
      hatch(c,a*scale,0,gap,H,'#e3c38e','#d6ae72')
      if(gap>30 && H>158){
        c.save()
        c.translate((a+b)*scale/2,H/2)
        c.rotate(-Math.PI/2)
        text(c,(b-a)/grid.unit+' in clear',0,0,'bold 24px monospace','#573319')
        c.restore()
      }
    }
    // Dimension lines stay outside the measured rectangle.
    const lengthText=w/grid.unit+' in', heightText=h/grid.unit+' in'
    for(const [m,label,vertical] of [[W,lengthText,false],[H,heightText,true]]) {
      c.save()
      if(vertical){c.translate(0,H);c.rotate(-Math.PI/2)}
      if(m>180){
        line(c,0,-41,m/2-66,-41,ink,1.7);line(c,m/2+66,-41,m,-41,ink,1.7)
        for(const x of [0,m])line(c,x,-48,x,-34,ink,2)
      }
      text(c,label,m/2,-41,'bold 26px monospace')
      c.restore()
    }
    for(const [x,y] of plan.points){
      c.save()
      c.translate(x*scale,y*scale)
      if(showDiscs) {
        c.beginPath();c.arc(0,0,R-.3,0,Math.PI*2)
        c.lineWidth=1.5;c.setLineDash([5,4]);c.strokeStyle='#f8db99ac';c.stroke();c.setLineDash([])
      }
      c.fillStyle='#38271d';c.beginPath();c.arc(1,2,Math.min(6,R/4),0,Math.PI*2);c.fill()
      c.fillStyle='#f8deb0';c.beginPath();c.arc(0,0,Math.min(4,R/5),0,Math.PI*2);c.fill()
      c.scale(R,R)
      leaf(c,palette,x+y*97,wave(stage,.10*hash(x+y),1))
      c.restore()
    }
    if(!plan.count){
      c.fillStyle=paper;c.fillRect(W/2-163,H/2-29,326,58)
      text(c,'No spots fit',W/2,H/2,'bold 28px monospace',brick)
    }
    c.restore()
  }

  function film(c,time,data){
    const {width,height,initial,cut,reveal,finish,seedSize}=movie
    const before=time<cut,plan=before?data.baseline:data.best
    const alpha=before?1-wave(time,initial,cut):wave(time,cut,reveal)
    const stage=seedSize+(1-seedSize)*wave(time,reveal,finish)
    c.fillStyle=paper;c.fillRect(0,0,width,height)
    text(c,'F I E L D W O R K    /    G A R D E N',60,54,'bold 22px sans-serif',ink,'left')
    text(c,'LEAF LETTUCE    /    '+data.d.s/grid.unit+' IN SPACING',width-60,54,'bold 21px monospace',ink,'right')
    line(c,60,95,width-60,95,ink,2)
    c.save()
    c.globalAlpha=alpha
    text(c,before?'A square grid':'Stagger the rows',60,160,'italic 69px Georgia, serif',ink,'left')
    text(c,plan.count+' spots',width-60,161,'bold 52px Georgia, serif',brick,'right')
    c.translate(width/2,480);c.scale(.83,.83);c.translate(-art.size/2,-art.height/2)
    draw(c,data.d,plan,stage,'woodcut',stage<1)
    c.restore()
    text(c,'Illustrative growth',60,height-45,'italic 26px Georgia, serif',ink,'left')
    text(c,'The centre strip stays clear.',width-60,height-45,'24px sans-serif',ink,'right')
  }
  return {draw,film}
})()
