#!/usr/bin/env python3
"""make_card_mpr.py SOAK_DIR OUT_PNG [--hot JSON...] : share card for a Metroid Prime Remastered one-hour soak.

Reads summary.json, frametimes.csv, telemetry.jsonl, events.jsonl and milestones/ written by mpr_soak.sh +
record_soak.py, writes SOAK_DIR/share_card.html and renders it to OUT_PNG (1280 px wide at 2x) with Playwright.
Percentiles are nearest-rank over every recorded frame. At 60 Hz one refresh is 16.67 ms: a frame under 25 ms
counts as on time (1v), 25-42 ms as 2v, 42 ms and up as 3v+."""
import base64
import bisect
import csv
import json
import math
import os
import statistics
import subprocess
import sys
from pathlib import Path

REPO_WEB = Path(os.environ.get("REPO_WEB", Path(__file__).resolve().parents[2] / "web"))
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def pct(vals, q):
    s = sorted(vals)
    return s[max(0, min(len(s) - 1, math.ceil(q * len(s)) - 1))]


def stats(dts):
    n = len(dts)
    v1 = sum(1 for x in dts if x < 25.0)
    v2 = sum(1 for x in dts if 25.0 <= x < 42.0)
    return {
        "frames": n, "fps": n / (sum(dts) / 1000.0),
        "p50": pct(dts, .50), "p90": pct(dts, .90), "p95": pct(dts, .95), "p99": pct(dts, .99), "p999": pct(dts, .999),
        "max": max(dts), "v1": v1, "v2": v2, "v3p": n - v1 - v2, "v1pct": 100.0 * v1 / n,
    }


def main():
    d = Path(sys.argv[1]).resolve()
    out_png = Path(sys.argv[2]).resolve()
    hot = []
    if "--hot" in sys.argv:
        hot = [json.loads(Path(p).read_text()) for p in sys.argv[sys.argv.index("--hot") + 1:]]
    s = json.loads((d / "summary.json").read_text())
    t0 = s["started_wall"]
    frames = []
    with open(d / "frametimes.csv") as f:
        for r in csv.DictReader(f):
            frames.append((float(r["elapsed_s"]), float(r["dt_ms"])))
    tel = [json.loads(l) for l in open(d / "telemetry.jsonl") if l.strip()]
    evs = [json.loads(l) for l in open(d / "events.jsonl") if l.strip()]
    dts = [dt for _, dt in frames]
    A = stats(dts)
    T = s["telemetry"]
    span = frames[-1][0]

    # per minute
    mins = []
    for m in range(int(math.ceil(span / 60.0))):
        md = [dt for el, dt in frames if m * 60 <= el < (m + 1) * 60]
        mt = [t for t in tel if m * 60 <= t["elapsed_s"] < (m + 1) * 60]
        if len(md) < 600 or not mt:
            continue
        st = stats(md)
        st.update(minute=m + 1, ap=statistics.mean(t["ap_temp_c"] for t in mt),
                  cpu=statistics.mean(t["cpu_temp_c"] for t in mt))
        mins.append(st)
    n_min = len(mins)
    p90_ok = sum(1 for m in mins if m["p90"] <= 16.8)
    p95_ok = sum(1 for m in mins if m["p95"] <= 16.8)
    p99_ok = sum(1 for m in mins if m["p99"] <= 16.8)

    # quarters
    qlen = span / 4.0
    quarters = []
    for q in range(4):
        lo, hi = q * qlen, (q + 1) * qlen + (1 if q == 3 else 0)
        qd = [dt for el, dt in frames if lo <= el < hi]
        qt = [t for t in tel if lo <= t["elapsed_s"] < hi]
        st = stats(qd)
        st.update(label=f"Q{q + 1} ({lo / 60:02.0f}–{min(hi, span) / 60:02.0f}m)",
                  ap=statistics.mean(t["ap_temp_c"] for t in qt), cpu=statistics.mean(t["cpu_temp_c"] for t in qt),
                  gpu=statistics.mean(t["gpu_load_pct"] for t in qt),
                  rss=statistics.mean(t["rss_mb"] for t in qt if t["rss_mb"] > 0) / 1024.0)
        quarters.append(st)

    # block split (ball vs first person) from markers; skip 3 s after each boundary (unmorph / morph transitions)
    blocks = sorted(((e["wall_ts"] - t0, e["note"]) for e in evs if e.get("event") == "block"))
    end_el = next((e["wall_ts"] - t0 for e in evs if e.get("event") == "end"), span)
    by_mode = {"ball": [], "fp": []}
    for i, (st_el, note) in enumerate(blocks):
        en_el = blocks[i + 1][0] if i + 1 < len(blocks) else end_el
        mode = note.split()[0]
        by_mode.setdefault(mode, []).extend(dt for el, dt in frames if st_el + 3 <= el < en_el)
    modes = {k: stats(v) for k, v in by_mode.items() if len(v) > 1000}

    # snapshot distortion check
    snaps = sorted(e["wall_ts"] - t0 for e in evs if e.get("event") == "snap")
    clean = []
    for el, dt in frames:
        i = bisect.bisect_left(snaps, el)
        if (i < len(snaps) and abs(snaps[i] - el) <= 1.5) or (i > 0 and abs(snaps[i - 1] - el) <= 1.5):
            continue
        clean.append(dt)
    C = stats(clean)
    max_dist = max(abs(C[k] - A[k]) for k in ("p50", "p90", "p95", "p99"))

    # thumbnail
    ms = sorted((d / "milestones").glob("min_*.png"))
    pick = min(ms, key=lambda p: abs(int(p.stem.split("_")[1]) - 30)) if ms else None
    thumb = ""
    if pick:
        jpg = d / "thumb.jpg"
        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "88", "-Z", "520", str(pick), "--out",
                        str(jpg)], check=True, capture_output=True)
        thumb = base64.b64encode(jpg.read_bytes()).decode()
        thumb_min = pick.stem.split("_")[1]

    chart = {
        "m": [m["minute"] for m in mins], "fps": [round(m["fps"], 3) for m in mins],
        "p50": [m["p50"] for m in mins], "p90": [m["p90"] for m in mins], "p95": [m["p95"] for m in mins],
        "p99": [m["p99"] for m in mins], "ap": [round(m["ap"], 2) for m in mins], "cpu": [round(m["cpu"], 2) for m in mins],
        "note": f"p50–p99 within {min(m['p50'] for m in mins):.2f}–{max(m['p99'] for m in mins):.2f} ms in all {len(mins)} minutes · longest frame {A['max']:.1f} ms",
    }

    def bar(st):
        n = st["frames"]
        return 100.0 * st["v1"] / n, 100.0 * st["v2"] / n, 100.0 * st["v3p"] / n

    rows = []
    for q in quarters:
        rows.append(f"""<tr><td class="q-lbl">{q['label']}</td><td class="num bold">{q['fps']:.2f}</td>
<td class="num c-p50">{q['v1pct']:.2f}%</td><td class="num c-p50">{q['p50']:.2f}</td><td class="num c-p90">{q['p90']:.2f}</td>
<td class="num c-p95">{q['p95']:.2f}</td><td class="num c-p99">{q['p99']:.2f}</td><td class="num">{q['cpu']:.0f}° / {q['ap']:.1f}°C</td>
<td class="num">{q['gpu']:.0f}%</td></tr>""")
    rows.append(f"""<tr class="total-row"><td class="q-lbl">Full hour</td><td class="num bold c-p50">{A['fps']:.2f}</td>
<td class="num bold c-p50">{A['v1pct']:.2f}%</td><td class="num c-p50">{A['p50']:.2f}</td><td class="num bold c-p90">{A['p90']:.2f}</td>
<td class="num bold c-p95">{A['p95']:.2f}</td><td class="num bold c-p99">{A['p99']:.2f}</td>
<td class="num">{T['cpu_temp_c']['avg']:.0f}° / {T['ap_temp_c']['avg']:.1f}°C</td><td class="num">{T['gpu_load_pct']['avg']:.0f}%</td></tr>""")

    mode_rows = ""
    for key, lbl in (("ball", "Morph Ball"), ("fp", "First person")):
        if key not in modes:
            continue
        m = modes[key]
        b1, b2, b3 = bar(m)
        mode_rows += f"""<div class="bar-row sub"><div class="bar-row-lbl mono">{lbl} <span class="dim">({m['frames']:,})</span></div>
<div class="bar-track"><div style="width:{b1:.3f}%;background:#34d399"></div><div style="width:{max(b2, 0.12 if m['v2'] else 0):.3f}%;background:#fbbf24"></div><div style="width:{max(b3, 0.12 if m['v3p'] else 0):.3f}%;background:#fb7185"></div></div>
<div class="bar-row-pct mono">{m['fps']:.2f} fps</div></div>"""
    a1, a2, a3 = bar(A)

    hot_li = ""
    if hot:
        parts = []
        for h in hot:
            hs = h.get("summary", h)
            parts.append(f"{hs['label'].split('-hot-')[-1].replace('ball', 'Morph Ball').replace('fp', 'first person')} "
                         f"<strong>{hs['fps_avg']:.2f} fps</strong>, p90 {hs['ft_ms_p90']:.2f} ms, "
                         f"{hs['ontime_le1v_pct']:.2f}% on time at AP {hs['hw']['ap_temp_c']['avg']:.1f} °C")
        hot_li = ("<li class=\"obs-item\"><span class=\"obs-dot\" style=\"background:#c084fc\"></span><div><strong>"
                  "Pre-heated 60 s runs</strong> in the same room after heating the handheld by rolling: "
                  + "; ".join(parts) + ".</div></li>")

    ballp = modes.get("ball"); fpp = modes.get("fp")
    split_txt = ""
    if ballp and fpp:
        split_txt = (f"Morph Ball blocks held <strong>{ballp['fps']:.2f} fps</strong> ({ballp['v1pct']:.2f}% on time, "
                     f"p99 {ballp['p99']:.2f} ms) and first-person blocks <strong>{fpp['fps']:.2f} fps</strong> "
                     f"({fpp['v1pct']:.2f}%, p99 {fpp['p99']:.2f} ms).")

    html = (Path(__file__).with_name("card_template.html").read_text()
            .replace("@@THUMB@@", thumb).replace("@@THUMB_MIN@@", thumb_min if thumb else "")
            .replace("@@P50@@", f"{A['p50']:.2f}").replace("@@P90@@", f"{A['p90']:.2f}")
            .replace("@@P95@@", f"{A['p95']:.2f}").replace("@@P99@@", f"{A['p99']:.2f}")
            .replace("@@FPS50@@", f"{1000 / A['p50']:.2f}").replace("@@FPS90@@", f"{1000 / A['p90']:.2f}")
            .replace("@@FPS95@@", f"{1000 / A['p95']:.2f}").replace("@@FPS99@@", f"{1000 / A['p99']:.2f}")
            .replace("@@P90OK@@", f"{p90_ok}/{n_min}").replace("@@P95OK@@", f"{p95_ok}/{n_min}")
            .replace("@@P99OK@@", f"{p99_ok}/{n_min}").replace("@@FPS@@", f"{A['fps']:.2f}")
            .replace("@@FRAMES@@", f"{A['frames']:,}").replace("@@GAPS@@", str(s.get("gaps_count", 0)))
            .replace("@@V1PCT@@", f"{A['v1pct']:.2f}").replace("@@V1@@", f"{A['v1']:,}").replace("@@V2@@", f"{A['v2']:,}")
            .replace("@@V3@@", f"{A['v3p']:,}").replace("@@B1@@", f"{a1:.3f}")
            .replace("@@B2@@", f"{max(a2, 0.12 if A['v2'] else 0):.3f}").replace("@@B3@@", f"{max(a3, 0.12 if A['v3p'] else 0):.3f}")
            .replace("@@V2PCT@@", f"{a2:.2f}").replace("@@V3PCT@@", f"{a3:.4f}")
            .replace("@@P999@@", f"{A['p999']:.2f}").replace("@@MAX@@", f"{A['max']:.1f}")
            .replace("@@MODEROWS@@", mode_rows).replace("@@ROWS@@", "".join(rows))
            .replace("@@GPU@@", f"{T['gpu_load_pct']['avg']:.1f}").replace("@@APMAX@@", f"{T['ap_temp_c']['max']:.1f}")
            .replace("@@CPUMAX@@", f"{T['cpu_temp_c']['max']:.1f}").replace("@@APQ4@@", f"{quarters[3]['ap']:.1f}")
            .replace("@@FPSQ4@@", f"{quarters[3]['fps']:.2f}").replace("@@SPLIT@@", split_txt).replace("@@HOTLI@@", hot_li)
            .replace("@@SNAPS@@", str(len(snaps))).replace("@@CLEAN@@", f"{C['frames']:,}")
            .replace("@@DISTTXT@@", "leaves every percentile unchanged" if max_dist < 0.0005 else f"moves every percentile by at most {max_dist:.3f} ms")

            .replace("@@RSS@@", f"{T['rss_mb']['avg'] / 1024:.2f}").replace("@@INGAME@@", f"{T.get('in_game_pct', 100):.0f}")
            .replace("@@WALL@@", f"{s['wall_elapsed_s']:,.1f}").replace("@@CHART@@", json.dumps(chart)))
    out_html = d / "share_card.html"
    out_html.write_text(html)
    js = f"""const {{ chromium }} = require('{REPO_WEB}/node_modules/playwright');
(async () => {{ const b = await chromium.launch({{ executablePath: {json.dumps(CHROME)} }});
 const p = await b.newPage({{ viewport: {{ width: 1280, height: 900 }}, deviceScaleFactor: 2 }});
 await p.goto('file://{out_html}'); await p.waitForTimeout(400);
 await p.screenshot({{ path: {json.dumps(str(out_png))}, fullPage: true }}); await b.close(); }})();"""
    (d / "render.cjs").write_text(js)
    subprocess.run(["node", str(d / "render.cjs")], check=True)
    print(json.dumps({"all": A, "modes": modes, "p90_ok": p90_ok, "p95_ok": p95_ok, "p99_ok": p99_ok, "minutes": n_min,
                      "quarters": [{k: q[k] for k in ("label", "fps", "v1pct", "p90", "p95", "p99", "ap", "cpu")} for q in quarters],
                      "clean": C, "snaps": len(snaps), "max_dist": max_dist}, indent=1, default=float))


if __name__ == "__main__":
    main()
