import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { models } from '../src/fitted.mjs'
import { edit, endpoint } from '../src/coefficients.mjs'

const read = path => JSON.parse(readFileSync(new URL(path, import.meta.url), 'utf8'))
const plan = read('../config/forecast.json')
const report = read('../studies/forecast.json')
const tolerance = 10 ** -plan.digits
const scales = (model, factor) => Object.fromEntries(model.features.map(name => [name, factor]))
const close = (value, expected) => assert.ok(Math.abs(value - expected) <= tolerance,
  `Expected ${expected} within one published rounding unit, got ${value}`)
const samePosition = (point, expected) => {
  assert.equal(point.length, expected.length)
  point.forEach((x, axis) => close(x, expected[axis]))
}

test('Each editable fit belongs to the frozen selection and its stated input set', () => {
  assert.deepEqual(Object.keys(models).map(Number), plan.horizons)
  for (const choice of report.selection.chosen) {
    const model = models[choice.frames]
    assert.equal(model.frames, choice.frames)
    assert.equal(model.selection, report.selectionSha256)
    assert.deepEqual(model.families, plan.families)
    assert.deepEqual(model.features, plan.features[choice.packet])
    assert.equal(model.coefficients.length, model.features.length + 1)
  }
})

for (const {frames, rows, count, maePx} of report.horizons) {
  const model = models[frames]
  test(`At +${frames}, the fit and mean shift reproduce every stored endpoint and score`, () => {
    const fitted = edit(model, scales(model, 1))
    const meanShift = edit(model, scales(model, 0))
    assert.equal(rows.length, count)
    for (const [version, method] of [[fitted, 'learned'], [meanShift, 'drift']]) {
      let sum = 0
      for (const row of rows) {
        const {start, previous, leg, age} = row
        // Do not expose the target or any saved prediction to the evaluator.
        const point = endpoint(version, {start, previous, leg, age})
        samePosition(point, row[method])
        sum += Math.hypot(...point.map((v, i) => v - row.actual[i]))
      }
      close(sum / count, maePx[method])
    }
  })

  test(`At +${frames}, each input changes only its own coefficients and reset is exact`, () => {
    const original = structuredClone(model)
    assert.deepEqual(edit(model, {}), original)
    for (const [index, name] of model.features.entries()) {
      const reverse = edit(model, {[name]: -1})
      const muted = edit(model, {[name]: 0})
      reverse.coefficients.forEach((vector, i) => {
        const baseline = original.coefficients[i]
        assert.deepEqual(vector, i === index + 1 ? baseline.map(v => -v) : baseline)
        assert.notStrictEqual(vector, model.coefficients[i])
      })
      assert.ok(rows.some(row => endpoint(reverse, row).some((v, i) =>
        Math.abs(v - endpoint(model, row)[i]) > tolerance)))
      for (const row of rows) {
        const a = endpoint(model, row), b = endpoint(reverse, row)
        samePosition(endpoint(muted, row), a.map((v, i) => (v + b[i]) / 2))
      }
      assert.deepEqual(edit(reverse, {[name]: -1}), original)
      assert.deepEqual(edit(model, scales(model, 1)), original)
      assert.deepEqual(model, original)
    }
  })
}

test('Nonfinite values and strings cannot silently become weight edits', () => {
  for (const model of Object.values(models)) {
    for (const scale of [NaN, Infinity, -Infinity, '0']) {
      assert.throws(() => edit(model, {[model.features[0]]: scale}), /Invalid weight scale/)
    }
  }
})
