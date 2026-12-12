// Small charts for the game sheet and the index. Canvas 2D, crisp at any DPR.

const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const K = 0.022;

export function fitCanvas(cv, h) {
  const dpr = Math.min(devicePixelRatio || 1, 2);
  const w = cv.clientWidth || cv.parentElement.clientWidth;
  cv.width = Math.round(w * dpr);
  cv.height = Math.round(h * dpr);
  cv.style.height = h + 'px';
  const ctx = cv.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, w, h };
}

// Lateness profile -> terrain profile: clamp hitches, compress past two refreshes,
// and blur along the sorted-frame axis so terrace edges become slopes, not walls.
export function shapeQ(q) {
  const c = q.map((v) => { const e = Math.min(v, 80); return e <= 33.333 ? e : 33.333 + (e - 33.333) * 0.6; });
  const out = new Array(c.length);
  const R = 4;
  for (let i = 0; i < c.length; i++) {
    let a = 0, wsum = 0;
    for (let j = -R; j <= R; j++) { const k = Math.min(c.length - 1, Math.max(0, i + j)); const w = R + 1 - Math.abs(j); a += c[k] * w; wsum += w; }
    out[i] = a / wsum;
  }
  return out;
}

// Cross-section of an island: the excess frame time at each radius, mirrored.
export function silhouette(firstRaw, nowRaw) {
  const first = shapeQ(firstRaw), now = shapeQ(nowRaw);
  const W = 76, H = 22, base = 17, scale = 16;
  const KS = 0.0135;
  const prof = (q) => {
    const pts = [];
    for (let i = 0; i <= 40; i++) {
      const x = -1 + (2 * i) / 40;
      const u = Math.min(1, x * x);
      const j = u * 64, j0 = Math.floor(j), j1 = Math.min(64, j0 + 1);
      const ex = Math.min(72, q[j0] + (q[j1] - q[j0]) * (j - j0));
      const h = Math.max(0, ex * KS - 0.09);
      pts.push([W / 2 + x * (W / 2 - 3), base - h * scale]);
    }
    return pts;
  };
  const path = (pts, close) => 'M' + pts.map((p) => p[0].toFixed(1) + ' ' + Math.max(1, p[1]).toFixed(1)).join(' L') + (close ? ' Z' : '');
  const pf = prof(first), pn = prof(now);
  const top = nowRaw[Math.min(3, nowRaw.length - 1)];
  const tier = top > 41.7 ? 't3' : top > 25 ? '' : 't1';
  const dry = pn.some((p) => p[1] < base - 0.3);
  return `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true">
    ${pf.some((p) => p[1] < base - 0.3) ? `<path class="first" d="${path(pf)}"/>` : ''}
    ${dry ? `<path class="nowfill ${tier}" d="${path(pn)} L${W - 3} ${base} L3 ${base} Z"/>` : ''}
    <line class="water" x1="1" x2="${W - 1}" y1="${base}" y2="${base}"/>
  </svg>`;
}

// Frame pacing replay: a marker sweeps at constant speed but the picture only changes
// when the recorded run presented a frame. Late frames show up as hitches you can see.
export class Pacer {
  constructor(rows) {
    this.rows = rows; // [{canvas, ft:[ms*10]}]
    this.playing = false;
    this.t = 0;
    this.period = 2.4;
    for (const r of rows) {
      r.cum = []; let a = 0;
      for (const v of r.ft) { a += v / 10000; r.cum.push(a); }
      r.total = a;
      r.i = 0;
    }
  }
  play() { if (this.playing) return; this.playing = true; this.last = performance.now(); const step = (now) => { if (!this.playing) return; this.tick(now); this.raf = requestAnimationFrame(step); }; this.raf = requestAnimationFrame(step); }
  stop() { this.playing = false; cancelAnimationFrame(this.raf); }
  tick(now) {
    const dt = Math.min(0.1, (now - this.last) / 1000); this.last = now;
    this.t += dt;
    const ink = css('--ink'), sig = css('--signal'), rule = css('--rule');
    for (const r of this.rows) {
      if (!r.total) continue;
      const tt = this.t % r.total;
      // last presented frame at or before tt
      let lo = 0, hi = r.cum.length - 1;
      while (lo < hi) { const m = (lo + hi + 1) >> 1; if (r.cum[m] <= tt) lo = m; else hi = m - 1; }
      const shown = r.cum[lo];
      const { ctx, w, h } = r.fit || (r.fit = fitCanvas(r.canvas, 34));
      ctx.clearRect(0, 0, w, h);
      const pos = (t) => ((t % this.period) / this.period) * (w - 16) + 8;
      // ticks for the presented frames of the last 0.4 s
      ctx.fillStyle = rule;
      for (let j = lo; j >= 0 && shown - r.cum[j] < 0.4; j--) {
        const x = pos(r.cum[j]);
        if (x <= pos(shown) + 0.5) ctx.fillRect(Math.round(x), 8, 1, h - 16);
      }
      ctx.fillStyle = r.now ? sig : ink;
      ctx.fillRect(Math.round(pos(shown)) - 3, 6, 6, h - 12);
    }
  }
}

// Frame times of two runs, first 15 s. Gridlines at whole screen refreshes.
export function traceChart(host, first, last, tip) {
  const cv = document.createElement('canvas');
  host.appendChild(cv);
  const H = 190, padL = 34, padB = 22, padT = 8;
  const series = [
    { name: 'First benchmark', ft: first.ft, color: css('--ink-3'), width: 1 },
    { name: 'Now', ft: last.ft, color: css('--signal'), width: 1.4 },
  ];
  const secs = 15;
  const maxMs = Math.min(100, Math.max(40, ...series.flatMap((s) => s.ft.slice(0, 900)).map((v) => v / 10)) + 6);
  const draw = (hx) => {
    const { ctx, w, h } = fitCanvas(cv, H);
    const X = (t) => padL + (t / secs) * (w - padL - 6);
    const Y = (ms) => padT + (1 - ms / maxMs) * (h - padT - padB);
    ctx.clearRect(0, 0, w, h);
    ctx.font = '11px Archivo, sans-serif';
    ctx.fillStyle = css('--ink-2');
    ctx.strokeStyle = css('--rule');
    ctx.lineWidth = 1;
    for (let r = 1; r * 16.667 < maxMs; r++) {
      const y = Math.round(Y(r * 16.667)) + 0.5;
      ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(w - 6, y); ctx.stroke();
      ctx.textAlign = 'right'; ctx.fillText((r * 16.667).toFixed(1), padL - 6, y + 4);
    }
    ctx.textAlign = 'center';
    for (let s = 0; s <= secs; s += 5) { ctx.textAlign = s === 0 ? 'left' : s === secs ? 'right' : 'center'; ctx.fillText(s + ' s', X(s), h - 6); }
    for (const s of series) {
      ctx.strokeStyle = s.color; ctx.lineWidth = s.width; ctx.lineJoin = 'round';
      ctx.beginPath();
      let t = 0;
      for (let i = 0; i < s.ft.length; i++) {
        const ms = s.ft[i] / 10;
        const x = X(t), y = Y(Math.min(ms, maxMs));
        i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
        t += ms / 1000;
        if (t > secs) break;
      }
      ctx.stroke();
    }
    if (hx != null) {
      ctx.strokeStyle = css('--ink'); ctx.globalAlpha = 0.4;
      ctx.beginPath(); ctx.moveTo(Math.round(hx) + 0.5, padT); ctx.lineTo(Math.round(hx) + 0.5, h - padB); ctx.stroke();
      ctx.globalAlpha = 1;
    }
    return { X, w };
  };
  let geo = draw();
  const at = (ft, sec) => { let t = 0; for (const v of ft) { t += v / 10000; if (t >= sec) return v / 10; } return null; };
  cv.addEventListener('pointermove', (e) => {
    const r = cv.getBoundingClientRect();
    const x = e.clientX - r.left;
    const sec = ((x - padL) / (geo.w - padL - 6)) * secs;
    if (sec < 0 || sec > secs) { tip.hide(); draw(); return; }
    draw(x);
    const a = at(series[0].ft, sec), b = at(series[1].ft, sec);
    tip.show(e.clientX, e.clientY, `${sec.toFixed(1)} s<br>First benchmark ${a != null ? a.toFixed(1) + ' ms' : 'ended'}<br>Now ${b != null ? b.toFixed(1) + ' ms' : 'ended'}`);
  });
  cv.addEventListener('pointerleave', () => { tip.hide(); draw(); });
  const ro = new ResizeObserver(() => { geo = draw(); });
  ro.observe(host);
  return cv;
}

// Every run of a game across the week, with the record line the map follows.
export function runsChart(host, g, warp, fmt, tip) {
  const cv = document.createElement('canvas');
  host.appendChild(cv);
  const H = 170, padL = 30, padB = 22, padT = 10;
  const runs = g.runs || [];
  const ks = g.keyframes || [];
  const fpsMax = Math.max(g.target, ...runs.map((r) => r[1])) + 2;
  const fpsMin = Math.max(0, Math.min(...runs.map((r) => r[1]), g.target) - 4);
  let pts = [];
  const draw = (hi) => {
    const { ctx, w, h } = fitCanvas(cv, H);
    const X = (t) => padL + warp.sOf(t) * (w - padL - 8);
    const Y = (f) => padT + (1 - (f - fpsMin) / (fpsMax - fpsMin)) * (h - padT - padB);
    ctx.clearRect(0, 0, w, h);
    ctx.font = '11px Archivo, sans-serif';
    ctx.fillStyle = css('--ink-2'); ctx.strokeStyle = css('--rule'); ctx.lineWidth = 1;
    // day ticks
    ctx.textAlign = 'left';
    let lastX = -99;
    for (const d of warp.days) {
      const x = Math.round(X(d.t)) + 0.5;
      ctx.beginPath(); ctx.moveTo(x, padT); ctx.lineTo(x, h - padB); ctx.stroke();
      const tw = ctx.measureText(d.short).width;
      if (x - lastX > tw + 10 && x + tw + 3 < w) { ctx.fillText(d.short, x + 3, h - 6); lastX = x; }
    }
    // target
    const ty = Math.round(Y(g.target)) + 0.5;
    ctx.setLineDash([3, 3]); ctx.strokeStyle = css('--ink-2');
    ctx.beginPath(); ctx.moveTo(padL, ty); ctx.lineTo(w - 8, ty); ctx.stroke(); ctx.setLineDash([]);
    ctx.textAlign = 'right'; ctx.fillText(String(g.target), padL - 6, ty + 4);
    const step = g.target === 30 ? 10 : 20;
    for (let f = Math.ceil(fpsMin / step) * step; f < fpsMax; f += step) {
      if (Math.abs(f - g.target) < 4) continue;
      ctx.fillText(String(f), padL - 6, Y(f) + 4);
    }
    // runs
    pts = runs.map((r) => ({ x: X(r[0]), y: Y(r[1]), r }));
    ctx.fillStyle = css('--ink'); ctx.globalAlpha = 0.28;
    for (const p of pts) { ctx.beginPath(); ctx.arc(p.x, p.y, 2.4, 0, Math.PI * 2); ctx.fill(); }
    ctx.globalAlpha = 1;
    // record step line
    if (ks.length) {
      ctx.strokeStyle = css('--signal'); ctx.lineWidth = 2;
      ctx.beginPath();
      ks.forEach((k, i) => { const x = X(k.t), y = Y(k.fps); if (i) { ctx.lineTo(x, Y(ks[i - 1].fps)); ctx.lineTo(x, y); } else ctx.moveTo(x, y); });
      ctx.lineTo(w - 8, Y(ks[ks.length - 1].fps));
      ctx.stroke();
    }
    if (hi) {
      ctx.strokeStyle = css('--paper-2'); ctx.lineWidth = 2; ctx.fillStyle = css('--ink');
      ctx.beginPath(); ctx.arc(hi.x, hi.y, 4.5, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    }
  };
  draw();
  cv.addEventListener('pointermove', (e) => {
    const r = cv.getBoundingClientRect();
    const x = e.clientX - r.left, y = e.clientY - r.top;
    let best = null, bd = 400;
    for (const p of pts) { const d = (p.x - x) ** 2 + (p.y - y) ** 2; if (d < bd) { bd = d; best = p; } }
    if (!best) { tip.hide(); draw(); return; }
    draw(best);
    tip.show(e.clientX, e.clientY, `${fmt(best.r[0])}<br>${best.r[1].toFixed(2)} fps`);
  });
  cv.addEventListener('pointerleave', () => { tip.hide(); draw(); });
  new ResizeObserver(() => draw()).observe(host);
  return cv;
}
