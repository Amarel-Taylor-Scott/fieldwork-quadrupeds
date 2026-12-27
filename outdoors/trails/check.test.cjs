const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const settings=require('./settings.json');
const g=require('./core.js')(settings);
const input=JSON.parse(fs.readFileSync(__dirname+'/sample.geojson','utf8'));
const lines=g.parseGeoJSON(input,'',true);
const near=(a,b,epsilon=1e-7)=>assert.ok(Math.abs(a-b)<epsilon,a+' vs '+b);

test('Archived lines match source IDs, terrain lengths and raw endpoints',()=>{
  const manifest=require('./sources.json');
  assert.deepEqual(lines.map(l=>l.source),manifest.lines.ids);
  for(const [i,l] of lines.entries()){
    const f=input.features[i];
    assert.equal(f.geometry.coordinates.length,f.properties.terrain_m.length);
    assert.ok(l.hasZ && l.total>0);
    for(const fraction of [0,1]){
      const index=fraction?-1:0;
      const p=g.sample(l,fraction);
      const [lon,lat]=f.geometry.coordinates.at(index);
      near(p.lon,lon);near(p.lat,lat);
      near(p.z,f.properties.terrain_m.at(index));
    }
  }
});

test('Arc length controls interpolation even with uneven point spacing',()=>{
  const l=g.line([[0,0,0],[1,0,50],[10,0,140]],'Test');
  near(l.total,Math.PI*settings.geodesy.meanRadius/18);
  near(g.sample(l,0.5).lon,5);
  near(g.sample(l,0.5).z,90);
  near(g.sample(l,-1).s,0);near(g.sample(l,5).s,l.total);
});
test('Short crossing at the antimeridian, reverse order, duplicate locations',()=>{
  const a=[179,0], b=[-179,0];
  const t=g.line([a,a,b],'test'), u=g.line([b,a],'test');
  near(t.total,u.total);near(t.total,Math.PI*settings.geodesy.meanRadius/90);
  assert.equal(t.points.length,2);
  assert.throws(()=>g.line([[180,0],[-180,0]],'same meridian'));
  near(Math.abs(g.sample(t,0.5).lon),180);
  assert.ok(t.maxX-t.minX < 225000);
});
test('A MultiLineString and collection stay separate and missing heights stay missing',()=>{
  const lines=g.parseGeoJSON({type:'GeometryCollection',geometries:[
    {type:'MultiLineString', coordinates:[[[0,0,7],[1,0]],[[130,4],[131,4]]]},
    {type:'Point',coordinates:[0,0]}]},'fixture');
  assert.equal(lines.length,2);assert.ok(lines[1].total<120000);
  assert.equal(g.sample(lines[0],0.6).z,null);
});
test('Reject invalid coordinates, collapsed lines, and unsupported coordinate systems',()=>{
  for(const c of [[],[[0,0]],[[1,0],[1,0]],[[0,0],[900,20]],[[1,2],[3,90]],
    [[0,null],[1,1]],[[0,'2'],[1,1]],[[0,2,null],[1,1,Infinity]]])
    assert.throws(()=>g.line(c,'fixture'));
  assert.throws(()=>g.parseGeoJSON({type:'Point',coordinates:[1,2]}));
  assert.throws(()=>g.parseGeoJSON({type:'LineString',crs:{properties:{name:'EPSG:3857'}},coordinates:[[0,1],[0,2]]}));
});
test('Refinement preserves a reversal, a closed loop and corners on every archive line',()=>{
  const switchback=g.line([[0,0],[1,0],[0,0],[1,0]],'test');
  const loop=g.line([[0,0],[0,1],[1,1],[0,0]],'test');
  for(const l of [...lines,switchback,loop]){
    const scale=g.fit(l,840,720);
    const run=g.optimize(l,scale);
    assert.deepEqual(run,g.optimize(l,scale));
    const selected=run.trials.at(-1);
    assert.ok(selected.verified);
    assert.ok(selected.loss<=settings.bounds.maxLengthLoss);
    assert.ok(selected.errorPx<=settings.bounds.maxErrorPx);
    assert.equal(run.indices.at(-1),l.points.length-1);
    assert.equal(run.indices[0],0);
  }
  assert.equal(g.optimize(switchback,g.fit(switchback,100,100)).indices.length,4);
});
