const pageSize = 6
const labels = {
  Default: 'Enabled on the relevant code path in builds that include the change.',
  'Opt-in': 'Enabled by a game setting. Each switch below has its own list of saved overrides.',
  Variant: 'Requires a specific driver build or wrapper.',
  Trial: 'Tested but left out of the recommended setup.',
}

// A shared code path is a lead for testing. Only the first two cases
// have any evidence tied to the selected game.
export function connection(change, game, driver) {
  if (change.tested.includes(game)) return 'Checked'
  if (change.settings.some((s) => s.profiles.some((p) => p.name === game))) return 'Saved only'
  if (!driver || change.scope !== 'Default') return ''
  const panvk = change.area === 'Driver' || change.applies.startsWith('PanVK only.')
  return !panvk || driver.startsWith('PanVK ') ? 'Shared only' : ''
}

// The reverse of the game's "Include shared defaults" filter. A saved
// driver helps plan tests, but cannot prove which code ran in a game.
export function uncheckedProfiles(games, change) {
  const groups = new Map()
  for (const { name, driver } of games) {
    if (connection(change, name, driver) !== 'Shared only') continue
    if (!groups.has(driver)) groups.set(driver, [])
    groups.get(driver).push(name)
  }
  return [...groups].map(([driver, names]) => ({
    driver, names: names.sort((a, b) => a.localeCompare(b)),
  })).sort((a, b) => b.names.length - a.names.length || a.driver.localeCompare(b.driver))
}

// Count a change once per game even if its evidence contains several runs.
// Saved settings and inherited defaults do not appear in these totals.
export function coverageByGame(games, changes) {
  const counts = new Map(games.map(({ name }) => [name, { name, Emulator: 0, Driver: 0 }]))
  for (const { tested, area } of changes) {
    for (const name of tested) counts.get(name)[area]++
  }
  return [...counts.values()].sort((a, b) => a.name.localeCompare(b.name))
}

export function matchesChange(change, game, scope, query, normalize, driver) {
  if (scope && change.scope !== scope) return false
  if (game && !connection(change, game, driver)) return false
  if (!query) return true
  const fields = [change.name, change.build, change.applies, change.result,
    ...change.tested, ...change.settings.flatMap((s) => [s.key, ...s.profiles.map((p) => p.name)])]
  return normalize(fields.join(' ')).includes(normalize(query))
}

export function tuning(data, { escape, icon, source, norm, fmtDate }) {
  const { games, profiles } = data
  // Show examples from both components before the first page break.
  const emulator = data.optimizations.filter((c) => c.area === 'Emulator')
  const driver = data.optimizations.filter((c) => c.area === 'Driver')
  const optimizations = []
  for (let i = 0; i < Math.max(emulator.length, driver.length); i++) {
    if (emulator[i]) optimizations.push(emulator[i])
    if (driver[i]) optimizations.push(driver[i])
  }
  const root = document.querySelector('#optimizations')
  const all = ['', 'Emulator', 'Driver']
  const drivers = new Map(games.map((g) => [g.name, g.driver]))
  const coverage = coverageByGame(games, optimizations)
  const byChecks = [...coverage].sort((a, b) => (b.Emulator + b.Driver) - (a.Emulator + a.Driver))
  const measured = coverage.filter((g) => g.Emulator || g.Driver).length
  const most = Math.max(1, ...coverage.flatMap((g) => [g.Emulator, g.Driver]))
  const amount = (value, area) => `<td class="${area}" style="--fraction:${value / most}">${value}</td>`
  const count = (value, label, suffix = 's') => value + ' ' + label + (value === 1 ? '' : suffix)
  root.innerHTML = `
    <h2>Shared optimizations</h2>
    <p><strong>${optimizations.length} changes</strong> with recorded checks in ${measured} games.
      See where each change helped or caused problems. Choose a game to see its saved driver and settings.</p>
    <details class="tune-coverage">
      <summary>Compare checks across all ${coverage.length} games</summary>
      <p>Games with the most checks appear first. We count each change once per game, including trials and regressions.
        Each title shows its saved driver. Older tests may use another build. Select a title to see its evidence.</p>
      <div role="region" aria-label="Checks by game" tabindex="0">
        <table aria-label="Changes checked by game and component">
          <thead><tr><th scope="col">Game</th><th scope="col">Emulator</th><th scope="col">Driver</th></tr></thead>
          <tbody>${byChecks.map((g) => `<tr>
            <th scope="row"><button type="button">${escape(g.name)}</button>
              <small>${escape(drivers.get(g.name) || 'Driver unverified')}</small></th>
            ${amount(g.Emulator, 'emulator')}${amount(g.Driver, 'driver')}
          </tr>`).join('')}</tbody>
        </table>
      </div>
    </details>
    <div class="tune-controls">
      <div class="filters tune-tabs" role="group" aria-label="Component">
        ${all.map((name) => `<button aria-pressed="${!name}">${name || 'All'} <span></span></button>`).join('')}
      </div>
      <label class="search">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg>
        <input type="search" placeholder="Search changes" aria-label="Search changes" autocomplete="off">
      </label>
      <select aria-label="Change scope" id="tune-scope">
        <option value="">All scopes</option>
        ${Object.keys(labels).map((s) => `<option>${s}</option>`).join('')}
      </select>
      <select aria-label="Game settings and checks" id="tune-game">
        <option value="">All games</option>
        ${coverage.map((g) => `<option>${escape(g.name)}</option>`).join('')}
      </select>
    </div>
    <label class="tune-shared"><input id="tune-multiple" type="checkbox">Only changes checked in multiple games</label>
    <div class="tune-profile" hidden>
      <div class="tune-details"></div>
      <label class="tune-shared"><input type="checkbox">Include shared defaults without a game check</label>
    </div>
    <div class="tune-caption"><span role="status" id="tune-count"></span>
      <button type="button" id="tune-reset">Clear filters</button></div>
    <div class="tune-list"></div>
    <button type="button" id="tune-more">Show more</button>
    <div class="links">${source('OPTIMIZATIONS.md', 'Full change log')}${source('configs/OPTIMIZATION_PROFILES.md', 'Library settings')}</div>`

  const overview = root.querySelector('.tune-coverage')
  const input = root.querySelector('input[type="search"]')
  const multiple = root.querySelector('#tune-multiple')
  const scope = root.querySelector('#tune-scope')
  const game = root.querySelector('#tune-game')
  const tabs = [...root.querySelectorAll('.tune-tabs button')]
  const profile = root.querySelector('.tune-profile')
  const shared = profile.querySelector('input')
  const list = root.querySelector('.tune-list')
  const more = root.querySelector('#tune-more')
  const reset = root.querySelector('#tune-reset')
  let area = ''
  let limit = pageSize

  function gaps(change) {
    if (change.scope !== 'Default') return ''
    const groups = uncheckedProfiles(games, change)
    if (!groups.length) return ''
    const total = groups.reduce((n, group) => n + group.names.length, 0)
    return `<details class="check-gaps">
      <summary>${total} more ${total === 1 ? 'profile' : 'profiles'} to check</summary>
      <p>These games have no recorded check for this change. The saved driver helps identify
        possible matches. Whether each game uses this code path is unknown.</p>
      ${groups.map(({ driver, names }) => `<b>${escape(driver)} · ${names.length}</b>
        <ul>${names.map((name) => `<li>${escape(name)}</li>`).join('')}</ul>`).join('')}
    </details>`
  }

  function row(c, relation) {
    return `<details class="change">
      <summary>
        <span class="component ${c.area.toLowerCase()}">${c.area}</span>
        <strong>${escape(c.name)}</strong>
        <span class="build">${escape(c.build)} · ${relation || count(c.tested.length, 'game')}</span>
        <span class="scope" data-scope="${c.scope}">${c.scope}</span>${icon('down')}
      </summary>
      <div class="change-body">
        <div><h3>How it works</h3><p>${escape(c.applies)}</p><p class="scope-note">${labels[c.scope]}</p>
          ${c.settings.map((s) => `<div class="switch"><code>${s.key}</code>
            <span>${s.profiles.length} saved</span>
            <p>${s.profiles.map((p) => escape(p.name) + (p.value === 'true' ? '' : ' (' + p.value + (s.key === 'speed_limit' ? '%' : '') + ')')).join(' · ') || 'No enabled overrides in this snapshot.'}</p></div>`).join('')}
        </div>
        <div><h3>What we saw</h3><p>${escape(c.result)}</p>
          <p class="checked"><b>Checked in</b> ${escape(c.tested.join(' · '))}</p>
          ${gaps(c)}
          ${relation === 'Saved only' ? '<p class="scope-note">The selected game uses a listed switch. Its individual performance effect is unverified.</p>' : ''}
          ${relation === 'Shared only' ? '<p class="scope-note">The selected game has no recorded check for this change. Whether it uses this code path is unknown.</p>' : ''}
          <div class="links">${c.evidence.map((path, i) =>
            source(path, path.endsWith('/README.md') ? 'Build notes' : i ? 'Check ' + (i + 1) : 'Results')).join('')}</div>
        </div>
      </div></details>`
  }

  function render(appendFrom = 0) {
    const current = games.find((g) => g.name === game.value)
    profile.hidden = !current
    if (current) {
      const checks = coverage.find((g) => g.name === current.name)
      const saved = Object.entries(current.settings || {})
      profile.querySelector('.tune-details').innerHTML = `<strong>${escape(current.name)}</strong>
        <span>${profiles.build} · ${fmtDate(profiles.date)}</span>
        <p>${escape(current.driver || 'Driver unverified')} · ${count(checks.Emulator, 'emulator check')} ·
          ${count(checks.Driver, 'driver check')} · ${count(saved.length, 'active RP4 switch', 'es')}</p>
        ${saved.length ? '<div>' + saved.map(([k, v]) => '<code>' + k + (v === 'true' ? '' : '=' + v) + '</code>').join('') + '</div>' : ''}
        <small>Checks include regression tests. A saved switch or shared default alone cannot establish a speedup.</small>`
    }
    const driver = shared.checked ? current?.driver : undefined
    const relation = (c) => game.value && connection(c, game.value, driver)
    const found = optimizations.filter((c) => (!multiple.checked || c.tested.length > 1) &&
      matchesChange(c, game.value, scope.value, input.value.trim(), norm, driver))
    if (driver) found.sort((a, b) => Number(relation(a) === 'Shared only') - Number(relation(b) === 'Shared only'))
    tabs.forEach((tab, i) => {
      tab.setAttribute('aria-pressed', area === all[i])
      tab.querySelector('span').textContent = found.filter((c) => !i || c.area === all[i]).length
    })
    const filtered = found.filter((c) => !area || c.area === area)
    const shown = filtered.slice(0, limit)
    if (!appendFrom) list.replaceChildren()
    list.insertAdjacentHTML('beforeend', shown.slice(appendFrom).map((c) => row(c, relation(c))).join('') ||
      '<p class="empty">' + (game.value && !found.length && !input.value && !scope.value && !multiple.checked
        ? 'No change has a recorded check or saved switch for this title yet. Shared defaults can still apply.'
        : 'No changes match these filters.') + '</p>')
    root.querySelector('#tune-count').textContent = shown.length + ' of ' + filtered.length + ' changes'
    reset.hidden = !area && !game.value && !scope.value && !input.value && !multiple.checked
    more.hidden = shown.length >= filtered.length
    more.textContent = 'Show ' + Math.min(pageSize, filtered.length - shown.length) + ' more'
  }

  function refresh() {
    limit = pageSize
    render()
  }
  function choose(title) {
    area = ''
    input.value = scope.value = ''
    multiple.checked = false
    shared.checked = false
    game.value = title
    refresh()
  }
  tabs.forEach((tab, i) => { tab.onclick = () => { area = all[i]; refresh() } })
  input.oninput = scope.onchange = shared.onchange = multiple.onchange = refresh
  game.onchange = () => { shared.checked = false; refresh() }
  reset.onclick = () => { choose(''); input.focus() }
  more.onclick = () => {
    const first = limit
    limit += pageSize
    render(first)
    list.children[first].querySelector('summary').focus({ preventScroll: true })
  }
  function openGame(title) {
    overview.open = false
    choose(title)
    game.focus({ preventScroll: true })
    root.scrollIntoView()
  }
  overview.querySelectorAll('button').forEach((button, i) => {
    button.onclick = () => openGame(byChecks[i].name)
  })
  refresh()
  return openGame
}
