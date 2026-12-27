/** Print a replayable comparison. Redirect stdout to a fresh file for each run. */
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {strict as assert} from 'node:assert';
import geometry from './core.js';

const read = name =>readFileSync(new URL(name,import.meta.url));
const data = process.argv[2] ? readFileSync(process.argv[2]) : read('sample.geojson');
const config=JSON.parse(read('settings.json'));
const g=geometry(config);
const lines=g.parseGeoJSON(JSON.parse(data),'Imported line',!process.argv[2]);
const digest=input=>createHash('sha256').update(input).digest('hex');
const {widths,heights,maxErrorPx,maxLengthLoss}=config.bounds;
assert.ok(maxErrorPx>0 && maxLengthLoss>=0 && maxLengthLoss<1);
assert.ok(widths.length && heights.length);
const runs=[];
for(const line of lines) {
  for(const width of widths)for(const height of heights) {
    assert.ok(width>0 && height>0);
    const scale=g.fit(line,width,height);
    const {indices,trials}=g.optimize(line,scale);
    assert.equal(indices[0],0);
    assert.equal(indices.at(-1),line.points.length-1);
    assert.ok(indices.every((k,i)=>!i||k>indices[i-1]));
    assert.ok(trials.at(-1).verified);
    const stride=(line.points.length-1)/(indices.length-1);
    const evenlySpaced=indices.map((_,i)=>Math.round(i*stride));
    runs.push({line:line.name,width,height,original:line.points.length,meters:line.total,
      trials,uniform:g.evaluate(line,scale,evenlySpaced),chosen:trials.length-1});
  }
}
const sum=key=>runs.reduce((s,r)=>s+key(r),0);
const max=key=>Math.max(...runs.map(key));
const selected=r=>r.trials[r.chosen];
const summary={
  lines:lines.length,cases:runs.length,initialWithinBounds:sum(r=>+r.trials[0].verified),
  uniformWithinBounds:sum(r=>+r.uniform.verified),selectedWithinBounds:sum(r=>+selected(r).verified),
  maximumErrorPx:max(r=>selected(r).errorPx),maximumLoss:max(r=>selected(r).loss),
  uniformMaximumErrorPx:max(r=>r.uniform.errorPx),
  totalOriginalVertices:sum(r=>r.original),totalDrawnVertices:sum(r=>selected(r).count)
};
const report={inputSha256:digest(data),kernelSha256:digest(read('core.js')),
  settingsSha256:digest(read('settings.json')),bounds:config.bounds,summary,runs};
console.log(JSON.stringify(report,null,2));
