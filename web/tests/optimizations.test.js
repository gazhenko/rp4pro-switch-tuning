import test from 'node:test'
import assert from 'node:assert/strict'
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { project, root } from '../scripts/project.js'
import { optimizationsFrom, profileSettings } from '../scripts/optimizations.js'
import { driverName, snapshot } from '../scripts/profile-snapshot.js'
import { connection, coverageByGame, matchesChange, uncheckedProfiles } from '../src/optimizations.js'

const { games, profiles, optimizations } = project()
const read = (file) => readFileSync(join(root, file), 'utf8')

test('the snapshot covers each library entry once, including shared title IDs', () => {
  const names = read('configs/OPTIMIZATION_PROFILES.md').split('\n')
    .filter((line) => line.startsWith('| ')).slice(1).map((line) => line.split('|')[1].trim())
  assert.deepEqual(names.sort(), games.map((g) => g.name).sort())
  const flags = new Set(optimizations.flatMap((change) => change.settings.map((s) => s.key)))
  for (const g of games) {
    assert.ok(g.driver && g.settings, g.name)
    if (g.settings.rp4_fence_only) assert.equal(g.settings.rp4_present_wait, 'true', g.name)
    for (const key of Object.keys(g.settings)) assert.ok(flags.has(key), 'Untracked switch ' + key)
    if (g.config?.startsWith('configs/per-game-rp4/')) {
      const config = read(g.config)
      assert.deepEqual(g.settings, profileSettings(config), g.name)
      assert.equal(g.driver, driverName(config, profiles.driver), g.name)
    }
  }
})

test('coverage counts distinct checked changes by layer, including trials and zeroes', () => {
  const saved = { name: 'Saved', settings: { rp4_test: 'true' } }
  const sample = [{ name: 'Both' }, saved, { name: 'Driver' }]
  const rows = [
    { area: 'Emulator', tested: ['Both'], evidence: ['Run 1', 'Run 2'], settings: [{ profiles: [saved] }] },
    { area: 'Driver', tested: ['Both', 'Driver'], scope: 'Default' },
    { area: 'Driver', tested: ['Driver'], scope: 'Trial' },
  ]
  assert.deepEqual(coverageByGame(sample, rows), [
    { name: 'Both', Emulator: 1, Driver: 1 },
    { name: 'Driver', Emulator: 0, Driver: 2 },
    { name: 'Saved', Emulator: 0, Driver: 0 },
  ])
  const coverage = coverageByGame(games, optimizations)
  assert.equal(coverage.length, games.length)
  for (const area of ['Emulator', 'Driver']) {
    assert.equal(coverage.reduce((n, row) => n + row[area], 0),
      optimizations.filter((c) => c.area === area).reduce((n, c) => n + c.tested.length, 0))
  }
})

test('the shared change log distinguishes enabled settings, tested games, and trials', () => {
  for (const area of ['Emulator', 'Driver']) {
    assert.ok(optimizations.some((c) => c.area === area && c.scope === 'Default'))
    assert.ok(optimizations.some((c) => c.area === area && c.scope === 'Trial'))
  }
  const event = optimizations.find((c) => c.settings.some((s) => s.key === 'rp4_wfi_noevent'))
  const match = (c, g, s = '', q = '') => matchesChange(c, g, s, q, (v) => v.toLowerCase())
  assert.ok(match(event, 'Super Mario Bros. Wonder', 'Opt-in', 'RP4_WFI_NOEVENT'))
  const botw = 'The Legend of Zelda: Breath of the Wild'
  const sample = { ...event, tested: ['Control'], settings: [{ key: 'rp4_test', profiles: [{ name: 'Enabled' }] }] }
  assert.ok(match(sample, 'Control'))
  assert.ok(match(sample, 'Enabled'))
  assert.ok(!match(sample, 'Untested'))
  assert.ok(!match(event, '', 'Trial'))
  assert.ok(optimizations.some((c) => c.area === 'Driver' && match(c, botw, 'Trial', 'Kakariko')))
})

test('shared defaults are optional for every game and keep their evidence separate', () => {
  for (const g of games) {
    const related = optimizations.filter((c) => connection(c, g.name, g.driver) === 'Shared only')
    assert.ok(related.some((c) => c.area === 'Emulator'), g.name)
    for (const c of related) {
      assert.equal(c.scope, 'Default')
      assert.equal(connection(c, g.name), '')
      assert.ok(!matchesChange(c, g.name, '', '', String))
      assert.ok(matchesChange(c, g.name, '', '', String, g.driver))
      assert.ok(!matchesChange(c, g.name, 'Trial', '', String, g.driver))
    }
  }
  const shader = optimizations.find((c) => c.build === 'np45')
  const arm = 'Arm + stockpin 2'
  assert.equal(connection(shader, 'Tinykin', arm), '')
  assert.equal(connection(shader, 'Mario Kart 8 Deluxe', arm), 'Checked')
  assert.equal(connection(shader, 'Untested', 'PanVK 5m'), 'Shared only')
  for (const c of optimizations.filter((v) => v.area === 'Driver')) {
    if (c.scope === 'Default') assert.match(c.build, /^(?:PanVK|G77) /)
    assert.equal(connection(c, 'Untested', arm), '')
  }
})

test('each default lists only unchecked profiles grouped by saved driver', () => {
  const shader = { area: 'Emulator', scope: 'Default', applies: 'PanVK only.',
    tested: ['Measured'], settings: [{ profiles: [{ name: 'Saved' }] }] }
  const sample = ['Measured', 'Third', 'Second', 'Saved'].map((name) => ({ name, driver: 'PanVK 5m' }))
  sample.push({ name: 'First', driver: 'PanVK 6i' }, { name: 'Stock', driver: 'Arm' }, { name: 'Unknown' })
  assert.deepEqual(uncheckedProfiles(sample, shader), [
    { driver: 'PanVK 5m', names: ['Second', 'Third'] },
    { driver: 'PanVK 6i', names: ['First'] },
  ])
  for (const c of optimizations) {
    const groups = uncheckedProfiles(games, c)
    const names = groups.flatMap((group) => group.names)
    if (c.scope !== 'Default') assert.equal(names.length, 0)
    assert.equal(new Set(names).size, names.length)
    for (const g of games) {
      const group = groups.find((d) => d.names.includes(g.name))
      assert.equal(!!group, connection(c, g.name, g.driver) === 'Shared only')
      if (group) assert.equal(group.driver, g.driver)
    }
  }
})

test('broken evidence, duplicate changes, missing games and unknown rollout values fail validation', () => {
  const log = read('OPTIMIZATIONS.md')
  const rows = log.split('\n').filter((line) => line.startsWith('| ') && !line.startsWith('| Change'))
  assert.equal(optimizations.length, rows.length)
  const results = read('RESULTS.md')
  for (const broken of [
    log.replace('RESULTS.md#', 'RESULTS.md#missing-'),
    log.replace('Mario Kart 8 Deluxe', 'unknown title'),
    log.replace('| Default |', '| Maybe |'),
    log.replace(rows[0], rows[0] + '\n' + rows[0]),
    log.replace('RESULTS.md#', 'https://invalid.example/#'),
  ]) {
    assert.throws(() => optimizationsFrom(broken, games, results), /OPTIMIZATIONS/)
  }
})

test('only explicit Target_30 overrides connect games to the Android frame pacer', () => {
  const mode = 'frame_pacing_mode'
  const override = (value) => mode + '\\use_global=false\n' + mode + '=' + value
  assert.deepEqual(profileSettings(override('1')), { frame_pacing_mode: '1' })
  for (const value of ['0', '2', 'true', '01', 'private']) assert.deepEqual(profileSettings(override(value)), {})
  assert.deepEqual(profileSettings(override('1') + '\n' + mode + '\\default=true'), {})
  assert.deepEqual(profileSettings(override('1').replace('false', 'true')), {})
  const paced = optimizations.find((c) => c.settings.some((s) => s.key === mode))
  assert.ok(paced && !paced.applies.includes('frame_pacing_mode'))
  assert.ok(matchesChange(paced, '', 'Opt-in', mode, String))
  assert.deepEqual(paced.settings.find((s) => s.key === mode).profiles,
    games.filter((g) => g.settings[mode] === '1').map(({ name }) => ({ name, value: '1' })))
})

test('GPU timing distinguishes the compiled Medium default from global Normal', () => {
  const local = 'fast_gpu_time\\use_global=false\n'
  const explicit = local + 'fast_gpu_time\\default=false\nfast_gpu_time='
  for (const value of ['1', '2']) {
    assert.deepEqual(profileSettings(explicit + value), { fast_gpu_time: value })
    assert.deepEqual(profileSettings(explicit.replace('global=false', 'global=true') + value), {})
  }
  for (const value of ['0', '3', '01', 'private']) assert.deepEqual(profileSettings(explicit + value), {})
  assert.deepEqual(profileSettings(local + 'fast_gpu_time\\default=true\nfast_gpu_time=2'), { fast_gpu_time: '1' })
  assert.deepEqual(profileSettings(local), { fast_gpu_time: '1' })
  assert.deepEqual(profileSettings('fast_gpu_time=2'), {})
  const change = optimizations.find((c) => c.settings.some((s) => s.key === 'fast_gpu_time'))
  assert.ok(matchesChange(change, 'Mario Kart 8 Deluxe', 'Opt-in', 'fast_gpu_time', String))
  assert.deepEqual(change.settings[0].profiles, games.filter((g) => g.settings.fast_gpu_time)
    .map(({ name, settings }) => ({ name, value: settings.fast_gpu_time })))
})

test('the profile export keeps only active switches and known driver labels', (t) => {
  const folder = mkdtempSync(join(tmpdir(), 'rp4-inventory-'))
  t.after(() => rmSync(folder, { recursive: true, force: true }))
  mkdirSync(join(folder, 'custom'))
  const id = '0100000000000001'
  const titles = '| Alpha | ' + id + ' |\n| Beta | ' + id + ' |\n| Gamma | 0100000000000002 |'
  const normal = 'use_speed_limit=true\nspeed_limit=100\nfast_gpu_time\\default=false\nfast_gpu_time=0\n'
  writeFileSync(join(folder, 'config.ini'), 'driver_path=/private/Mesa-PanVK-26.3.1-rp4-g77-5m.zip\n' + normal)
  writeFileSync(join(folder, 'custom', id + '.ini'), [
    'driver_path\\use_global=false', 'driver_path=/private/Stock-Mali-bigcore-pin-4.zip',
    'user=private', 'rp4_ubo_stream\\use_global=false', 'rp4_ubo_stream=true',
    'rp4_idle_us\\use_global=true', 'rp4_idle_us=72', 'rp4_ignored\\default=true',
    'rp4_ignored\\use_global=false', 'rp4_ignored=true', 'rp4_bad\\use_global=false', 'rp4_bad=private',
  ].join('\r\n'))
  const data = snapshot(titles, folder, 'np130', '2026-12-13')
  assert.equal((data.match(/Arm \+ stockpin 4 \| rp4_ubo_stream=true/g) || []).length, 2)
  assert.match(data, /Gamma \| PanVK 5m \| —/)
  assert.doesNotMatch(data, /private|010000|ignored|bad|idle_us|\.zip/)
  const stale = 'driver_path=/private/Stock-Mali-bigcore-pin-4.zip\ndriver_path\\default=true'
  assert.equal(driverName(stale, 'PanVK 5m'), 'PanVK 5m')
  assert.equal(driverName(stale + '\ndriver_path\\use_global=false', 'PanVK 5m'), 'Arm')
  assert.throws(() => driverName('driver_path=/private/not-recognized.zip'), /Unrecognized/)
  assert.equal(driverName('driver_path=/private/Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct.zip'), 'PanVK 6g-afbc-h16-distinct')
  assert.equal(driverName('driver_path=/private/Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct-ta-p99c.zip'), 'PanVK 6g-afbc-h16-distinct-ta-p99c')
  assert.equal(driverName('driver_path=/private/Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct-ta-p99e.zip'), 'PanVK 6g-afbc-h16-distinct-ta-p99e')
  assert.match(snapshot(titles, folder, 'np168b', '2026-12-19'), /^Eden RP4 np168b · 2026-12-19 · Global driver PanVK 5m$/m)
  for (const build of ['np', 'np168bb', '168b', 'np168B']) assert.throws(() => snapshot(titles, folder, build, '2026-12-19'), /verified build/)
  for (const value of ['fast_gpu_time=2', 'fast_gpu_time\\default=true\nfast_gpu_time=0', '',
                       normal + 'frame_pacing_mode=1', normal + 'rp4_lazy_clear=true', normal + 'rp4_idle_us=8',
                       normal.replace('speed_limit=100', 'speed_limit=200'), normal.replace('use_speed_limit=true', 'use_speed_limit=false')]) {
    writeFileSync(join(folder, 'config.ini'), 'driver_path=\n' + value + '\r\n')
    assert.throws(() => snapshot(titles, folder, 'np130', '2026-12-13'), /Global RP4 overrides/)
  }
})

test('a saved speed limit counts only when the game overrides the 100% default', () => {
  const local = 'speed_limit\\use_global=false\nspeed_limit\\default=false\nspeed_limit='
  assert.deepEqual(profileSettings(local + '200'), { speed_limit: '200' })
  for (const value of ['100', '0', '02', 'private']) assert.deepEqual(profileSettings(local + value), {})
  assert.deepEqual(profileSettings(local.replace('global=false', 'global=true') + '200'), {})
  assert.deepEqual(profileSettings(local.replace('default=false', 'default=true') + '200'), {})
  const off = 'use_speed_limit\\use_global=false\nuse_speed_limit\\default=false\nuse_speed_limit=false\n'
  assert.deepEqual(profileSettings(off + local + '200'), {})
  const change = optimizations.find((c) => c.settings.some((s) => s.key === 'speed_limit'))
  assert.deepEqual(change.settings[0].profiles.map((p) => p.name).sort(),
    ['Pokémon Brilliant Diamond', 'Super Mario Bros. Wonder', 'Tinykin'])
  assert.ok(change.settings[0].profiles.every((p) => p.value === '200'))
})
