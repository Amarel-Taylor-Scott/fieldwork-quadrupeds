// Run with node check.js. The verifier uses exported inches independently
// of the search's integer placement and reach functions.
const assert = require('node:assert/strict')
const {createHash} = require('node:crypto')
const {input,solve,csv,candidates}=require('./layout')
const {examples,fields,grid}=require('./settings')
const tolerance=Number.EPSILON * Math.max(fields.height.max, fields.width.max)
function verify(v,plan) {
  const points=csv(plan.points).trim().split(/\r?\n/).slice(1)
    .map(line=>line.split(',').slice(1).map(Number))
  assert.equal(points.length,plan.count)
  const half=v.spacing/2, start=v.offset*(v.width-v.gap)/fields.offset.max
  for (const [i,[x,y]] of points.entries()) {
    assert(Math.min(x,y,v.height-y,v.width-x)+tolerance>=half,'edge')
    if(v.gap>0) assert(Math.abs(x-(start+v.gap/2))+tolerance>=half+v.gap/2,'clear strip')
    const distances={back:y,front:v.height-y,both:Math.min(v.height-y,y)}
    assert(distances[v.access]<=v.reach+tolerance,'reach')
    for(let j=0;j<i;j++){
      const [a,b]=points[j]
      assert((x-a)**2+(y-b)**2+tolerance*v.spacing>=v.spacing**2,'overlap')
    }
  }
}
function inspect(example) {
  const v=input(example.edits), run=solve(v)
  const {d,best,baseline,attempts,history,maxima}=run
  const signature=plan=>createHash('sha256').update(csv(plan.points)).digest('hex')
  assert.equal(signature(solve(Object.fromEntries(Object.entries(v).reverse())).best),signature(best))
  let n=0, high=0
  for (const candidate of candidates(d)) {
    verify(v,candidate)
    n++
    high=Math.max(high,candidate.count)
  }
  assert.equal(n,attempts)
  assert.equal(high,best.count)
  assert(best.count>=baseline.count)
  return {name:example.name,inputs:v,attempts,baseline:baseline.count,best:best.count,
    gain:best.count-baseline.count,maxima,history,csvSHA256:signature(best)}
}
for(const invalid of [{gap:32,width:12},{spacing:0},{width:Infinity},{width:NaN},{height:41.5},{access:'sideways'},{reach:null}]) {
  assert.throws(()=>solve(invalid),RangeError)
}
const {unit}=grid
assert.throws(()=>verify(input(),{points:[[unit,unit]],count:1}),/edge/)
assert.throws(()=>verify(input(),{points:[[56*unit,4*unit]],count:1}),/clear strip/)
assert.throws(()=>verify(input({access:'front'}),{points:[[4*unit,4*unit]],count:1}),/reach/)
assert.throws(()=>verify(input(),{points:[[4*unit,4*unit],[11*unit,4*unit]],count:2}),/overlap/)
const results=examples.map(inspect)
assert.deepEqual(results.map(r=>[r.baseline,r.best]),[[50,60],[72,72],[20,30],[8,14],[9,9],[0,0]])
console.log(JSON.stringify({kind:'Internal geometry checks on example inputs',results},null,2))
