import assert from 'node:assert/strict'
import test from 'node:test'
import { readFileSync, existsSync } from 'node:fs'
import { project, root } from '../scripts/project.js'

const base = root + 'results/mali-r56p0/'
const samples = JSON.parse(readFileSync(base + 'index.json', 'utf8'))
const names = new Set(project().games.map((g) => g.name))
const ids = new Map(readFileSync(root + 'STATUS.md', 'utf8').split('\n')
  .filter((line) => /^\|[^|]+\|\s*0100[\da-f]{12}\s*\|/i.test(line))
  .map((line) => line.split('|').slice(1, 3).map((value) => value.trim())))

test('Mali samples have matching driver reports and raw timing evidence', () => {
  assert.ok(samples.length)
  assert.equal(new Set(samples.map((r) => r.key)).size, samples.length)
  for (const r of samples) {
    assert.ok(names.has(r.name), r.name)
    assert.match(r.key, /^[a-z0-9-]+$/)
    const e = JSON.parse(readFileSync(base + r.key + '.json', 'utf8'))
    assert.equal(e.game, r.name)
    assert.equal(e.scene, r.scene)
    assert.equal(e.driver, 'Mali-G77 56.0.0')
    assert.equal(e.titleId, ids.get(r.name)?.toUpperCase(), r.name)
    if (r.framesAvailable) assert.ok(existsSync(base + r.key + '.jpg'))
    if (!e.measurement) {
      assert.equal(r.fps_avg, undefined)
      assert.ok(!['Gameplay', 'Intro', 'Menu'].includes(r.kind))
      continue
    }
    const m = e.measurement
    for (const k of ['fps_avg', 'ft_ms_p99', 'fps_1pct_low', 'seconds', 'gpu_load_pct_avg'])
      assert.equal(m[k], r[k], r.key + ' ' + k)
    assert.equal(m.frames, m.frametimes_ms.length)
    const elapsed = m.frametimes_ms.reduce((a, b) => a + b, 0)
    assert.ok(Math.abs(m.frames * 1000 / elapsed - r.fps_avg) < 0.01)
    assert.ok(existsSync(base + r.key + '.jpg'))
  }
})
