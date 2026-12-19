// Read an offline copy of Eden RP4's config directory. Never copy the INIs,
// paths, account data or arbitrary values into the public snapshot.
import { readFileSync, existsSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { activeSetting, profileSettings } from './optimizations.js'

export function driverName(text, fallback) {
  if (fallback && !/^driver_path\\use_global=false\r?$/m.test(text)) return fallback
  const path = text.match(/^driver_path=(.*)$/m)?.[1].trim().split('/').pop()
  if (path === '' || /^driver_path\\default=true\r?$/m.test(text)) return 'Arm'
  const panvk = path?.match(/^Mesa-PanVK-[\d.]+-rp4-g77-(\d+[a-z](?:-(?:afbc|sc\d+|h\d+|distinct|ta|p99[a-z]))*)\.zip$/)
  if (panvk) return 'PanVK ' + panvk[1]
  const stock = path?.match(/^Stock-Mali-bigcore-pin-(\d+)\.zip$/)
  if (stock) return 'Arm + stockpin ' + stock[1]
  throw Error('Unrecognized driver selection. Add a public label before generating the snapshot.')
}

export function snapshot(status, folder, build, date) {
  if (!/^np\d+[a-z]?$/.test(build) || !/^\d{4}-\d\d-\d\d$/.test(date))
    throw Error('Supply the verified build and snapshot date')
  const global = readFileSync(resolve(folder, 'config.ini'), 'utf8')
  const driver = driverName(global)
  if (!/^use_speed_limit=true\r?$/m.test(global) || !/^speed_limit=100\r?$/m.test(global))
    throw Error('Global RP4 overrides need to be included in the inventory. Expected an active 100% speed limit.')
  if (!/^fast_gpu_time\\default=false\r?$/m.test(global) || !/^fast_gpu_time=0\r?$/m.test(global))
    throw Error('Global RP4 overrides need to be included in the inventory. Expected Normal GPU timing.')
  for (const [, key, value] of global.matchAll(/^(\w+)=(\w+)\r?$/gm)) {
    if (activeSetting(key, value)) throw Error('Global RP4 overrides need to be included in the inventory')
  }
  const lines = [
    '# Library settings',
    '',
    'Eden RP4 ' + build + ' · ' + date + ' · Global driver ' + driver,
    '',
    'These are the saved RP4 overrides, including frame_pacing_mode=1 for 30 fps and fast_gpu_time for GPU timing.',
    'The global emulation speed limit is 100%. A local speed_limit=200 doubles the limit. Check game speed separately from frame rate.',
    'Global GPU timing is Normal (0). A local Eden default selects Medium (1). High is 2. A dash means no active overrides in this set.',
    'Built-in defaults still apply. The driver used for an older benchmark may differ.',
    'See the [shared optimization tracker](../OPTIMIZATIONS.md) for evidence and limitations.',
    '',
    '| Game | Driver | Enabled RP4 overrides |',
    '|---|---|---|',
  ]
  const titles = [...status.matchAll(/^\|\s*([^|]+?)\s*\|\s*([0-9A-F]{16})\s*\|/gmi)]
  if (!titles.length || !existsSync(resolve(folder, 'custom'))) throw Error('Missing games or custom profiles')
  for (const [, name, id] of titles) {
    const file = resolve(folder, 'custom', id + '.ini')
    const text = existsSync(file) ? readFileSync(file, 'utf8') : ''
    const flags = Object.entries(profileSettings(text)).sort(([a], [b]) => a.localeCompare(b))
      .map(([key, value]) => key + '=' + value)
    lines.push('| ' + name + ' | ' + driverName(text, driver) + ' | ' + (flags.join(' · ') || '—') + ' |')
  }
  return lines.join('\n') + '\n'
}

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) {
  const [folder, build, date] = process.argv.slice(2)
  if (!folder || !build || !date) throw Error('Usage: node scripts/profile-snapshot.js CONFIG_DIR BUILD YYYY-MM-DD')
  const status = readFileSync(new URL('../../STATUS.md', import.meta.url), 'utf8')
  const data = snapshot(status, folder, build, date)
  writeFileSync(new URL('../../configs/OPTIMIZATION_PROFILES.md', import.meta.url), data)
}
