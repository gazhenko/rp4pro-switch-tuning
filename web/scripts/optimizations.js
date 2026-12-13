// One readable source for the repository and the website. A checked title and
// a saved setting answer different questions, so keep the two lists separate.
const areas = ['Emulator', 'Driver']
const scopes = ['Default', 'Opt-in', 'Variant', 'Trial']

// Eden's existing Target_30 setting activates the RP4 presentation change.
// Other frame pacing modes do not use it.
export function activeSetting(key, value) {
  if (key === 'fast_gpu_time') return value === '1' || value === '2'
  if (key === 'speed_limit') return /^[1-9]\d{0,3}$/.test(value) && value !== '100'
  return key === 'frame_pacing_mode' ? value === '1' :
    /^rp4_\w+$/.test(key) && /^(?:true|[1-9]\d*)$/.test(value)
}

export function profileSettings(text) {
  const entries = new Map(
    text.split(/\r?\n/).flatMap((line) => {
      const kv = line.match(/^((?:rp4_\w+|frame_pacing_mode|fast_gpu_time|(?:use_)?speed_limit)(?:\\(?:default|use_global))?)=(\w+)$/)
      return kv ? [[kv[1], kv[2]]] : []
    }),
  )
  const settings = Object.fromEntries([...entries].filter(([key, value]) =>
    activeSetting(key, value) && entries.get(key + '\\use_global') === 'false' &&
    entries.get(key + '\\default') !== 'true',
  ))
  // Config::ReadSettingGeneric resets a local default to the compiled
  // value. In np138 GPU timing defaults to Medium, while global is Normal.
  if (entries.get('fast_gpu_time\\use_global') === 'false' &&
      entries.get('fast_gpu_time\\default') !== 'false') settings.fast_gpu_time = '1'
  // The paired limiter defaults to enabled. Ignore a stored percentage
  // when the game disables it or resets the limit to the compiled 100%.
  const disabled = entries.get('use_speed_limit\\use_global') === 'false' &&
    entries.get('use_speed_limit\\default') === 'false' && entries.get('use_speed_limit') === 'false'
  if (disabled || entries.get('speed_limit\\default') !== 'false') delete settings.speed_limit
  return settings
}

export function optimizationsFrom(markdown, games, results) {
  const headings = new Set(
    [...results.matchAll(/^#{2,6} (.+)$/gm)].map(([, title]) =>
      title.trim().toLowerCase().replace(/[^\p{L}\p{N}_ -]/gu, '').replaceAll(' ', '-'),
    ),
  )
  const names = new Set(games.map((g) => g.name))
  const seen = new Set()
  const changes = []
  let area
  for (const line of markdown.split(/\r?\n/)) {
    if (line.startsWith('## ')) area = line.slice(3)
    if (!line.startsWith('|') || line.startsWith('| Change |') || line.startsWith('|---')) continue
    const cells = line.split('|').slice(1, -1).map((s) => s.trim())
    const [name, build, scope, applies, result, checked, links] = cells
    const fail = (message) => { throw Error('OPTIMIZATIONS.md – ' + name + ' – ' + message) }
    if (!areas.includes(area) || cells.length !== 7 || !cells.every(Boolean) || !scopes.includes(scope))
      fail('invalid row or scope')
    if (seen.has(area + name)) fail('duplicate change')
    seen.add(area + name)
    const tested = checked.split(' · ')
    if (new Set(tested).size !== tested.length || tested.some((title) => !names.has(title)))
      fail('unknown or duplicate game in ' + checked)
    const evidence = links.split(/\s+(?=\[)/).map((ref) => {
      const path = ref.match(/^\[[^\]]+\]\(([^)]+)\)$/)?.[1]
      if (path === 'eden/README.md' || path === 'panvk/README.md') return path
      if (!path?.startsWith('RESULTS.md#') || !headings.has(path.slice('RESULTS.md#'.length)))
        fail('missing evidence ' + ref)
      return path
    })
    const flagPattern = / ?`(rp4_\w+|frame_pacing_mode|fast_gpu_time|speed_limit)`/g
    const flags = [...applies.matchAll(flagPattern)].map((m) => m[1])
    const settings = flags.map((key) => ({
      key,
      profiles: games.filter((g) => g.settings?.[key]).map((g) => ({
        name: g.name, value: g.settings[key],
      })),
    }))
    changes.push({
      area, name, build, scope, result, tested, evidence, settings,
      applies: applies.replace(flagPattern, '').trim(),
    })
  }
  for (const section of areas) {
    if (!changes.some((c) => c.area === section)) throw Error('Missing ' + section + ' in OPTIMIZATIONS.md')
  }
  return changes
}
