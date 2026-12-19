import { readFileSync, readdirSync, existsSync } from 'node:fs'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import { activeSetting, optimizationsFrom } from './optimizations.js'

export const root = fileURLToPath(new URL('../../', import.meta.url))
const read = (path) => readFileSync(resolve(root, path), 'utf8')
const clean = (text) => text.replace(/[*`]/g, '').trim()
const rows = (text) =>
  text
    .split('\n')
    .filter((line) => line.startsWith('|'))
    .map((line) =>
      line
        .split('|')
        .slice(1, -1)
        .map((cell) => cell.trim()),
    )
const key = (name) => name.replace(/^The Legend of /, '').toLowerCase()

// Illustrative runs are intentionally named. A faster run may have been
// recorded with a broken renderer, lower resolution or a different scene.
const samples = {
  'Super Mario 3D World': 'w11-g77-4o',
  "Bowser's Fury": 'bf-5h-1',
  'Mario Kart 8 Deluxe': 'mkgp-np138-event-clean-b-r1',
  'ANIMAL WELL': 'animalwell-g77-3q',
  Celeste: 'celeste-g77-3q',
  'FINAL FANTASY IV': 'ff4-intro-g77-3q',
  'FINAL FANTASY VI': 'ff6-4o-battle',
  'Little Kitty, Big City': 'lkbc-4p-play',
  'Sea of Stars': 'sos-4r-play',
  'Stardew Valley': 'stardew-farm-g77-3q',
  'Super Mario Bros. Wonder': 'smbw45',
  'The Alto Collection': 'alto-adv-4t',
  "The Legend of Zelda: Link's Awakening": 'la-np162-rel-c-r2',
  Tinykin: 'tinykin-pg200-stock-walk',
  'Untitled Goose Game': 'goose-stockpin-2',
  'FINAL FANTASY I': 'ff1-map',
  'FINAL FANTASY II': 'ff2-town',
  'FINAL FANTASY III': 'ff3-cave',
  'FINAL FANTASY V': 'sv-1-ff5',
  'FINAL FANTASY VIII Remastered': 'ff8-field',
  'Cat Quest': 'sv-1-catq',
  BLANC: 'sv-5m-blanc',
  Hades: 'hades-upd9',
  'Hollow Knight: Silksong': 'silksong-5m-r1',
  'Kirby and the Forgotten Land': 'kirby45',
  'Super Mario Odyssey': 'sv-new2-smo',
  'Metroid Prime Remastered': 'mpr-np162-distinct-ta-rel-ball2',
  'The Legend of Zelda: Breath of the Wild': 'botw-hot-np168b-p99e-soak15m',
  'The Legend of Zelda: Tears of the Kingdom': 'totk-np46-knobs-b',
  'Paper Mario: The Origami King': 'pm-np162-x-c-walk',
  "Pokémon: Let's Go, Pikachu!": 'lgp-room',
  'Octopath Traveler': 'sv-1-octo',
  'Animal Crossing: New Horizons': 'acnh-island',
  'LEGO Horizon Adventures': 'lego-np162-rel-m',
}

function sampleRun(name, files) {
  const label = samples[name]
  if (!label) return
  const file = files.findLast(
    (f) => f.startsWith('bench-' + label + '-') && /^\d+\.json$/.test(f.slice(label.length + 7)),
  )
  if (!file) return
  const run = JSON.parse(read('results/' + file))
  if (!run.frametimes_ms?.length) return
  // Preserve hitches when compressing a multi-thousand frame run for the chart.
  const frames = run.frametimes_ms
  const width = Math.ceil(frames.length / 144)
  const peaks = []
  for (let n = 0; n < frames.length; n += width) {
    peaks.push(+Math.max(...frames.slice(n, n + width)).toFixed(2))
  }
  const sample = { file, label, peaks, seconds: Math.round(run.seconds), avg: run.fps_avg, p99: run.ft_ms_p99 }
  // Thermal steady-state runs also report p95; older 20-second runs do not.
  if (typeof run.ft_ms_p95 === 'number') sample.p95 = run.ft_ms_p95
  return sample
}

export function gamesFrom(status, readme, files = []) {
  const summary = new Map()
  let target = 0
  for (const line of readme.split('\n')) {
    if (line.startsWith('### ')) target = Number(line.match(/(30|60) fps/)?.[1] ?? 0)
    if (line.startsWith('## ')) target = 0
    if (!line.startsWith('|')) continue
    const [name, result, start, note] = rows(line)[0]
    if (!note || (!result?.includes('**') && !/native rates/i.test(result))) continue
    for (const title of name.split(' · ')) {
      const titles = title.startsWith('FINAL FANTASY I,')
        ? title
            .replace('FINAL FANTASY ', '')
            .split(', ')
            .map((n) => 'FINAL FANTASY ' + n)
        : [title]
      for (const item of titles)
        summary.set(key(item), {
          target: target || Number(start),
          result: clean(result),
          note: clean(note),
          grouped: name.includes(' · '),
        })
    }
  }
  const games = []
  for (const [name, id, , statusText, measurement] of rows(status)) {
    if (!/^[0-9A-F]{16}$/i.test(id)) continue
    const entry = summary.get(key(name))
    const passed = statusText.includes('✅')
    const detail = clean(measurement)
    const native = name === 'FINAL FANTASY VII'
    const target = native
      ? 'Native'
      : name === 'BLANC'
        ? 30
        : entry?.target || Number(statusText.match(/(?:of |native |cap )(30|60)/)?.[1]) || null
    let fps =
      entry?.grouped || !entry
        ? measurement.match(/\*\*(\d+(?:\.\d+)?)/)?.[1]
        : entry.result.match(/~?\d+(?:\.\d+)?(?:–\d+(?:\.\d+)?)?/g)?.[0]
    if (!fps && entry?.grouped) fps = entry.result
    let note = entry?.note
    const gp = clean(statusText).match(/Grand Prix (~?\d+(?:\.\d+)?(?:[–-]\d+(?:\.\d+)?)?)/)?.[1]
    if (gp) {
      fps = gp
      const ghost = clean(statusText).match(/ghost replay (~?\d+(?:\.\d+)?(?:[–-]\d+(?:\.\d+)?)?)/i)?.[1]
      note =
        'Grand Prix races with twelve karts run at ' +
        gp +
        ' FPS.' +
        (ghost ? ' The time-trial ghost replay reaches ' + ghost + ' FPS.' : '')
    } else if (!passed && entry?.result.includes(' in ')) {
      // A single headline rate can hide the expensive scene.
      fps = entry.result
        .split(' (was')[0]
        .match(/~?\d+(?:\.\d+)?(?:–\d+(?:\.\d+)?)?/g)
        ?.at(-1)
      note = entry.result + '. ' + entry.note
    }
    if (native) fps = '30 / ~15'
    const config = ['per-game-rp4', 'per-game']
      .map((dir) => 'configs/' + dir + '/' + id + '.ini')
      .find((file) => existsSync(resolve(root, file)))
    games.push({ name, passed, target, fps: fps || '—', note, detail, config, run: sampleRun(name, files) })
  }
  if (!games.length) throw Error('Cannot find game rows in STATUS.md')
  return games
}

export function demosFrom(markdown) {
  const demos = []
  for (const [name, path, , setup, rate, , scene] of rows(markdown)) {
    const file = path?.match(/\]\(([\w-]+)\.mp4\)/)?.[1]
    if (!file) continue
    if (!existsSync(resolve(root, 'demos/' + file + '.mp4'))) throw Error('Missing demo ' + file)
    const fps = clean(rate).match(/[\d.]+/)?.[0]
    const recorded = scene.match(/\. Recorded (\d{4}-\d{2}-\d{2})$/)
    const description = recorded ? scene.slice(0, recorded.index) : scene
    demos.push({ name: clean(name), file, setup: clean(setup), fps, scene: clean(description), date: recorded?.[1] })
  }
  if (!demos.length) throw Error('No recordings found in demos/README.md')
  // New rows are appended. Older, undated clips follow the dated recordings.
  return demos.reverse().sort((a, b) => (b.date || '').localeCompare(a.date || ''))
}

export function project() {
  const status = read('STATUS.md')
  const games = gamesFrom(status, read('README.md'), readdirSync(resolve(root, 'results')).sort())
  const demos = demosFrom(read('demos/README.md'))
  const inventory = read('configs/OPTIMIZATION_PROFILES.md')
  const snapshot = inventory.match(/^Eden RP4 (np\d+[a-z]?) · (\d{4}-\d\d-\d\d) · Global driver (.+)$/m)
  if (!snapshot) throw Error('Missing library settings header')
  const profiles = { build: snapshot[1], date: snapshot[2], driver: snapshot[3] }
  const saved = new Map(rows(inventory).slice(2).map(([name, driver, switches]) => [
    name, { driver, settings: switches === '—' ? {} :
      Object.fromEntries(switches.split(' · ').map((setting) => {
        const pair = setting.split('=')
        if (pair.length !== 2 || !activeSetting(...pair)) throw Error('Invalid RP4 setting for ' + name)
        return pair
      })) },
  ]))
  for (const game of games) Object.assign(game, saved.get(game.name))
  const optimizations = optimizationsFrom(read('OPTIMIZATIONS.md'), games, read('RESULTS.md'))
  let commits = []
  if (existsSync(resolve(root, '.git'))) {
    const history = execFileSync(
      'git',
      [
        'log',
        '-12',
        '--format=%cs%x09%H%x09%s',
        '--',
        'README.md',
        'STATUS.md',
        'RESULTS.md',
        'OPTIMIZATIONS.md',
        'demos',
        'configs',
        'eden',
        'panvk',
        'patches',
        'results',
        'harness',
        'tools',
      ],
      { cwd: root, encoding: 'utf8' },
    )
    commits = history
      .trim()
      .split('\n')
      .filter(Boolean)
      .map((line) => {
        const [date, sha, subject] = line.split('\t')
        return { date, sha, subject }
      })
  }
  const headline = status.match(/^\*\*Right now [^\n]*?\*\* (.+)$/m)?.[1]
  const latest =
    headline &&
    clean(headline)
      .split(/(?<=\.) +/)
      .slice(0, 2)
      .join(' ')
  const date = commits[0]?.date ?? status.match(/Right now \((\d{4}-\d\d-\d\d)/)?.[1]
  return { games, demos, commits, date, latest, optimizations, profiles }
}
