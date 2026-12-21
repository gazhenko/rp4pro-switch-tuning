import { maliResults } from './mali.js'
import data from 'virtual:project'
import { tuning } from './optimizations.js'
import { start } from './world.js'
import { soundtrack } from './audio.js'

const { games, demos, date, commits, stages } = data
const $ = (selector) => document.querySelector(selector)
const $$ = (selector) => [...document.querySelectorAll(selector)]
const repo = 'https://github.com/gazhenko/rp4pro-switch-tuning'
const icon = (id) => '<svg aria-hidden="true"><use href="#' + id + '"/></svg>'
const fmtDate = (d) =>
  new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(d))
function escape(value) {
  const el = document.createElement('span')
  el.textContent = value
  return el.innerHTML
}
const link = (path, text) =>
  '<a target="_blank" rel="noopener" href="' +
  repo +
  '/' +
  path +
  '">' +
  escape(text) +
  icon('external') +
  '</a>'
const source = (path, text) => link('blob/main/' + path, text)

const clips = import.meta.glob('../../demos/*.mp4', { eager: true, query: '?url', import: 'default' })
const thumbs = import.meta.glob('../../demos/thumbs/*.jpg', { eager: true, query: '?url', import: 'default' })
const thumbnail = (d) => thumbs['../../demos/thumbs/' + d.file + '.jpg']
const dialog = $('dialog')
const video = $('dialog video')
soundtrack($('#sound'), dialog)
function play(d) {
  $('#demo-name').textContent = d.name
  video.src = clips['../../demos/' + d.file + '.mp4']
  video.poster = thumbnail(d) || ''
  $('.dialog-details').innerHTML =
    '<strong>' +
    d.fps +
    ' FPS during capture</strong><p>' +
    escape(d.scene) +
    '</p><p>' +
    escape(d.setup) +
    '</p>'
  dialog.showModal()
  video.play().catch(() => {
    /* Native controls stay available for manual playback. */
  })
}

$('#close').onclick = () => dialog.close()
dialog.addEventListener('close', () => {
  video.pause()
  video.removeAttribute('src')
  video.load()
})
dialog.addEventListener('click', (e) => {
  if (e.target !== dialog) return
  const r = dialog.getBoundingClientRect()
  if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) dialog.close()
})

const recorded = new Set(demos.map((d) => d.name))
const missing = games.length - recorded.size
function gallery() {
  const queue = missing ? `<a href="#benchmarks" id="queue">See the ${missing} ${missing === 1 ? 'game' : 'games'} awaiting demos</a>` : ''
  const kinds = ['All clips', 'Gameplay', 'Story & menus']
  const kind = (d) => /\((cutscene|menu|intro)\)/i.test(d.scene) ? 2 : 1
  $('#demos').innerHTML = `
    <h2>On-device demos</h2>
    <p><strong>${recorded.size} of ${games.length} games</strong> have handheld footage. Recording can cost 1–4 FPS in GPU-heavy scenes. ${queue}</p>
    <div class="filters" role="group" aria-label="Demo type">
      ${kinds.map((label, i) => `<button aria-pressed="${!i}">${label} <span>${demos.filter((d) => !i || kind(d) === i).length}</span></button>`).join('')}
    </div>
    <div class="clips">${demos
      .map(
        (d) => `
      <button class="clip" aria-label="Play ${escape(d.name)}">
        <span class="thumb"><img fetchpriority="low" width="400" height="225" src="${thumbnail(d) || './worlds/land-0.png'}" alt="">${icon('play')}</span>
        <strong>${escape(d.name)}</strong>
        <span>${escape(d.scene)}</span>
        <span class="capture">${d.fps} FPS during capture${d.date ? ' · ' + fmtDate(d.date) : ''}</span>
      </button>`,
      )
      .join('')}
    </div>`
  const cards = $$('.clip')
  cards.forEach((button, i) => (button.onclick = () => play(demos[i])))
  const buttons = $$('#demos .filters button')
  buttons.forEach((button, i) => {
    button.onclick = () => {
      buttons.forEach((item, j) => item.setAttribute('aria-pressed', i === j))
      cards.forEach((card, j) => { card.hidden = i !== 0 && kind(demos[j]) !== i })
    }
  })
}

function chart({ avg, p95, p99, seconds, peaks, file }) {
  const max = Math.max(35, ...peaks)
  const height = (value) => (value * 72) / max
  const bars = peaks
    .map(
      (v, i) =>
        '<rect x="' +
        i * 4 +
        '" y="' +
        (74 - height(v)) +
        '" width="3" height="' +
        height(v) +
        '"><title>' +
        v +
        ' ms</title></rect>',
    )
    .join('')
  return `<figure>
    <figcaption>Sample run <span>${seconds}s</span></figcaption>
    <svg class="plot" viewBox="0 0 ${peaks.length * 4} 76" preserveAspectRatio="none" role="img" aria-label="Peak frame times by interval. Worst frame ${Math.max(...peaks)} milliseconds.">${bars}</svg>
    <div class="measure"><span>Average <b>${avg} FPS</b></span>${p95 === undefined ? '' : `<span>95th percentile <b>${p95} ms</b></span>`}<span>99th percentile <b>${p99} ms</b></span></div>
    <small>Each bar shows the slowest frame in a group of consecutive frames. ${source('results/' + file, 'Raw data')}</small>
  </figure>`
}

const ms = (target) => (typeof target === 'number' ? (1000 / target).toFixed(1) + ' ms' : null)
function track(game) {
  const { run, soak, guide, target, stage } = game
  const budget = ms(target)
  const steps = [
    [
      'Short runs',
      stage >= 2,
      run
        ? `p90 ${run.p90} ms over ${run.seconds} s${budget ? ` (target ${budget})` : ''}`
        : stage >= 2 ? 'Runs at the game’s native rate' : 'Not at the target yet',
    ],
    [
      '1-hour soak',
      stage >= 3,
      soak
        ? `p90 ${soak.p90.toFixed(2)} ms, ${soak.fps} FPS over ${soak.minutes} min` +
          (soak.setting ? ` with the ${soak.setting}` : '') +
          (soak.minuteP90s?.length && soak.minutesOk !== undefined ? `, p90 within budget in ${soak.minutesOk} of ${soak.minuteP90s.length} minutes ` : ' ') +
          source('results/' + soak.file, 'Data')
        : 'Not run yet',
    ],
    [
      'Setup guide',
      stage >= 4,
      guide
        ? `<a target="_blank" rel="noopener" href="${guide.url}">${escape(guide.release)}${icon('external')}</a> ` + source(guide.page, 'Guide')
        : 'Not published',
    ],
  ]
  return `<ol class="track" aria-label="Progress: ${escape(stages[stage].label)}">${steps
    .map(([label, done, text]) => `<li class="${done ? 'done' : ''}"><b>${label}</b><span>${text}</span></li>`)
    .join('')}</ol>`
}
const pips = (stage) =>
  '<span class="pips" aria-hidden="true">' +
  [1, 2, 3, 4].map((n) => '<b' + (n <= stage ? ' class="on"' : '') + '></b>').join('') +
  '</span>'

function notes(game) {
  const { name, note, detail, run, config } = game
  const demo = demos.findIndex((d) => d.name === name)
  return `<div class="notes">
      <div>
        ${track(game)}
        <h3>Tuning notes</h3>
        <p>${escape(!note || note === 'Nothing' ? detail : note)}</p>
        ${note && note !== 'Nothing' && detail ? '<details><summary>Measurement details</summary><p>' + escape(detail) + '</p></details>' : ''}
        <div class="links">
          <button data-tuning="${games.indexOf(game)}">Settings &amp; changes</button>
          ${source('STATUS.md', 'Full status')}
          ${config ? source(config, 'Game config') : ''}
          ${demo >= 0 ? '<button data-demo="' + demo + '">' + icon('play') + 'Play demo</button>' : ''}
        </div>
      </div>
      ${run ? chart(run) : ''}
    </div>`
}

const atLeast = (stage) => games.filter((g) => g.stage >= stage).length
// The pass stages build on each other: a game with a guide has also passed the soak and the short runs, so
// those counts and filters include every game at that stage or later. In progress and Not tested are exact.
const reached = (i) => (i >= 2 ? (g) => g.stage >= i : (g) => g.stage === i)
const filters = [
  ['All games', () => true],
  ...stages
    .map((s, i) => [s.label, reached(i)])
    .reverse()
    .filter(([, matches]) => games.some(matches)),
  ['With demo', (g) => recorded.has(g.name)],
  ...(missing ? [['Needs demo', (g) => !recorded.has(g.name)]] : []),
]
const norm = (value) =>
  value
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
function benchmarks() {
  $('#benchmarks').innerHTML = `
    <h2>Benchmarks</h2>
    <p><strong>${atLeast(2)} of ${games.length} games</strong> keep 90% of frames at their target at 720p in short runs. ${atLeast(3)} hold it through a one-hour soak, and ${atLeast(4)} ${atLeast(4) === 1 ? 'has' : 'have'} a published setup guide.</p>
    <div class="stagebar" role="list" aria-label="Every game by stage">${[...games]
      .sort((a, b) => b.stage - a.stage)
      .map(
        (g) =>
          `<button role="listitem" class="stage-${stages[g.stage].key}" data-game="${games.indexOf(g)}" title="${escape(g.name)}: ${stages[g.stage].label}" aria-label="${escape(g.name)}, ${stages[g.stage].label}"></button>`,
      )
      .join('')}</div>
    <ul class="stage-legend">${stages
      .map((s, i) => {
        const n = games.filter(reached(i)).length
        return `<li class="stage-${s.key}${n ? '' : ' none'}" title="${s.hint}">${s.label} <b>${n}</b></li>`
      })
      .reverse()
      .join('')}</ul>
    <p class="stage-note">Stages build on each other, so a game with a guide also counts as passing the soak and the short runs. Each block shows a game’s furthest stage.</p>
    <div class="controls">
      <div class="filters" role="group" aria-label="Benchmark and demo filters">
        ${filters.map(([f, matches], i) => '<button aria-pressed="' + (i === 0) + '">' + f + ' <span>' + games.filter(matches).length + '</span></button>').join('')}
      </div>
      <label class="search">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="10" cy="10" r="7" fill="none"/><path d="m15 15 6 6"/></svg>
        <input type="search" placeholder="Search games" aria-label="Search games" autocomplete="off">
      </label>
    </div>
    <div class="row headings" aria-hidden="true"><span>Game</span><span>720p FPS</span><span>Target</span><span>Stage</span></div>
    <div id="results"></div>
    <div class="pagination">
      <span id="matches" role="status"></span>
      <div><button class="step prev" aria-label="Previous page">${icon('next')}</button>
      <button class="step next" aria-label="Next page">${icon('next')}</button></div>
    </div>
    <details class="methods">
      <summary>How are games tested?</summary>
      <p>We run Eden at 1× handheld resolution on a Retroid Pocket 4 Pro with a Dimensity 1100, Mali-G77 and 8 GB of RAM. Most runs use our PanVK driver. Some games run faster on Arm’s stock driver.</p>
      <p>We measure the frames Android presents during about 30 seconds of gameplay, repeat the scene and check for rendering errors. The current timer excludes frames from before the test and counts long pauses. Older results use the previous timer.</p>
      <p>Each game moves through five stages. A game passes short runs when 90% of frames (p90) arrive within its frame budget in the sample run: 16.7 ms for 60 FPS games and 33.3 ms for games capped at 30. It passes the soak when p90 stays within budget over an hour of continuous play on a warm or hot handheld, and in at least 90% of that hour's minutes. A published guide comes with a setup kit in a GitHub release. Games that run at their native rate keep the pass recorded in the status table.</p>
      <div class="links">${source('harness/bench.py', 'Benchmark script')}${source('eden/README.md', 'Eden changes')}${source('panvk/README.md', 'PanVK driver')}</div>
    </details>`
  const input = $('#benchmarks .search input')
  const list = $('#results')
  const prev = $('.pagination .prev'),
    next = $('.pagination .next')
  const tabs = $$('#benchmarks .filters button')
  let filter = 0,
    page = 0
  const limit = 9
  function render() {
    const query = norm(input.value.trim())
    const results = games.filter(
      (g) => filters[filter][1](g) && norm(g.name).includes(query),
    )
    const start = page * limit
    const visible = results.slice(start, start + limit)
    list.innerHTML =
      visible
        .map(
          (g) => `
      <details class="game stage-${stages[g.stage].key}">
        <summary class="row"><strong>${escape(g.name)}</strong>
          <span class="rate" aria-label="${g.fps} FPS">${g.fps}</span>
          <span class="target" aria-label="Target ${g.target || 'unknown'}">${g.target || '—'}</span>
          <span class="state">${pips(g.stage)}${stages[g.stage].label}</span>${icon('down')}
        </summary>${notes(g)}
      </details>`,
        )
        .join('') || '<p class="empty">No games match. <button>Clear filters</button></p>'
    $('#matches').textContent = results.length
      ? start + 1 + '–' + (start + visible.length) + ' of ' + results.length + ' games'
      : '0 games'
    prev.disabled = page === 0
    next.disabled = start + limit >= results.length
    if (!visible.length)
      $('.empty button').onclick = () => {
        input.value = ''
        tabs[0].click()
        input.focus()
      }
  }
  $('#benchmarks .stagebar').onclick = (e) => {
    const block = e.target.closest('[data-game]')
    if (!block) return
    const game = games[Number(block.dataset.game)]
    tabs[0].click()
    input.value = game.name
    page = 0
    render()
    $('#results .game')?.setAttribute('open', '')
    $('.controls').scrollIntoView({ block: 'start', behavior: 'smooth' })
  }
  list.onclick = (e) => {
    const btn = e.target.closest('[data-demo]')
    if (btn) play(demos[Number(btn.dataset.demo)])
    const history = e.target.closest('[data-tuning]')
    if (history) openTuning(games[Number(history.dataset.tuning)].name)
  }
  tabs.forEach(
    (button, i) =>
      (button.onclick = () => {
        filter = i
        tabs.forEach((el, j) => el.setAttribute('aria-pressed', i === j))
        page = 0
        render()
      }),
  )
  $('#queue')?.addEventListener('click', () => {
    input.value = ''
    tabs.at(-1).click()
  })
  input.oninput = () => {
    page = 0
    render()
  }
  function move(step) {
    page += step
    render()
    $('.controls').scrollIntoView({ block: 'start' })
  }
  prev.onclick = () => move(-1)
  next.onclick = () => move(1)
  render()
}

function log() {
  if (date) {
    $('.updated time').dateTime = date
    $('.updated time').textContent = fmtDate(date)
  } else $('.updated').hidden = true
  $('#devlog').innerHTML = `
    <h2>Devlog</h2>
    <p class="news">${escape(data.latest || 'Latest project changes from GitHub.')}</p>
    <ol>${commits
      .slice(0, 6)
      .map(
        (c) => `<li><time datetime="${c.date}">${fmtDate(c.date)}</time>
      ${link('commit/' + c.sha, c.subject)}</li>`,
      )
      .join('')}</ol>
    <div class="links">${link('commits/main/', 'All commits')}${source('RESULTS.md', 'Experiment log')}</div>`
}

function header() {
  const bar = $('header'),
    menu = $('.menu')
  const anchors = $$('nav a')
  const sections = anchors.map((a) => $(a.hash))
  function opened(open) {
    bar.classList.toggle('open', open)
    menu.setAttribute('aria-expanded', open)
  }
  menu.onclick = () => opened(!bar.classList.contains('open'))
  document.addEventListener('click', (e) => {
    if (!menu.contains(e.target)) opened(false)
  })
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && bar.classList.contains('open')) {
      opened(false)
      menu.focus()
    }
  })
  function update() {
    bar.classList.toggle('scrolled', scrollY > 48)
    const last = innerHeight + scrollY >= document.documentElement.scrollHeight - 2
    const i = last
      ? anchors.length - 1
      : sections.findLastIndex((s) => s.getBoundingClientRect().top <= innerHeight * 0.35)
    anchors.forEach((a, j) => {
      if (j === i) a.setAttribute('aria-current', 'location')
      else a.removeAttribute('aria-current')
    })
  }
  addEventListener('scroll', update, { passive: true })
  addEventListener('resize', update)
  update()
}
maliResults(games, { escape, source, norm })
gallery()
benchmarks()
const openTuning = tuning(data, { escape, icon, source, norm, fmtDate })
log()
header()
const player = start(
  demos.map((d) => ({
    ...d,
    url: clips['../../demos/' + d.file + '.mp4'],
    poster: thumbnail(d) || '',
  })),
  dialog,
)
$('#watch').onclick = $('#playing').onclick = () => play(player.current())
