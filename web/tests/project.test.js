import test from 'node:test'
import assert from 'node:assert/strict'
import { existsSync, readFileSync } from 'node:fs'
import { budget, gamesFrom, guidesFrom, project, root, stageOf, stages } from '../scripts/project.js'

const dataset = project()

test('each status row appears exactly once and keeps the recorded verdict', () => {
  const rows = readFileSync(root + 'STATUS.md', 'utf8')
    .split('\n')
    .filter((line) => /^\|[^|]+\|\s*[0-9a-f]{16}\s*\|/i.test(line))
  assert.equal(rows.length, dataset.games.length)
  assert.equal(dataset.games.filter((g) => g.passed).length, rows.filter((r) => r.includes('✅')).length)
  assert.equal(new Set(dataset.games.map((g) => g.name)).size, rows.length)
  assert.ok(dataset.games.length > 0)
  assert.ok(dataset.demos.every((d) => Number(d.fps) > 0))
})

test('dated recordings lead the playlist and each demo has a game and poster', () => {
  const titles = new Set(dataset.games.map((g) => g.name))
  let previous = '9999-12-31'
  for (const demo of dataset.demos) {
    assert.ok(titles.has(demo.name), demo.name)
    assert.ok(existsSync(root + 'demos/thumbs/' + demo.file + '.jpg'), demo.file)
    assert.ok((demo.date || '') <= previous)
    previous = demo.date || ''
  }
  assert.ok(dataset.demos.some((d) => d.date))
})

test('the dashboard includes the current status update', () => {
  const status = readFileSync(root + 'STATUS.md', 'utf8')
  const line = status.split('\n').find((row) => row.startsWith('**Right now '))
  assert.ok(dataset.latest)
  const content = line.slice(line.indexOf('** ', 2) + 3).replace(/\[([^\]]+)\]\([^)]+\)/g, '$1').replace(/[*`]/g, '').trim()
  assert.ok(content.startsWith(dataset.latest))
})

test('chart buckets preserve the worst frame of each example run', () => {
  const runs = dataset.games.map((g) => g.run).filter(Boolean)
  assert.ok(runs.length > 0)
  for (const { file, peaks } of runs) {
    const { frametimes_ms } = JSON.parse(readFileSync(root + 'results/' + file, 'utf8'))
    assert.equal(Math.max(...peaks), +Math.max(...frametimes_ms).toFixed(2))
    assert.ok(peaks.length <= 144)
  }
})

test('the Breath of the Wild sample is the 15-minute hot soak with its p95', () => {
  const { run } = dataset.games.find((g) => g.name === 'The Legend of Zelda: Breath of the Wild')
  const raw = JSON.parse(readFileSync(root + 'results/' + run.file, 'utf8'))
  assert.match(run.file, /^bench-botw-hot-np168b-p99e-soak15m-\d+\.json$/)
  assert.deepEqual([run.seconds, run.avg, run.p95, run.p99], [Math.round(raw.seconds), raw.fps_avg, raw.ft_ms_p95, raw.ft_ms_p99])
  for (const g of dataset.games) if (g.run && !('ft_ms_p95' in JSON.parse(readFileSync(root + 'results/' + g.run.file, 'utf8')))) assert.equal(g.run.p95, undefined, g.name)
})

test('scene-specific rates and new titles survive a refresh', () => {
  const status = `
| Mario Kart 8 Deluxe | 0100152000022000 | ok | 🟠 **ghost replay 59.0–59.9; Grand Prix 47–52** | Grand Prix race | |
| Extra game | 0100000000000000 | ok | ✅ | field **59.9** | |
| Multi | 0100000000000001 | ok | ⚠️ | sample | |`
  const summary = `
### Still being worked on
| Mario Kart 8 Deluxe | **28–47** in a race | 60 | Rendering fixed |
| Multi | **30** in the menu, **~24.5** in town (was ~20–23) | 30 | Runs slowly |`
  const [race, added, multi] = gamesFrom(status, summary)
  assert.equal(race.fps, '47–52')
  assert.equal(race.passed, false)
  assert.equal(added.fps, '59.9')
  assert.equal(added.passed, true)
  assert.equal(multi.fps, '~24.5')
  assert.equal(multi.target, 30)
  assert.throws(() => gamesFrom('', summary), /STATUS/)
})

test('approximate Grand Prix rates take precedence over the replay and the older summary', () => {
  const status = '| Mario Kart 8 Deluxe | 0100152000022000 | ok | 🟠 **ghost replay 58.3–59.9, Grand Prix ~51** | Race 1 | |'
  const readme = '| Mario Kart 8 Deluxe | **~60** in a replay, **47–49** in a race | 60 | Tuning |'
  const [race] = gamesFrom(status, readme)
  assert.equal(race.fps, '~51')
  assert.match(race.note, /ghost replay reaches 58.3–59.9/)
})

const stageKey = (game) => stages[stageOf(game)].key

test('stages follow p90 within the frame budget and need every earlier stage', () => {
  const run = (p90) => ({ p90 })
  const soak = (p90, minuteP90s) => ({ p90, minuteP90s })
  const guide = { release: 'kit' }
  assert.equal(stageKey({ passed: false, target: 60, fps: '—' }), 'untested')
  assert.equal(stageKey({ passed: true, target: 30, fps: '29.8', run: run(49.98) }), 'progress')
  assert.equal(stageKey({ passed: false, target: 60, fps: '55', run: run(33.3) }), 'progress')
  assert.equal(stageKey({ passed: true, target: 60, fps: '59.9', run: run(16.69) }), 'short')
  assert.equal(stageKey({ passed: true, target: 30, fps: '30', run: run(33.37) }), 'short')
  assert.equal(stageKey({ passed: true, target: 60, run: run(16.67), soak: soak(16.67) }), 'soak')
  assert.equal(stageKey({ passed: true, target: 60, run: run(16.67), soak: soak(16.9) }), 'short')
  // The hour's p90 is not enough: at least 90% of its minutes must be within budget too.
  const minutes = (ok, slow) => [...Array(ok).fill(16.67), ...Array(slow).fill(33.32)]
  assert.equal(stageKey({ passed: true, target: 60, run: run(16.67), soak: soak(16.68, minutes(54, 6)), guide }), 'guide')
  assert.equal(stageKey({ passed: true, target: 60, run: run(16.67), soak: soak(16.68, minutes(45, 15)), guide }), 'short')
  assert.equal(stageKey({ passed: true, target: 60, run: run(16.67), soak: soak(16.68, minutes(53, 7)) }), 'short')
  assert.equal(stageKey({ passed: true, target: 30, run: run(33.33), soak: soak(33.33), guide }), 'guide')
  // A guide without a passing soak does not skip the soak stage.
  assert.equal(stageKey({ passed: true, target: 30, run: run(33.33), guide }), 'short')
  assert.equal(stageKey({ passed: true, target: 'Native', fps: '30 / ~15' }), 'short')
  assert.ok(budget(60) > 16.69 && budget(60) < 16.9)
  assert.ok(budget(30) > 33.37 && budget(30) < 33.7)
})

test('published guides and one-hour soaks set the stage of the live dataset', () => {
  const stage = (name) => stages[dataset.games.find((g) => g.name === name).stage].key
  assert.equal(stage('The Legend of Zelda: Breath of the Wild'), 'guide')
  assert.equal(stage('Metroid Prime Remastered'), 'guide')
  assert.equal(stage('Mario Kart 8 Deluxe'), 'guide')
  // Mario Kart's Sport-fan hours held p90 in 45, 55 and 53 of 60 minutes; the fan-at-100% hours in 59 and 60.
  // The newest recorded hour counts.
  assert.equal(dataset.games.find((g) => g.name === 'Mario Kart 8 Deluxe').soak.minutesOk, 60)
  assert.equal(dataset.games.find((g) => g.name === 'Mario Kart 8 Deluxe').soak.setting, 'fan at 100% (Custom)')
  assert.equal(stage('The Legend of Zelda: Tears of the Kingdom'), 'progress')
  for (const g of dataset.games) {
    if (g.soak) assert.ok(g.soak.minutes >= 58 && g.soak.p90 > 0, g.name)
    if (g.stage >= 3) assert.ok(g.soak, g.name)
    if (g.stage === 4) assert.ok(g.guide?.url.startsWith('https://github.com/'), g.name)
  }
  assert.equal(dataset.stages.length, 5)
})

test('guide rows need a page and a release link', () => {
  const head = '| Game | Guide | Release | Published |\n|---|---|---|---|\n'
  const guides = guidesFrom(head + '| Game A | [Setup](setup.md) | [kit-1](https://github.com/x/y/releases/tag/kit-1) | 2026-12-20 |')
  assert.deepEqual(guides.get('Game A'), { page: 'docs/setup.md', release: 'kit-1', url: 'https://github.com/x/y/releases/tag/kit-1', date: '2026-12-20' })
  assert.throws(() => guidesFrom(head + '| Game A | setup | kit | 2026-12-20 |'), /Invalid guide/)
})
