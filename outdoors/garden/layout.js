// A placement is an integer centre. All distances use the same units.
const placement = ((settings) => {
  const {fields,grid} = settings
  const {unit,patterns,phaseDivisions} = grid
  function input(edits={}) {
    const result={}
    for (const [k,f] of Object.entries(fields)) {
      const v = Object.hasOwn(edits,k) ? edits[k] : f.initial
      const valid = f.choices ? Object.hasOwn(f.choices,v) && typeof v==='string'
        : Number.isSafeInteger(v) && v>=f.min && v<=f.max
      if (!valid) throw new RangeError(f.label+' is outside the available settings.')
      result[k]=v
    }
    if(result.gap>result.width) throw new RangeError('The clear strip is wider than the bed.')
    return result
  }

  function bounds(values) {
    const v=input(values), w=v.width*unit, h=v.height*unit, s=v.spacing*unit, r=s/2
    const a=(v.width-v.gap)*unit*v.offset/fields.offset.max
    const b=a+v.gap*unit
    const reach=v.reach*unit
    return {w,h,s,r,a,b,reach,access:v.access}
  }

  // Keep the entire spacing disc inside the bed and out of the clear strip.
  // Reach is measured to the centre from the selected long edge(s).
  function fits({w,h,a,b,r,reach,access},x,y) {
    return x>=r && x<=w-r && y>=r && y<=h-r &&
      (a===b || x+r<=a || x-r>=b) &&
      ((access!=='front' && y<=reach) || (access!=='back' && h-y<=reach))
  }

  function pitch(s,shift) {
    if (!shift) return s
    // Round outward to keep diagonal neighbours at least one spacing apart.
    return Math.ceil(Math.sqrt(s*s-(s/2)**2))
  }

  function phases(step, extent, anchors) {
    const offsets=new Set([0,extent%step,Math.floor((extent%step)/2)])
    for(let i=1;i<phaseDivisions;i++) offsets.add(Math.floor(i*step/phaseDivisions))
    for(const p of anchors) offsets.add(((p%step)+step)%step)
    return [...offsets].filter(p=>p>=0 && p<step)
  }

  function* candidates(d) {
    const {s,w,h,r,a,b,reach}=d
    const X=[0,w-s], Y=[0,h-s,reach-r,h-reach-r]
    if(a!==b) X.push(a-s,b)
    for(const {name,shift,across} of patterns) {
      const jump=pitch(s,shift), u=across?h:w, v=across?w:h
      const along=phases(s,u-s,across?Y:X), between=phases(jump,v-s,across?X:Y)
      for(const dy of between) for(const dx of along) {
        const points=[]
        for(let j=0,y=r+dy;y<=v-r;j++,y+=jump) {
          const phase=shift && j%2 ? (dx+r)%s : dx
          for(let x=r+phase;x<=u-r;x+=s) {
            const left=across?y:x, top=across?x:y
            if(fits(d,left,top)) points.push([left,top])
          }
        }
        yield {name,dx,dy,jump,points,count:points.length}
      }
    }
  }

  // Including the baseline first and replacing it only on a strict gain
  // makes all ties reproducible. A finite search cannot prove optimality.
  function solve(values={}) {
    const d=bounds(values)
    let baseline=null,best=null,attempts=0
    const history=[], maxima={}
    for(const candidate of candidates(d)) {
      attempts++
      baseline ??= candidate
      maxima[candidate.name]=Math.max(maxima[candidate.name]??0,candidate.count)
      if (!best || candidate.count>best.count) {
        best=candidate
        history.push({attempt:attempts,name:best.name,count:best.count})
      }
    }
    return {d,baseline,best,attempts,maxima,history}
  }

  function csv(points) {
    const rows=points.slice().sort(([x,y],[a,b])=>y-b || x-a)
    return ['spot,from_left_in,from_top_in',...rows.map(([x,y],i)=>[i+1,x/unit,y/unit].join(','))].join('\r\n')+'\r\n'
  }
  return {input, bounds, fits, solve, csv, candidates}
})(typeof module !== 'undefined' ? require('./settings.js') : settings)
if (typeof module !== 'undefined') module.exports=placement
