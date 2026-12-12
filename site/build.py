#!/usr/bin/env python3
"""Build the rp4p.gazhenko.dev site from this repository.

Reads README.md (roster, plain-language status), STATUS.md (the "Right now" note),
results/*.json (every benchmark run, frame by frame) and the git history, and writes a
static site to --out:

    <out>/index.html, css/, js/      copied from site/
    <out>/data/world.json            everything the page draws
    <out>/media/                     demo clips and thumbnails from demos/

Runs locally and in .github/workflows/site.yml (daily and on every push).
Standard library only.
"""

import argparse
import datetime as dt
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
TZ = dt.timezone(dt.timedelta(hours=-5))  # the project keeps EST stamps
REPO_URL = "https://github.com/gazhenko/rp4pro-switch-tuning"
QN = 64  # quantile samples per island

# Curated per-game knowledge the docs don't spell out: how runs are labelled,
# which scene the island should show, and a short name for the map.
# key: README name, normalised by norm().
GAMES = {
    "super mario 3d world": dict(slug="sm3dw", short="3D World", tokens=r"sm3dw|w11|map"),
    "bowser's fury": dict(slug="bowsers-fury", short="Bowser's Fury", tokens=r"bf\w*"),
    "super mario bros. wonder": dict(slug="smb-wonder", short="Wonder", tokens=r"smbw\d*|rp4w\d"),
    "super mario odyssey": dict(slug="super-mario-odyssey", short="Odyssey", tokens=r"smo"),
    "hades": dict(slug="hades", short="Hades", tokens=r"hades\d*|rp4h"),
    "hollow knight: silksong": dict(slug="silksong", short="Silksong", tokens=r"silksong"),
    "pokemon brilliant diamond": dict(slug="pokemon-brilliant-diamond", short="Brilliant Diamond", tokens=r"pbd|rp4pbd|bd"),
    "tinykin": dict(slug="tinykin", short="Tinykin", tokens=r"tinykin"),
    "untitled goose game": dict(slug="untitled-goose-game", short="Goose Game", tokens=r"goose"),
    "sea of stars": dict(slug="sea-of-stars", short="Sea of Stars", tokens=r"sos"),
    "final fantasy iv": dict(slug="ff4", short="FF IV", tokens=r"ff4"),
    "final fantasy vi": dict(slug="ff6", short="FF VI", tokens=r"ff6"),
    "blanc": dict(slug="blanc", short="BLANC", tokens=r"blanc", target=30),
    "final fantasy i": dict(slug="ff1", short="FF I", tokens=r"ff1"),
    "final fantasy ii": dict(slug="ff2", short="FF II", tokens=r"ff2"),
    "final fantasy iii": dict(slug="ff3", short="FF III", tokens=r"ff3"),
    "final fantasy v": dict(slug="ff5", short="FF V", tokens=r"ff5"),
    "cat quest": dict(slug="cat-quest", short="Cat Quest", tokens=r"catq\w*"),
    "animal well": dict(slug="animal-well", short="ANIMAL WELL", tokens=r"animalwell|aw"),
    "celeste": dict(slug="celeste", short="Celeste", tokens=r"celeste"),
    "stardew valley": dict(slug="stardew-valley", short="Stardew Valley", tokens=r"stardew|sv1"),
    "the alto collection": dict(slug="alto-collection", short="Alto", tokens=r"alto"),
    "kirby and the forgotten land": dict(slug="kirby-forgotten-land", short="Kirby", tokens=r"kirby\d*|rp4k"),
    "animal crossing: new horizons": dict(slug="acnh", short="Animal Crossing", tokens=r"acnh"),
    "little kitty, big city": dict(slug="little-kitty-big-city", short="Little Kitty", tokens=r"lkbc"),
    "zelda: tears of the kingdom": dict(slug="totk", short="Tears of the Kingdom", tokens=r"totk\d*"),
    "pokemon: let's go, pikachu!": dict(slug="pokemon-lets-go-pikachu", short="Let's Go", tokens=r"lgp"),
    "octopath traveler": dict(slug="octopath-traveler", short="Octopath", tokens=r"octo"),
    "final fantasy viii remastered": dict(slug="ff8", short="FF VIII", tokens=r"ff8"),
    "final fantasy vii": dict(slug="ff7", short="FF VII", tokens=r"ff7", native=True),
    "zelda: link's awakening": dict(slug="links-awakening", short="Link's Awakening",
                                    tokens=r"(neon)?la(\d+|\d*cfg|fgt\d)?|rp4lc\d*|rp4q1|rp4rb\d",
                                    scene=r"^(?!.*(intro|house|title|menu))"),
    "metroid prime remastered": dict(slug="metroid-prime-remastered", short="Metroid Prime",
                                     tokens=r"mpr\w*", scene=r"(?<!un)ball"),
    "mario kart 8 deluxe": dict(slug="mario-kart-8-deluxe", short="Mario Kart 8",
                                tokens=r"mk8d|mkgp|mk44b?|mk45"),
    "paper mario: the origami king": dict(slug="paper-mario-origami-king", short="Origami King",
                                          tokens=r"pm\w*|rp4pm\w*", scene=r"castle"),
    "lego horizon adventures": dict(slug="lego-horizon", short="LEGO Horizon", tokens=r"lego\w*"),
    "zelda: breath of the wild": dict(slug="botw", short="Breath of the Wild",
                                      tokens=r"botw\w*|b44\w*|b45|nb\d*"),
}
# Runs that measure something other than 720p play (resolution diagnostics).
EXCLUDE = re.compile(r"(^|-)(half|res0\d+|0\d*x|[a-z]*0(75|50)|docked)(-|$)")


def norm(name):
    s = name.lower().replace("é", "e").replace("’", "'")
    return re.sub(r"\s+", " ", s).strip()


def slugify(name):
    return re.sub(r"[^a-z0-9]+", "-", norm(name)).strip("-")


def plain(md):
    """Markdown cell or paragraph -> plain text."""
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", md)
    s = s.replace("**", "").replace("`", "").replace("\\", "")
    return re.sub(r"\s+", " ", s).strip()


def numbers(s):
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", s)]


def git(*args):
    try:
        return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True, check=True).stdout
    except Exception:
        return ""


# ---------------------------------------------------------------- README roster

ROMAN = {"I", "II", "III", "IV", "V", "VI", "VII", "VIII"}


def expand_names(cell):
    out = []
    for part in [p.strip() for p in cell.split(" · ") if p.strip()]:
        m = re.match(r"^(FINAL FANTASY) ([IVX, ]+)$", part)
        if m and "," in m.group(2):
            out += [f"{m.group(1)} {r.strip()}" for r in m.group(2).split(",") if r.strip() in ROMAN]
        else:
            out.append(part)
    return out


def parse_readme(text):
    games, section = [], None
    for line in text.splitlines():
        h = re.match(r"^###\s+(.*)", line)
        if h:
            t = h.group(1).lower()
            section = "60" if t.startswith("60") else "30" if t.startswith("30") else "wip" if "worked on" in t else None
            continue
        if line.startswith("## "):
            section = None
        if section and line.startswith("|") and not re.match(r"^\|\s*-", line):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 4 or cells[0] == "Game":
                continue
            names, now, third, fourth = cells[0], cells[1], cells[2], cells[3]
            for name in expand_names(names):
                g = dict(name=plain(name), now=plain(now), group=section)
                bold = re.findall(r"\*\*([^*]+)\*\*", now)
                g["nowShort"] = plain(bold[-1] if section == "wip" and len(bold) > 1 else (bold[0] if bold else now))
                if section == "wip":
                    g["target"] = int(numbers(third)[0]) if numbers(third) else 60
                    g["start"] = ""
                    g["note"] = plain(fourth)
                else:
                    g["target"] = 60 if section == "60" else 30
                    g["start"] = plain(third)
                    g["note"] = plain(fourth)
                games.append(g)
    stamp = re.search(r"\*Last updated ([^.]+?)\.", text)
    claim = re.search(r"\*\*(\d+) of (\d+) games\*\* hit their target", text)
    return games, (stamp.group(1) if stamp else ""), claim


def inline_html(md):
    """Escape, then keep **bold**, `code` and [links](url) from the README."""
    import html as _h
    s = _h.escape(re.sub(r"\s+", " ", md).strip(), quote=False)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)",
               lambda m: f'<a href="{m.group(2) if m.group(2).startswith("http") else REPO_URL + "/blob/main/" + m.group(2)}">{m.group(1)}</a>', s)
    return s


def section(text, title):
    m = re.search(r"^## " + re.escape(title) + r"\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1) if m else ""


def list_items(block, numbered):
    items, cur = [], None
    for line in block.splitlines():
        m = re.match(r"^(\d+)\.\s+(.*)" if numbered else r"^-\s+(.*)", line)
        if m:
            cur = [m.group(m.lastindex)]
            items.append(cur)
        elif cur is not None and line.startswith("  ") and line.strip():
            cur.append(line.strip())
        elif not line.strip():
            cur = None if numbered is False else cur
        else:
            cur = None
    return [inline_html(" ".join(i)) for i in items]


def paragraphs_after_list(block):
    paras, buf, in_list = [], [], False
    for line in block.splitlines():
        if re.match(r"^(\d+\.|-)\s", line):
            in_list = True
            continue
        if in_list and line.startswith("   "):
            continue
        if not line.strip():
            if buf:
                paras.append(inline_html(" ".join(buf)))
                buf = []
            continue
        if in_list and not line.startswith(("|", "!", "<")):
            buf.append(line.strip())
    if buf:
        paras.append(inline_html(" ".join(buf)))
    return paras


def parse_prose(text):
    intro = text.split("## ", 1)[0]
    rules_block = intro.split("The rules we hold ourselves to:", 1)[-1]
    return dict(
        rules=list_items(rules_block.split("*Last updated")[0], False),
        how=list_items(section(text, "How we got here"), True),
        howAfter=paragraphs_after_list(section(text, "How we got here")),
        measure=list_items(section(text, "How we measure"), True),
        measureAfter=paragraphs_after_list(section(text, "How we measure")),
    )


def parse_demos(text):
    demos = {}
    pat = re.compile(
        r'<a href="demos/([^"]+\.mp4)"><img src="demos/thumbs/([^"]+)"[^>]*></a><br><b>([^<]+)</b><br>([^<]*?) fps while recording(?: \(([^)]*)\))?')
    for m in pat.finditer(text):
        fps = re.match(r"\s*([\d.]+)", m.group(4))
        demos[norm(m.group(3).replace("&#39;", "'"))] = dict(
            video=m.group(1), thumb=m.group(2), fps=float(fps.group(1)) if fps else None, scene=m.group(5) or "")
    return demos


def parse_status_now(text):
    m = re.search(r"\*\*Right now \(([^)]*)\):\*\*\s*(.+)", text)
    if not m:
        return None
    body = plain(m.group(2))
    # Keep it to the opening sentences; the rest is in STATUS.md.
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z*])", body)
    out = ""
    for s in sentences:
        if len(out) + len(s) > 520 and out:
            break
        out += (" " if out else "") + s
    return dict(stamp=m.group(1), text=out)


# ---------------------------------------------------------------- runs

def added_dates():
    """results/<file> -> commit datetime that first added it (tz-aware)."""
    out, when = {}, None
    log = git("log", "--no-renames", "--diff-filter=A", "--name-only", "--format=@%aI", "--", "results/")
    for line in log.splitlines():
        if line.startswith("@"):
            when = dt.datetime.fromisoformat(line[1:])
        elif line.startswith("results/") and line.endswith(".json") and when:
            out[os.path.basename(line)] = when  # log is newest first; keep the oldest
    return out


def run_time(path, added):
    base = os.path.basename(path)
    m = re.search(r"-(\d{2})(\d{2})(\d{2})\.json$", base)
    if base in added:
        c = added[base].astimezone(TZ)
        if not m:
            return c
        t = c.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=int(m.group(3)))
        if t > c + dt.timedelta(minutes=10):
            t -= dt.timedelta(days=1)
        return t
    return dt.datetime.fromtimestamp(os.path.getmtime(path), TZ)


def settle(ft, target_ms):
    """A frame shown early makes up for a late neighbour: the game still delivered both
    on schedule, only the compositor's phase moved (30 fps games alternate 50/17 ms)."""
    f = list(ft)
    for i in range(len(f)):
        if f[i] > target_ms + 4:
            for j in (i - 1, i + 1):
                if 0 <= j < len(f) and f[j] < target_ms - 4:
                    f[i] = f[j] = (f[i] + f[j]) / 2
                    break
    return f


def quantiles(ft, target_ms):
    """Excess frame time (ms past the deadline) at QN+1 points, worst first.
    target_ms None: the game's own rate (median frame, rounded to whole refreshes)."""
    if target_ms is None:
        s = sorted(ft, reverse=True)
        target_ms = max(1, round(s[len(s) // 2] / 16.667)) * 16.667
    s = sorted(settle(ft, target_ms), reverse=True)
    n = len(s)
    out = []
    for k in range(QN + 1):
        u = k / QN
        i = min(n - 1, int(round(u * (n - 1))))
        out.append(round(min(s[i], 250.0) - target_ms, 2))
    return out


def classify(label):
    if EXCLUDE.search(label):
        return None
    toks = label.split("-")
    for key, g in GAMES.items():
        rx = re.compile(r"^(?:%s)$" % g["tokens"])
        if any(rx.match(t) for t in toks):
            if g.get("scene") and not re.search(g["scene"], label):
                return None
            return key
    return None


def result_files(include_untracked):
    """Committed results only by default, so a local build matches the deployed site."""
    tracked = git("ls-files", "--", "results/*.json").split()
    tracked = [t for t in tracked if t.count("/") == 1]
    if tracked and not include_untracked:
        return sorted(os.path.join(ROOT, t) for t in tracked)
    return sorted(glob.glob(os.path.join(ROOT, "results", "*.json")))


def load_runs(added, include_untracked=False):
    runs = []
    for path in result_files(include_untracked):
        if not os.path.exists(path):
            continue
        try:
            d = json.load(open(path))
        except Exception:
            continue
        ft = d.get("frametimes_ms") if isinstance(d, dict) else None
        if not ft or len(ft) < 60:
            continue
        label = d.get("label") or os.path.basename(path)[6:-12]
        runs.append(dict(
            file=os.path.basename(path), label=label, t=run_time(path, added),
            fps=float(d.get("fps_avg") or 0), frames=len(ft), seconds=float(d.get("seconds") or sum(ft) / 1000),
            ft=ft, game=classify(label)))
    runs.sort(key=lambda r: r["t"])
    return runs


# ---------------------------------------------------------------- git history

def commits():
    out = []
    for line in git("log", "--format=%h%x09%aI%x09%s").splitlines():
        parts = line.split("\t", 2)
        if len(parts) != 3:
            continue
        sha, when, subj = parts
        t = dt.datetime.fromisoformat(when).astimezone(TZ)
        s = re.sub(r"^Status PNG \+ README:\s*", "", subj)
        s = re.sub(r";?\s*\d{1,2}:\d{2} stamp\s*$", "", s).strip(" ;")
        if not s or re.fullmatch(r"(RESULTS|STATUS|README)?:?\s*(fix (typo|backslashes)|typo)", s, re.I):
            continue
        out.append(dict(sha=sha, t=int(t.timestamp()), text=s))
    return out


# ---------------------------------------------------------------- assemble

def build_games(readme_games, demos, runs):
    games = []
    for rg in readme_games:
        key = norm(rg["name"])
        cur = GAMES.get(key, {})
        g = dict(
            id=cur.get("slug") or slugify(rg["name"]), name=rg["name"], short=cur.get("short") or rg["name"],
            group=rg["group"], status="wip" if rg["group"] == "wip" else "pass",
            target=cur.get("target") or rg["target"], now=rg["nowShort"], nowFull=rg["now"],
            start=rg["start"], note=rg["note"])
        target_ms = None if cur.get("native") else 1000.0 / g["target"]
        g["native"] = bool(cur.get("native"))
        mine = [r for r in runs if r["game"] == key]
        # Cap the record at the headline number, so a run of an easier scene
        # (a menu, an interior) can't sink an island the README says is still up.
        caps = numbers(g["now"])
        if g["status"] == "wip":
            cap = (max(caps) if caps else g["target"]) + 0.7
        elif g["native"]:
            cap = 61.0
        else:
            cap = max(caps + [g["target"]]) + 1.0
        # Record curve: the best run so far, but a record only counts once a second run
        # backs it up (within 1 fps). One odd run (a menu, a lucky window) can't sink an
        # island early. Resolution diagnostics are excluded above.
        keys, seen, shown = [], [], None
        for r in mine:
            if r["fps"] > cap:
                continue
            seen.append(r)
            seen.sort(key=lambda x: -x["fps"])
            backed = seen[0]["fps"] if len(seen) == 1 else min(seen[0]["fps"], seen[1]["fps"] + 1.0)
            near = [x for x in seen if backed - 1.0 <= x["fps"] <= backed + 1e-6]
            rep = max(near, key=lambda x: x["t"]) if near else next(x for x in seen if x["fps"] <= backed + 1e-6)
            if shown is None or rep["fps"] > shown["fps"] + 0.25:
                shown = rep
                keys.append(dict(rep, t=r["t"]))
        # The README headline is the project's own confirmation: if the backed record
        # stops short of it, the latest run that matches the headline (within 1 fps) counts.
        head = numbers(g["now"])
        if keys and head and not g.get("native"):
            want = head[0] if g["status"] == "pass" else max(head)
            if keys[-1]["fps"] < want - 1.0:
                match = [r for r in mine if abs(r["fps"] - want) <= 1.0 and r["fps"] <= cap]
                if match:
                    m = max(match, key=lambda r: r["t"])
                    keys.append(dict(m, t=max(m["t"], keys[-1]["t"])))
        g["runs"] = [[int(r["t"].timestamp()), round(r["fps"], 2)] for r in mine]
        g["keyframes"] = [dict(t=int(r["t"].timestamp()), fps=round(r["fps"], 2), file=r["file"],
                               q=quantiles(r["ft"], target_ms)) for r in keys]
        if mine:
            first, last = mine[0], (keys[-1] if keys else mine[-1])
            g["traces"] = dict(
                first=dict(fps=round(first["fps"], 2), t=int(first["t"].timestamp()), file=first["file"],
                           ft=[round(x * 10) for x in first["ft"][:900]]),
                last=dict(fps=round(last["fps"], 2), t=int(last["t"].timestamp()), file=last["file"],
                          ft=[round(x * 10) for x in last["ft"][:900]]))
        d = demos.get(key)
        if d is None:  # README demo captions sometimes use the long name
            d = next((v for k, v in demos.items() if k.endswith(key) or key.endswith(k)), None)
        g["demo"] = d
        games.append(g)
    return games


def build_events(games):
    ev = []
    for g in games:
        prev = None
        for k in g["keyframes"]:
            if prev is not None and k["fps"] - prev >= 1.0:
                ev.append(dict(t=k["t"], game=g["id"], from_=round(prev, 1), to=round(k["fps"], 1)))
            prev = k["fps"]
    for e in ev:
        e["from"] = e.pop("from_")
    ev.sort(key=lambda e: e["t"])
    return ev


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "_site"))
    ap.add_argument("--no-media", action="store_true", help="skip copying demo videos")
    ap.add_argument("--untracked", action="store_true", help="also read results/*.json not yet committed")
    a = ap.parse_args()

    readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    status = open(os.path.join(ROOT, "STATUS.md"), encoding="utf-8").read()
    roster, stamp, claim = parse_readme(readme)
    demos = parse_demos(readme)
    runs = load_runs(added_dates(), a.untracked)
    games = build_games(roster, demos, runs)
    cm = commits()

    t0 = min([r["t"] for r in runs] + [dt.datetime.fromtimestamp(c["t"], TZ) for c in cm])
    t1 = dt.datetime.now(TZ)
    head = git("rev-parse", "--short", "HEAD").strip()
    world = dict(
        generated=int(t1.timestamp()), commit=head, repo=REPO_URL, readmeStamp=stamp,
        span=dict(start=int(t0.timestamp()), end=int(max([r["t"] for r in runs] + [t0]).timestamp())),
        totals=dict(
            runs=len(runs), frames=sum(r["frames"] for r in runs),
            hours=round(sum(r["seconds"] for r in runs) / 3600, 1), commits=len(cm),
            games=len(games), passing=sum(g["status"] == "pass" for g in games),
            wip=sum(g["status"] == "wip" for g in games),
            claim=[int(claim.group(1)), int(claim.group(2))] if claim else None),
        activity=[int(r["t"].timestamp()) for r in runs],
        now=parse_status_now(status), prose=parse_prose(readme), games=games, events=build_events(games), commits=cm[:400])

    out = os.path.abspath(a.out)
    if os.path.isdir(out):
        shutil.rmtree(out)
    shutil.copytree(SITE, out, ignore=shutil.ignore_patterns("build.py", "__pycache__", "*.md", ".DS_Store"))
    os.makedirs(os.path.join(out, "data"), exist_ok=True)
    with open(os.path.join(out, "data", "world.json"), "w") as f:
        json.dump(world, f, separators=(",", ":"), ensure_ascii=False)
    if not a.no_media:
        media = os.path.join(out, "media")
        os.makedirs(os.path.join(media, "thumbs"), exist_ok=True)
        for g in games:
            d = g["demo"]
            if not d:
                continue
            for rel, dst in ((d["video"], d["video"]), ("thumbs/" + d["thumb"], "thumbs/" + d["thumb"])):
                src = os.path.join(ROOT, "demos", rel)
                if os.path.exists(src):
                    shutil.copy2(src, os.path.join(media, dst))
    with open(os.path.join(out, "CNAME"), "w") as f:
        f.write("rp4p.gazhenko.dev\n")

    matched = sum(1 for r in runs if r["game"])
    print(f"site: {len(games)} games, {len(runs)} runs ({matched} matched to a game), "
          f"{len(cm)} commits -> {out}", file=sys.stderr)
    for g in games:
        k = g["keyframes"]
        print(f"  {g['short']:<22} {g['status']:<4} target {g['target']}  runs {len(g['runs']):>3}  "
              f"record {k[0]['fps'] if k else '-':>6} -> {k[-1]['fps'] if k else '-':>6}  "
              f"demo {'y' if g['demo'] else '-'}", file=sys.stderr)


if __name__ == "__main__":
    main()
