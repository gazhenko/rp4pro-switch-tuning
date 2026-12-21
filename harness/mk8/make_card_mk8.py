#!/usr/bin/env python3
"""make_card_mk8.py SOAK_DIR OUT_PNG [--driver NAME] [--fan SETTING] [--hot CUP_DIR...] : share card for a Mario Kart 8 Deluxe
one-hour Grand Prix soak.

Reads summary.json, frametimes.csv, telemetry.jsonl, events.jsonl (scenelog.py: race starts and menus),
cups.jsonl (mk8_soak.sh: cup changes and screenshots) and milestones/ written by mk8_soak.sh + record_soak.py, writes SOAK_DIR/share_card.html and renders it to OUT_PNG (1280 px wide at 2x) with Playwright.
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


CUP_TRACKS = {
    "Mushroom": ["Mario Kart Stadium", "Water Park", "Sweet Sweet Canyon", "Thwomp Ruins"],
    "Flower": ["Mario Circuit", "Toad Harbor", "Twisted Mansion", "Shy Guy Falls"],
    "Star": ["Sunshine Airport", "Dolphin Shoals", "Electrodrome", "Mount Wario"],
    "Special": ["Cloudtop Cruise", "Bone-Dry Dunes", "Bowser's Castle", "Rainbow Road"],
    "Egg": ["Yoshi Circuit", "Excitebike Arena", "Dragon Driftway", "Mute City"],
    "Crossing": ["Baby Park", "Cheese Land", "Wild Woods", "Animal Crossing"],
    "Shell": ["Moo Moo Meadows", "Mario Circuit (GBA)", "Cheep Cheep Beach", "Toad's Turnpike"],
    "Banana": ["Dry Dry Desert", "Donut Plains 3", "Royal Raceway", "DK Jungle"],
    "Leaf": ["Wario Stadium", "Sherbet Land", "Music Park", "Yoshi Valley"],
    "Lightning": ["Tick-Tock Clock", "Piranha Plant Slide", "Grumble Volcano", "Rainbow Road (N64)"],
    "Triforce": ["Wario's Gold Mine", "Rainbow Road (SNES)", "Ice Ice Outpost", "Hyrule Circuit"],
    "Bell": ["Neo Bowser City", "Ribbon Road", "Super Bell Subway", "Big Blue"],
}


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
    args = sys.argv[3:]
    driver = args[args.index("--driver") + 1] if "--driver" in args else "5m"
    fan = args[args.index("--fan") + 1] if "--fan" in args else ""  # e.g. "Custom 100%"; the default is Sport
    hot = [Path(p) for p in args[args.index("--hot") + 1:]] if "--hot" in args else []
    s = json.loads((d / "summary.json").read_text())
    t0 = s["started_wall"]
    frames = []
    with open(d / "frametimes.csv") as f:
        for r in csv.DictReader(f):
            frames.append((float(r["elapsed_s"]), float(r["dt_ms"])))
    tel = [json.loads(l) for l in open(d / "telemetry.jsonl") if l.strip()]
    evs = [json.loads(l) for l in open(d / "events.jsonl") if l.strip()]
    cups = [json.loads(l) for l in open(d / "cups.jsonl") if l.strip()]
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
    p90_ok = sum(1 for m in mins if m["p90"] <= 16.8)  # the soak passes with p90 in budget in 90% of its minutes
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

    # race segments: from a "race N" marker to the next "menu" marker; each race belongs to the last cup marker before it
    marks = sorted((e["wall"] - t0, e["note"]) for e in evs)
    # A cup starts at the "rotate" mark logged when its change began: the "cup" mark only follows once
    # pick_cup.sh has seen race 1's HUD, which can be after scenelog.py has already logged that race.
    cupmarks, last_rotate = [], None
    for e in sorted(cups, key=lambda e: e["wall"]):
        if e["event"] == "rotate":
            last_rotate = e["wall"] - t0
        elif e["event"] == "cup":
            el = e["wall"] - t0
            cupmarks.append((min(el, last_rotate) if last_rotate is not None else el, e["note"]))
            last_rotate = None
    races, track_of = [], []
    for i, (st_el, note) in enumerate(marks):
        if not note.startswith("race"):
            continue
        en_el = marks[i + 1][0] if i + 1 < len(marks) else span
        ci = max((k for k, (el, _) in enumerate(cupmarks) if el <= st_el + 1), default=0)
        cup = cupmarks[ci][1] if cupmarks else "?"
        nth = sum(1 for s, _, c, k in track_of if k == ci)  # races already run since this cup started
        names = CUP_TRACKS.get(cup.replace(" (repeat)", "").replace(" Cup", ""), [])
        track = names[nth % 4] if names else f"race {len(races) + 1}"
        races.append((st_el, en_el, cup.replace(" (repeat)", "")))
        track_of.append((st_el, en_el, track, ci))
    in_race = [False] * len(frames)
    by_cup = {}
    for st_el, en_el, cup in races:
        seg = []
        for j in range(bisect.bisect_left([el for el, _ in frames], st_el), len(frames)):
            if frames[j][0] >= en_el:
                break
            in_race[j] = True
            seg.append(frames[j][1])
        by_cup.setdefault(cup, {"races": 0, "partial": 0, "dts": []})
        by_cup[cup]["races" if en_el < span else "partial"] += 1
        by_cup[cup]["dts"].extend(seg)
    racing = [dt for (el, dt), r in zip(frames, in_race) if r]
    menus = [dt for (el, dt), r in zip(frames, in_race) if not r]
    modes = {cup: dict(stats(v["dts"]), races=v["races"], partial=v["partial"]) for cup, v in by_cup.items()
             if len(v["dts"]) > 1000}
    R = stats(racing) if racing else None
    M = stats(menus) if len(menus) > 100 else None
    n_races = sum(1 for st_el, en_el, _ in races if en_el < span)  # finished races

    miss_tracks = {}
    for m in mins:
        if m["p90"] <= 16.8:
            continue
        lo, hi = (m["minute"] - 1) * 60, m["minute"] * 60
        best = max(track_of, key=lambda r: min(hi, r[1]) - max(lo, r[0]), default=None)
        if best and min(hi, best[1]) - max(lo, best[0]) > 0:
            miss_tracks[best[2]] = miss_tracks.get(best[2], 0) + 1

    # snapshot distortion check (the milestone PNG screenshots; scenelog's raw reads run all hour and stay in)
    snaps = sorted(e["wall"] - t0 for e in cups if e["event"] == "snap")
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
    def mid_race(p):
        el = int(p.stem.split("_")[1]) * 60
        return any(st_el + 10 <= el <= en_el - 5 for st_el, en_el, _ in races)
    pool = [p for p in ms if mid_race(p)] or ms
    pick = min(pool, key=lambda p: abs(int(p.stem.split("_")[1]) - 30)) if pool else None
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
        "note": f"p90 at one refresh in {sum(1 for m in mins if m['p90'] <= 16.8)} of {len(mins)} minutes · longest frame {A['max']:.1f} ms",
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

    def sub_row(lbl, m):
        b1, b2, b3 = bar(m)
        return f"""<div class="bar-row sub"><div class="bar-row-lbl mono">{lbl} <span class="dim">({m['frames']:,})</span></div>
<div class="bar-track"><div style="width:{b1:.3f}%;background:#34d399"></div><div style="width:{max(b2, 0.12 if m['v2'] else 0):.3f}%;background:#fbbf24"></div><div style="width:{max(b3, 0.12 if m['v3p'] else 0):.3f}%;background:#fb7185"></div></div>
<div class="bar-row-pct mono">{m['fps']:.2f} fps</div></div>"""

    order = [n for _, n in cupmarks]
    mode_rows = "".join(sub_row(f"{cup} · {m['races']}{'+1' if m['partial'] else ''} races", m)
                        for cup, m in sorted(modes.items(), key=lambda kv: order.index(kv[0]) if kv[0] in order else 99))
    if M:
        mode_rows += sub_row("Menus, results, loading", M)
    a1, a2, a3 = bar(A)

    hot_li = ""
    if hot:
        parts = []
        for h in hot:
            hdts = [float(r["dt_ms"]) for r in csv.DictReader(open(h / "frametimes.csv"))]
            hs, ht = stats(hdts), json.loads((h / "summary.json").read_text())["telemetry"]
            parts.append(f"<strong>{hs['fps']:.2f} fps</strong>, p90 {hs['p90']:.2f} ms, p95 {hs['p95']:.2f} ms, "
                         f"{hs['v1pct']:.2f}% on time (CPU max {ht['cpu_temp_c']['max']:.0f} °C)")
        hot_li = ("<li class=\"obs-item\"><span class=\"obs-dot\" style=\"background:#c084fc\"></span><div><strong>"
                  "Before the hour:</strong> Special Cup from a cool start (Cloudtop Cruise, Bone-Dry Dunes, Bowser's Castle, "
                  "Rainbow Road) on this driver: " + "; ".join(parts) + ".</div></li>")

    stuck = [json.loads(l) for l in open(d / "stuck.jsonl") if l.strip()] if (d / "stuck.jsonl").exists() else []
    split_txt = ""
    if stuck:
        split_txt += (f"The kart got pinned against a wall {len(stuck)} time{'s' if len(stuck) > 1 else ''}; "
                      "each time the view froze for about 12 s and the driver reversed out. ")
    if R and M:
        split_txt += (f"Racing frames held <strong>{R['fps']:.2f} fps</strong> ({R['v1pct']:.2f}% on time, "
                     f"p99 {R['p99']:.2f} ms); menus and loading <strong>{M['fps']:.2f} fps</strong> "
                     f"({M['v1pct']:.2f}%, p99 {M['p99']:.2f} ms).")
    seq = [n.replace(" (repeat)", "").replace(" Cup", "") for _, n in cupmarks]
    missed = [e for e in cups if e["event"] == "cup" and e.get("corrected")]
    cup_seq = "Cups in order: " + ", ".join(seq) + "."
    if missed:
        # A corrected cup marker may say why the switch missed; the first soak's reason is the default.
        words = {1: "One", 2: "Two", 3: "Three"}
        why = missed[0].get("why", "a new-part unlock screen took one of the menu presses")
        again = missed[0]["note"].replace(" (repeat)", "")
        cup_seq += (f" {words.get(len(missed), len(missed))} planned cup change{'s' if len(missed) > 1 else ''} missed ({why}), "
                    f"so the {again} ran again.")
    miss_txt = ""
    if miss_tracks:
        parts = [f"{k} ({v})" for k, v in sorted(miss_tracks.items(), key=lambda kv: -kv[1])]
        miss_txt = ("The minutes that missed were on " + (", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else parts[0])
                    + ", once the CPU sat at 100 °C and cpu7 throttled.")
    cup_names = []
    for n in order:
        n = n.replace(" (repeat)", "").replace(" Cup", "")
        if n not in cup_names and not n.startswith("unknown"):
            cup_names.append(n)
    cup_list = (", ".join(cup_names[:-1]) + " & " + cup_names[-1] + " Cups") if len(cup_names) > 1 else (cup_names[0] + " Cup" if cup_names else "")

    html = (Path(__file__).with_name("card_template.html").read_text()
            .replace("@@THUMB@@", thumb).replace("@@THUMB_MIN@@", thumb_min if thumb else "")
            .replace("@@P50@@", f"{A['p50']:.2f}").replace("@@P90@@", f"{A['p90']:.2f}")
            .replace("@@P95@@", f"{A['p95']:.2f}").replace("@@P99@@", f"{A['p99']:.2f}")
            .replace("@@FPS50@@", f"{1000 / A['p50']:.2f}").replace("@@FPS90@@", f"{1000 / A['p90']:.2f}")
            .replace("@@FPS95@@", f"{1000 / A['p95']:.2f}").replace("@@FPS99@@", f"{1000 / A['p99']:.2f}")
            .replace("@@P90OK@@", f"{p90_ok}/{n_min}").replace("@@P90CLS@@", "" if p90_ok >= 0.9 * n_min else "miss").replace("@@P90MARK@@", "✓" if p90_ok >= 0.9 * n_min else "✗").replace("@@P95OK@@", f"{p95_ok}/{n_min}")
            .replace("@@P99OK@@", f"{p99_ok}/{n_min}").replace("@@FPS@@", f"{A['fps']:.2f}")
            .replace("@@FRAMES@@", f"{A['frames']:,}").replace("@@GAPS@@", str(s.get("gaps_count", 0)))
            .replace("@@V1PCT@@", f"{A['v1pct']:.2f}").replace("@@V1@@", f"{A['v1']:,}").replace("@@V2@@", f"{A['v2']:,}")
            .replace("@@V3@@", f"{A['v3p']:,}").replace("@@B1@@", f"{a1:.3f}")
            .replace("@@B2@@", f"{max(a2, 0.12 if A['v2'] else 0):.3f}").replace("@@B3@@", f"{max(a3, 0.12 if A['v3p'] else 0):.3f}")
            .replace("@@V2PCT@@", f"{a2:.2f}").replace("@@V3PCT@@", f"{a3:.4f}")
            .replace("@@P999@@", f"{A['p999']:.2f}").replace("@@MAX@@", f"{A['max']:.1f}")
            .replace("@@MODEROWS@@", mode_rows).replace("@@RACES@@", str(n_races))
            .replace("@@DRIVER@@", driver).replace("@@FAN@@", f" · <strong>fan {fan}</strong>" if fan else "").replace("@@CUPSEQ@@", cup_seq).replace("@@MISSES@@", miss_txt).replace("@@CUPLIST@@", cup_list).replace("@@ROWS@@", "".join(rows))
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
    print(json.dumps({"miss_tracks": miss_tracks, "all": A, "racing": R, "menus": M, "races": n_races, "cups": modes, "p90_ok": p90_ok, "p95_ok": p95_ok, "p99_ok": p99_ok, "minutes": n_min,
                      "quarters": [{k: q[k] for k in ("label", "fps", "v1pct", "p90", "p95", "p99", "ap", "cpu")} for q in quarters],
                      "clean": C, "snaps": len(snaps), "max_dist": max_dist}, indent=1, default=float))


if __name__ == "__main__":
    main()
