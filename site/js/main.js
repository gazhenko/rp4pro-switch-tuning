import { silhouette, Pacer, traceChart, runsChart } from './charts.js';

const $ = (s, r = document) => r.querySelector(s);
const fill = (k) => $(`[data-fill="${k}"]`);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
const TZ = 'America/New_York';
const fClock = new Intl.DateTimeFormat('en-GB', { timeZone: TZ, weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false });
const fDay = new Intl.DateTimeFormat('en-GB', { timeZone: TZ, weekday: 'short', day: 'numeric', month: 'short' });
const fDayShort = new Intl.DateTimeFormat('en-GB', { timeZone: TZ, weekday: 'short', day: 'numeric' });
const fTime = new Intl.DateTimeFormat('en-GB', { timeZone: TZ, hour: '2-digit', minute: '2-digit', hour12: false });
const clock = (t) => fClock.format(t * 1000).replace(',', '').replace(/\s+at\s+/, ' ');
const day = (t) => fDay.format(t * 1000).replace(',', '');
const hhmm = (t) => fTime.format(t * 1000);
const WORDS = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten'];
const word = (n) => (n <= 10 ? WORDS[n] : String(n));
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const EST = 5 * 3600;

// ------------------------------------------------------------------ tooltip
const tipEl = $('#tip');
const tip = {
  show(x, y, html) {
    tipEl.innerHTML = html; tipEl.hidden = false;
    const r = tipEl.getBoundingClientRect();
    tipEl.style.left = clamp(x + 14, 8, innerWidth - r.width - 8) + 'px';
    tipEl.style.top = clamp(y - r.height - 12, 8, innerHeight - r.height - 8) + 'px';
  },
  hide() { tipEl.hidden = true; },
};

// ------------------------------------------------------------------ time warp
// Scroll advances evenly per benchmark run (plus a floor so nights still pass).
function makeWarp(activity, start, end) {
  const B = 1800;
  const n = Math.max(1, Math.ceil((end - start) / B));
  const counts = new Float64Array(n);
  for (const t of activity) counts[clamp(Math.floor((t - start) / B), 0, n - 1)]++;
  const mean = activity.length / n || 1;
  const cum = new Float64Array(n + 1);
  for (let i = 0; i < n; i++) cum[i + 1] = cum[i] + counts[i] + mean * 0.18;
  const total = cum[n];
  for (let i = 0; i <= n; i++) cum[i] /= total;
  const sOf = (t) => { const x = clamp((t - start) / B, 0, n); const i = Math.min(n - 1, Math.floor(x)); return cum[i] + (cum[i + 1] - cum[i]) * (x - i); };
  const tOf = (s) => {
    s = clamp(s, 0, 1);
    let lo = 0, hi = n;
    while (lo < hi - 1) { const m = (lo + hi) >> 1; if (cum[m] <= s) lo = m; else hi = m; }
    const f = (s - cum[lo]) / Math.max(1e-9, cum[lo + 1] - cum[lo]);
    return start + (lo + f) * B;
  };
  const days = [];
  let d = Math.floor((start - EST) / 86400) * 86400 + EST;
  for (; d < end; d += 86400) {
    const t = Math.max(d, start);
    days.push({ t, s: sOf(t), label: day(t), short: fDayShort.format(t * 1000) });
  }
  const sorted = [...activity].sort((a, b) => a - b);
  const runsBefore = (t) => { let lo = 0, hi = sorted.length; while (lo < hi) { const m = (lo + hi) >> 1; if (sorted[m] <= t) lo = m + 1; else hi = m; } return lo; };
  return { sOf, tOf, days, counts, n, B, start, end, runsBefore };
}

// ------------------------------------------------------------------ page
async function main() {
  const res = await fetch('data/world.json', { cache: 'no-cache' });
  const data = await res.json();
  const games = data.games;
  const byId = Object.fromEntries(games.map((g) => [g.id, g]));
  const warp = makeWarp(data.activity, data.span.start, data.span.end);
  const T = data.totals;
  const wip = games.filter((g) => g.status === 'wip');
  for (const e of data.events) e.s = warp.sOf(e.t);

  // Hero
  fill('lede').innerHTML = `We tuned an open-source GPU driver and the Eden emulator on a Retroid Pocket 4 Pro until heavy Switch games ran at their real frame rates, at 720p. <strong>${T.passing} of ${T.games} games</strong> are there now. Every number on this page comes from a benchmark of real gameplay: ${T.runs.toLocaleString('en-US')} runs, ${(T.frames / 1e6).toFixed(1)} million frames.`;

  // Week: ruler
  document.documentElement.style.setProperty('--week-days', String(Math.max(5, warp.days.length + 1)));
  const ruler = fill('ruler');
  {
    const maxC = Math.max(...warp.counts);
    let bars = '';
    let prev = 0;
    for (let i = 0; i < warp.n; i++) {
      const s0 = warp.sOf(warp.start + i * warp.B), s1 = warp.sOf(warp.start + (i + 1) * warp.B);
      const c = warp.counts[i];
      if (c) bars += `<rect x="${(100 - (c / maxC) * 100).toFixed(1)}%" y="${(s0 * 100).toFixed(2)}%" width="${((c / maxC) * 100).toFixed(1)}%" height="${Math.max(0.15, (s1 - s0) * 100 - 0.05).toFixed(2)}%"/>`;
      prev = s1;
    }
    ruler.innerHTML = `<svg preserveAspectRatio="none"><g class="bars">${bars}</g><line class="cursor" x1="0" x2="100%" y1="0" y2="0"/></svg>` +
      warp.days.map((d) => `<button type="button" class="day" style="top:${(d.s * 100).toFixed(2)}%" data-s="${d.s}" aria-label="Jump to ${esc(d.label)}"><span>${esc(d.short)}</span></button>`).join('');
    ruler.addEventListener('click', (e) => {
      const b = e.target.closest('.day');
      if (!b) return;
      const sec = $('#week');
      const top = sec.offsetTop + Number(b.dataset.s) * (sec.offsetHeight - innerHeight) - innerHeight * 0.35 + 2;
      scrollTo({ top, behavior: reduced ? 'auto' : 'smooth' });
    });
  }
  const cursor = ruler.querySelector('.cursor');

  // Above water
  fill('above-intro').textContent = `${cap(word(wip.length))} games are close, but some of their frames still miss the deadline.`;
  fill('stops').innerHTML = wip.map((g) => {
    const k = g.keyframes[0];
    return `<div class="stop" data-game="${g.id}"><article class="stop-card glass" data-avoid>
      <h3>${esc(g.name)}</h3>
      <div class="stop-figs">
        <div><b class="signal">${esc(g.now)}</b><span>fps now</span></div>
        <div><b>${g.target}</b><span>target</span></div>
        ${k ? `<div><b>${k.fps.toFixed(1)}</b><span>first benchmark</span></div>` : ''}
      </div>
      <p>${esc(g.note)}</p>
      <button type="button" class="link-btn open" data-open="${g.id}">Frame times and every run</button>
    </article></div>`;
  }).join('');

  // Index
  fill('games-title').textContent = `All ${games.length} games`;
  const groups = [
    ['wip', 'Still above water'],
    ['60', '60 fps games'],
    ['30', '30 fps games, at their built-in cap'],
  ];
  fill('index').innerHTML = groups.map(([key, label]) => {
    const list = games.filter((g) => g.group === key);
    if (!list.length) return '';
    return `<tr class="group"><td colspan="5">${label} (${list.length})</td></tr>` + list.map((g) => {
      const ks = g.keyframes;
      const sil = ks.length ? silhouette(ks[0].q, ks[ks.length - 1].q) : '';
      const first = g.start || (ks.length ? `${ks[0].fps.toFixed(1)} on ${day(ks[0].t)}` : '');
      return `<tr class="g ${g.status}" data-game="${g.id}">
        <td class="sil">${sil}</td>
        <td class="name"><button type="button" data-open="${g.id}">${esc(g.name)}</button></td>
        <td class="target num">${g.target}</td>
        <td class="first">${esc(first)}</td>
        <td class="nowv num">${esc(g.now)}${g.status === 'wip' ? '<span class="visually-hidden"> (not there yet)</span>' : ''}</td>
      </tr>`;
    }).join('');
  }).join('');

  // How, clips, latest, rules
  const P = data.prose || {};
  fill('how').innerHTML = (P.how || []).map((h) => `<li><div>${h}</div></li>`).join('');
  fill('how-after').innerHTML = (P.howAfter || []).map((p) => `<p>${p}</p>`).join('');
  fill('measure').innerHTML = (P.measure || []).map((h) => `<li><div>${h}</div></li>`).join('');
  fill('measure-after').innerHTML = (P.measureAfter || []).map((p) => `<p>${p}</p>`).join('');
  fill('rules').innerHTML = (P.rules || []).map((r) => `<li>${r}</li>`).join('');

  const clips = games.filter((g) => g.demo);
  fill('clips').innerHTML = clips.map((g) => `<figure class="clip">
      <button type="button" class="play" data-video="media/${esc(g.demo.video)}" aria-label="Play the ${esc(g.name)} clip"><img src="media/thumbs/${esc(g.demo.thumb)}" alt="" loading="lazy" width="400" height="225"></button>
      <h3>${esc(g.name)}</h3>
      <p>${g.demo.fps ? g.demo.fps.toFixed(1) + ' fps while recording' : ''}${g.demo.scene ? ', ' + esc(g.demo.scene) : ''}</p>
    </figure>`).join('');
  fill('clips').addEventListener('click', (e) => {
    const b = e.target.closest('button.play');
    if (!b) return;
    const v = document.createElement('video');
    v.src = b.dataset.video; v.controls = true; v.autoplay = true; v.playsInline = true;
    v.setAttribute('aria-label', b.getAttribute('aria-label').replace('Play the ', ''));
    b.replaceWith(v);
    v.focus();
  });

  if (data.now) fill('now').innerHTML = `<time>Status note, ${esc(data.now.stamp)}</time><p>${esc(data.now.text)}</p>`;
  {
    const byDay = new Map();
    for (const c of data.commits) {
      const key = Math.floor((c.t - EST) / 86400);
      if (!byDay.has(key)) byDay.set(key, []);
      byDay.get(key).push(c);
    }
    const days = [...byDay.entries()].sort((a, b) => b[0] - a[0]).slice(0, 4);
    fill('days').innerHTML = days.map(([, list]) => `<div class="day"><h3>${esc(day(list[0].t))}</h3><ol>${list.slice(0, 12).map((c) =>
      `<li><time>${hhmm(c.t)}</time><a href="${data.repo}/commit/${c.sha}">${esc(c.text)}</a></li>`).join('')}</ol></div>`).join('');
  }
  fill('built').innerHTML = `Built from commit <a href="${data.repo}/commit/${esc(data.commit)}">${esc(data.commit)}</a> on ${esc(clock(data.generated))} EST. The page rebuilds itself from the repository every day and after every push.`;

  // ------------------------------------------------------------------ world
  let world = null;
  const canvas = $('#world');
  const gl2 = (() => { try { return !!document.createElement('canvas').getContext('webgl2'); } catch { return false; } })();
  if (gl2) {
    try {
      const { World } = await import('./world.js');
      world = new World(canvas, $('#labels'), data, {
        reduced,
        onPick: (id) => openSheet(id),
        onHover: (id, on) => { hover(on ? id : null); },
      });
      world.setActivity(warp);
    } catch (err) {
      console.error(err);
      world = null;
    }
  }
  if (!world) document.documentElement.classList.add('no-webgl');

  let hoverId = null;
  function hover(id) {
    hoverId = id;
    document.querySelectorAll('.index tr.g').forEach((tr) => tr.classList.toggle('hot', tr.dataset.game === id));
    if (world) { world.highlight(id); if (mode === 'games') world.shot('games', { id }); }
  }

  // index interactions
  const idx = fill('index');
  idx.addEventListener('pointerover', (e) => { const tr = e.target.closest('tr.g'); if (tr && tr.dataset.game !== hoverId) hover(tr.dataset.game); });
  idx.addEventListener('pointerleave', () => hover(null));
  idx.addEventListener('focusin', (e) => { const tr = e.target.closest('tr.g'); if (tr) hover(tr.dataset.game); });
  idx.addEventListener('click', (e) => { const tr = e.target.closest('tr.g'); if (tr) openSheet(tr.dataset.game); });
  document.addEventListener('click', (e) => { const b = e.target.closest('[data-open]'); if (b && !b.closest('.index')) openSheet(b.dataset.open); });

  // ------------------------------------------------------------------ logbook
  const evEl = fill('events'), cmEl = fill('commits'), clockEl = fill('clock'), subEl = fill('clock-sub');
  let lastEv = -1, lastCm = -1;
  const commitsAsc = [...data.commits].sort((a, b) => a.t - b.t);
  function logbook(s) {
    const t = warp.tOf(s);
    clockEl.textContent = clock(t);
    clockEl.dateTime = new Date(t * 1000).toISOString();
    const dIdx = warp.days.filter((d) => d.t <= t).length;
    const runs = warp.runsBefore(t);
    subEl.textContent = `Day ${Math.max(1, dIdx)} of ${warp.days.length}. ${runs.toLocaleString('en-US')} benchmark run${runs === 1 ? '' : 's'} so far.`;
    let ne = 0; while (ne < data.events.length && data.events[ne].s <= s) ne++;
    if (ne !== lastEv) {
      lastEv = ne;
      const list = data.events.slice(Math.max(0, ne - 6), ne).reverse();
      evEl.innerHTML = list.length ? list.map((e, i) => {
        const g = byId[e.game];
        const done = e.to >= g.target - 0.6;
        return `<li class="${i === 0 && s - e.s < 0.04 ? 'fresh' : ''} ${done ? 'done' : ''}"><time>${hhmm(e.t)}</time><span>${esc(g.name)} <span class="num">${e.from.toFixed(1)} to ${e.to.toFixed(1)}</span></span></li>`;
      }).join('') : '<li class="empty">No fps records yet. Scroll on.</li>';
    }
    let nc = 0; while (nc < commitsAsc.length && commitsAsc[nc].t <= t) nc++;
    if (nc !== lastCm) {
      lastCm = nc;
      cmEl.innerHTML = commitsAsc.slice(Math.max(0, nc - 2), nc).reverse().map((c) => `<li>${esc(c.text)}</li>`).join('');
    }
    cursor.style.opacity = s <= 0 ? '0' : '';
    cursor.setAttribute('y1', (s * 100).toFixed(2) + '%');
    cursor.setAttribute('y2', (s * 100).toFixed(2) + '%');
  }

  // ------------------------------------------------------------------ scroll
  let mode = 'hero';
  let focusId = null;
  const bar = $('.bar');
  const sections = { week: $('#week'), above: $('#above'), games: $('#games'), paper: $('.paper') };
  const stops = [...document.querySelectorAll('.stop')];
  let ticking = false;
  function onScroll() {
    ticking = false;
    const vh = innerHeight;
    bar.classList.toggle('solid', scrollY > vh * 0.6);
    const wk = sections.week.getBoundingClientRect();
    const ab = sections.above.getBoundingClientRect();
    const gm = sections.games.getBoundingClientRect();
    const pp = sections.paper.getBoundingClientRect();
    const s = clamp((vh * 0.35 - wk.top) / Math.max(1, wk.height - vh), 0, 1);
    logbook(s);
    if (!world) return;
    world.setActive(pp.top > 0);
    world.setAvoid([...document.querySelectorAll('[data-avoid]')].map((el) => el.getBoundingClientRect()).filter((r) => r.bottom > 0 && r.top < vh && r.width));
    if (wk.top > vh * 0.35) {
      mode = 'hero'; world.setProgress(0); world.shot('hero'); world.setLabelMode('normal'); world.lastShot = 'hero';
    } else if (ab.top > vh * 0.5) {
      mode = 'week'; world.setProgress(s); world.shot('week', { s }); world.setLabelMode('normal'); world.lastShot = 'week';
      if (focusId) { focusId = null; world.highlight(null); }
    } else if (gm.top > vh * 0.55) {
      mode = 'above';
      world.setProgress(1);
      let best = null, bd = Infinity;
      for (const st of stops) { const r = st.getBoundingClientRect(); const d = Math.abs(r.top + r.height / 2 - vh / 2); if (d < bd) { bd = d; best = st; } }
      const id = best ? best.dataset.game : null;
      if (id && id !== focusId) { focusId = id; world.highlight(id); }
      if (id) world.shot('focus', { id }); else world.shot('games');
      world.setLabelMode('quiet'); world.lastShot = 'focus';
    } else {
      if (mode !== 'games') { focusId = null; world.highlight(hoverId); }
      mode = 'games'; world.setProgress(1); world.shot('games', { id: hoverId }); world.setLabelMode(hoverId ? 'quiet' : 'normal'); world.lastShot = 'games';
    }
  }
  addEventListener('scroll', () => { if (!ticking) { ticking = true; requestAnimationFrame(onScroll); } }, { passive: true });
  addEventListener('resize', () => onScroll());
  onScroll();
  if (world) {
    world.shot(mode === 'above' ? 'focus' : mode, { jump: true, id: focusId || hoverId, s: 0 });
    onScroll();
    const go = () => world.startReveal();
    (document.fonts ? Promise.race([document.fonts.ready, new Promise((r) => setTimeout(r, 900))]) : Promise.resolve()).then(() => requestAnimationFrame(go));
  }

  // ------------------------------------------------------------------ sheet
  const sheet = $('#sheet');
  const body = fill('sheet');
  let pacer = null;
  function openSheet(id) {
    const g = byId[id];
    if (!g) return;
    const ks = g.keyframes || [];
    const k0 = ks[0], kn = ks[ks.length - 1];
    const tr = g.traces;
    const verdict = g.status === 'wip'
      ? `Not there yet: <strong>${esc(g.now)}</strong> of ${g.target} fps.`
      : g.native ? 'On target: it runs at the original game’s own rates.' : `On target: <strong>${esc(g.now)}</strong> of ${g.target} fps.`;
    body.innerHTML = `
      <h2 id="sheet-title">${esc(g.name)}</h2>
      <p class="verdict ${g.status}">${verdict}</p>
      <div class="figs">
        <div><b>${k0 ? k0.fps.toFixed(1) : '–'}</b><span>First benchmark${k0 ? ', ' + esc(day(k0.t)) : ''}</span></div>
        <div><b>${kn ? kn.fps.toFixed(1) : '–'}</b><span>Best run since${kn ? ', ' + esc(day(kn.t)) : ''}</span></div>
        <div><b>${(g.runs || []).length}</b><span>Benchmark runs</span></div>
      </div>
      <h3>${g.status === 'wip' ? 'What’s in the way' : 'What it took'}</h3>
      <p class="note">${esc(g.note)}</p>
      ${tr ? `
      <h3>Watch the frame pacing</h3>
      <p class="hint">Both markers move at the same speed, but each one only moves when its run put a new frame on screen. Late frames show up as stutter.</p>
      <div class="pacing">
        <div class="pacing-row"><span><b>First benchmark</b>${tr.first.fps.toFixed(1)} fps</span><canvas data-p="first"></canvas></div>
        <div class="pacing-row"><span><b>Now</b>${tr.last.fps.toFixed(1)} fps</span><canvas data-p="last"></canvas></div>
      </div>
      <button type="button" class="link-btn pacing-ctl">${reduced ? 'Play' : 'Pause'}</button>
      <h3>Frame times</h3>
      <p class="hint">The first 15 seconds of each run. Lines sit on whole screen refreshes; ${g.target === 30 ? '33.3 ms is on time for a 30 fps game' : '16.7 ms is on time at 60 fps'}.</p>
      <div class="chart" data-chart="trace"></div>
      <div class="legend"><span class="lg-first"><i></i>First benchmark</span><span class="lg-now"><i></i>Now</span></div>` : ''}
      ${(g.runs || []).length ? `
      <h3>Every run</h3>
      <p class="hint">Each dot is one benchmark run across the week. The line is the best run so far, which is what the map shows.</p>
      <div class="chart" data-chart="runs"></div>` : ''}
      ${g.demo ? `<h3>Clip</h3><video controls preload="none" playsinline poster="media/thumbs/${esc(g.demo.thumb)}" src="media/${esc(g.demo.video)}"></video>` : ''}
      <p class="source">${tr ? `Raw data: <a href="${data.repo}/blob/main/results/${esc(tr.first.file)}">${esc(tr.first.file)}</a> and <a href="${data.repo}/blob/main/results/${esc(tr.last.file)}">${esc(tr.last.file)}</a>. ` : ''}Full notes are in <a href="${data.repo}/blob/main/STATUS.md">STATUS.md</a>.</p>`;
    sheet.showModal();
    sheet.scrollTop = 0;
    if (pacer) pacer.stop();
    pacer = null;
    if (tr) {
      pacer = new Pacer([
        { canvas: body.querySelector('[data-p="first"]'), ft: tr.first.ft },
        { canvas: body.querySelector('[data-p="last"]'), ft: tr.last.ft, now: true },
      ]);
      const ctl = body.querySelector('.pacing-ctl');
      ctl.addEventListener('click', () => { if (pacer.playing) { pacer.stop(); ctl.textContent = 'Play'; } else { pacer.play(); ctl.textContent = 'Pause'; } });
      if (!reduced) pacer.play(); else pacer.tick(performance.now());
      traceChart(body.querySelector('[data-chart="trace"]'), tr.first, tr.last, tip);
    }
    const rc = body.querySelector('[data-chart="runs"]');
    if (rc) runsChart(rc, g, warp, (t) => clock(t), tip);
  }
  sheet.addEventListener('close', () => { if (pacer) pacer.stop(); tip.hide(); });
  sheet.addEventListener('click', (e) => { if (e.target === sheet) sheet.close(); });

  // deep link: #game=<id>
  const m = location.hash.match(/^#game=([\w-]+)/);
  if (m && byId[m[1]]) openSheet(m[1]);
}

main().catch((err) => {
  console.error(err);
  document.documentElement.classList.add('no-webgl');
  const l = fill('lede');
  if (l) l.insertAdjacentHTML('beforeend', ' <em>The live data didn’t load. The full status is on GitHub.</em>');
});
