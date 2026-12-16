import samples from '../../results/mali-r56p0/index.json'

export function maliResults(games, { escape, source, norm }) {
  const root = document.querySelector('#mali')
  const tested = new Set(samples.map((r) => r.name))
  const gameplay = new Set(samples.filter((r) => r.kind === 'Gameplay').map((r) => r.name))
  const otherScenes = new Set(samples
    .filter((r) => !gameplay.has(r.name) && ['Intro', 'Menu'].includes(r.kind))
    .map((r) => r.name))
  const unresolved = tested.size - gameplay.size - otherScenes.size
  const filters = ['All', 'Gameplay', 'Intro & menu', 'Issues']
  const path = 'results/mali-r56p0/'
  root.innerHTML = `
    <h2>Mali r56p0 <span>rev3</span></h2>
    <p><strong>${tested.size} of ${games.length} games tested</strong> on Eden RP4 np162 at 1× handheld. ${gameplay.size} reached a measured gameplay scene. ${otherScenes.size} reached an intro or menu only. ${unresolved} had no usable scene.</p>
    <p>We loaded Kirimu’s driver inside Eden. Android kept its system driver and boot settings. Each run checks the game ID and Vulkan driver version. The saved profiles above remain in place.</p>
    <p>Mario Kart averaged 41.63 and 49.47 FPS in Grand Prix. Both Kakariko walks were near 17 FPS. Metroid Prime presented 60 FPS with most of the Frigate missing. The Issues filter includes these rendering failures and unsuccessful launches.</p>
    <div class="links">${source(path + 'README.md', 'Method and limitations')}${source(path + 'index.json', 'Download results')}</div>
    <div class="controls">
      <div class="filters" role="group" aria-label="Mali test type">
        ${filters.map((label, i) => `<button aria-pressed="${!i}">${label}</button>`).join('')}
      </div>
      <label class="search"><input type="search" aria-label="Search Mali tests" placeholder="Search Mali tests"></label>
    </div>
    <div class="mali-grid mali-head"><span>Game · scene</span><span>r56 FPS</span><span>1% low</span><span>p99 ms</span></div>
    <div class="mali-list"></div>
    <p class="mali-foot">Open a row for the scene, timing data and screenshots. Low FPS and long frames can reflect shader compilation. A short sample cannot establish full-game stability.</p>`
  const input = root.querySelector('input')
  const buttons = [...root.querySelectorAll('.filters button')]
  const list = root.querySelector('.mali-list')
  let filter = 0
  const fps = (v) => v == null ? '—' : v.toFixed(2)
  const group = (r) => r.kind === 'Gameplay' ? 1 : ['Intro', 'Menu'].includes(r.kind) ? 2 : 3
  function render() {
    const query = norm(input.value.trim())
    const matches = samples
      .filter((r) => (!filter || group(r) === filter) && norm(r.name + ' ' + r.scene).includes(query))
      .sort((a, b) => a.name.localeCompare(b.name, 'en', { numeric: true }))
    list.innerHTML = matches.map((r) => {
      const game = games.find((g) => g.name === r.name)
      const measured = r.fps_avg != null
      return `<details>
        <summary class="mali-grid">
          <span><strong>${escape(r.name)}</strong><small>${escape(r.kind)}</small></span>
          <b>${fps(r.fps_avg)}</b><span>${fps(r.fps_1pct_low)}</span><span>${fps(r.ft_ms_p99)}</span>
        </summary>
        <div class="mali-detail">
          <p>${escape(r.scene)}</p>
          ${measured ? `<p>${r.seconds} s · ${r.gpu_load_pct_avg}% average GPU load · p99 is the frame time that 99% of frames stayed at or below.</p>` : ''}
          <p>Earlier library result · ${escape(String(game.fps))} FPS. The scene and emulator settings may differ.</p>
          <p>Mario Kart averaged 41.63 and 49.47 FPS in Grand Prix. Both Kakariko walks were near 17 FPS. Metroid Prime presented 60 FPS with most of the Frigate missing. The Issues filter includes these rendering failures and unsuccessful launches.</p>
    <div class="links">${source(path + r.key + '.json', measured ? 'Frame times' : 'Test record')}
          ${measured || r.framesAvailable ? source(path + r.key + '.jpg', 'Start and end frames') : ''}</div>
        </div>
      </details>`
    }).join('') || '<p class="empty">No matching tests.</p>'
  }
  buttons.forEach((button, i) => {
    button.onclick = () => {
      filter = i
      buttons.forEach((b, j) => b.setAttribute('aria-pressed', i === j))
      render()
    }
  })
  input.oninput = render
  render()
}
