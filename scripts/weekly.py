# /// script
# requires-python = ">=3.11"
# dependencies = ["openpyxl"]
# ///
"""weekly-metrics-sheet: normalise Instagram, TikTok and YouTube exports into weekly.xlsx + weekly.md.

Usage:
  uv run --python 3.12 scripts/weekly.py --inputs EXPORT_DIR --out OUT_DIR [--previous OLD/weekly.xlsx]
      [--threshold 0.6] [--max-days 2] [--shorts-max-seconds N] [--json]
"""
import argparse
import csv
import datetime as dt
import difflib
import json
import os
import re
import sys

PLATFORMS = ["instagram", "tiktok", "youtube"]
NAMES = {"instagram": "Instagram", "tiktok": "TikTok", "youtube": "YouTube Shorts"}
HERE = os.path.dirname(os.path.abspath(__file__))
RULES = os.path.join(HERE, "..", "references", "rules-view-definitions.json")

ALIASES = {
    "instagram": {
        "id": ["post id", "media id", "id"],
        "title": ["description", "caption", "title"],
        "published": ["publish time", "published", "date", "timestamp"],
        "duration": ["duration (sec)", "duration", "length"],
        "views": ["views", "plays"],
        "likes": ["likes", "like count"],
        "comments": ["comments", "comments count"],
        "shares": ["shares"],
        "saves": ["saves", "saved"],
        "avg_watch_s": ["average watch time", "avg watch time", "ig_reels_avg_watch_time"],
        "completion_pct": [],
        "followers": ["follows", "followers gained", "new followers"],
    },
    "tiktok": {
        "id": ["video link", "video id", "link"],
        "title": ["video title", "title", "caption"],
        "published": ["post time", "posted", "publish time", "date"],
        "duration": ["duration", "video duration", "duration (sec)"],
        "views": ["total views", "video views", "views"],
        "likes": ["total likes", "likes"],
        "comments": ["total comments", "comments"],
        "shares": ["total shares", "shares"],
        "saves": ["total saves", "saves", "total favorites", "favorites", "total bookmarks"],
        "avg_watch_s": ["average watch time", "average time watched", "avg watch time", "average watch time (s)"],
        "completion_pct": ["watched full video (%)", "full video watch rate", "watched full video", "full video watched rate"],
        "followers": ["new followers", "followers gained", "total new followers"],
    },
    "youtube": {
        "id": ["content", "video id"],
        "title": ["video title", "title"],
        "published": ["video publish time", "publish time", "published"],
        "duration": ["duration"],
        "views": ["views", "engaged views"],
        "likes": ["likes", "likes added"],
        "comments": ["comments added", "comments"],
        "shares": ["shares"],
        "saves": [],
        "avg_watch_s": ["average view duration", "avg view duration"],
        "completion_pct": ["average percentage viewed (%)", "average percentage viewed"],
        "followers": ["subscribers gained", "subscribers"],
    },
}
METRICS = ["views", "likes", "comments", "shares", "saves", "followers"]
DATE_FORMATS = ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%b %d, %Y",
                "%B %d, %Y", "%m/%d/%Y %I:%M %p", "%m/%d/%Y %H:%M", "%m/%d/%Y", "%d/%m/%Y"]


def num(v):
    if v is None:
        return None
    s = str(v).strip().replace(",", "").rstrip("%")
    if s in ("", "-", "--"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def seconds(v):
    if v is None or str(v).strip() == "":
        return None
    s = str(v).strip()
    if ":" in s:
        try:
            parts = [float(p) for p in s.split(":")]
        except ValueError:
            return None
        t = 0.0
        for p in parts:
            t = t * 60 + p
        return t
    return num(s)


def parse_date(v):
    s = (v or "").strip()
    if not s:
        return None
    s = re.sub(r"\s*(UTC|GMT|Z)$", "", s)
    s = re.sub(r"[+-]\d\d:?\d\d$", "", s)
    for f in DATE_FORMATS:
        try:
            return dt.datetime.strptime(s, f).date()
        except ValueError:
            pass
    try:
        return dt.datetime.fromisoformat(s).date()
    except ValueError:
        return None


EMOJI_RX = re.compile(r"[^\w\s]", re.U)


def norm_title(t):
    t = (t or "").split("\n")[0].lower()
    t = re.sub(r"https?://\S+|#\w+|@\w+", " ", t)
    t = EMOJI_RX.sub(" ", t).replace("_", " ")
    return re.sub(r"\s+", " ", t).strip()


def similarity(a, b):
    if not a or not b:
        return 0.0
    ta, tb = set(a.split()), set(b.split())
    jac = len(ta & tb) / len(ta | tb) if ta | tb else 0
    return max(difflib.SequenceMatcher(None, a, b).ratio(), jac)


def detect_platform(path, headers):
    low = os.path.basename(path).lower()
    for plat, keys in (("instagram", ("instagram", "insta", "_ig", "ig_", "reels")),
                       ("tiktok", ("tiktok", "tik_tok")), ("youtube", ("youtube", "shorts", "yt_", "_yt"))):
        if any(k in low for k in keys):
            return plat
    h = {x.strip().lower() for x in headers}
    if "video publish time" in h:
        return "youtube"
    if "post id" in h or "permalink" in h:
        return "instagram"
    if "total views" in h or "post time" in h:
        return "tiktok"
    return None


def load_file(path, notes, args):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        notes.append(f"{os.path.basename(path)}: empty, skipped")
        return None, []
    headers = list(rows[0].keys())
    plat = detect_platform(path, headers)
    if not plat:
        notes.append(f"{os.path.basename(path)}: platform not recognised, skipped")
        return None, []
    cols = {c.strip().lower(): c for c in headers if c}
    m = {k: next((cols[a] for a in v if a in cols), None) for k, v in ALIASES[plat].items()}
    if not m["title"] or not m["views"]:
        notes.append(f"{os.path.basename(path)}: no title or views column for {plat} "
                     f"(chart/totals file?), skipped")
        return None, []
    out = []
    for i, r in enumerate(rows, 2):
        title = (r.get(m["title"]) or "").strip()
        ident = (r.get(m["id"]) or "").strip() if m["id"] else ""
        if ident.lower() == "total" or title.lower() == "total":
            continue
        if not title and not ident:
            continue
        v = {"platform": plat, "file": os.path.basename(path), "row": i,
             "id": ident, "title": title.split("\n")[0].strip() or ident,
             "published": parse_date(r.get(m["published"])) if m["published"] else None,
             "duration_s": seconds(r.get(m["duration"])) if m["duration"] else None}
        for k in METRICS:
            v[k] = num(r.get(m[k])) if m[k] else None
        v["avg_watch_s"] = seconds(r.get(m["avg_watch_s"])) if m["avg_watch_s"] else None
        v["completion_pct"] = num(r.get(m["completion_pct"])) if m["completion_pct"] else None
        if v["published"] is None:
            notes.append(f"{os.path.basename(path)} row {i}: no readable publish date, cannot be matched")
        if args.shorts_max_seconds and v["duration_s"] and v["duration_s"] > args.shorts_max_seconds:
            continue
        out.append(v)
    return plat, out


def collect(folder, args):
    notes, vids = [], []
    paths = []
    for root, dirs, files in os.walk(folder):
        dirs.sort()
        paths += [os.path.join(root, f) for f in sorted(files) if f.lower().endswith(".csv")]
    if not paths:
        raise SystemExit(f"No CSV files found in {folder}")
    for p in paths:
        plat, rows = load_file(p, notes, args)
        vids += rows
    return vids, notes


def match(vids, threshold, max_days):
    for v in vids:
        v["norm"] = norm_title(v["title"])
    edges = []
    for i in range(len(vids)):
        for j in range(i + 1, len(vids)):
            a, b = vids[i], vids[j]
            if a["platform"] == b["platform"] or not a["published"] or not b["published"]:
                continue
            if abs((a["published"] - b["published"]).days) > max_days:
                continue
            s = similarity(a["norm"], b["norm"])
            if s >= threshold:
                edges.append((s, i, j))
    edges.sort(key=lambda e: (-e[0], e[1], e[2]))
    ok = {(i, j) for _, i, j in edges}
    group = {i: [i] for i in range(len(vids))}
    where = {i: i for i in range(len(vids))}
    for s, i, j in edges:
        gi, gj = where[i], where[j]
        if gi == gj:
            continue
        mi, mj = group[gi], group[gj]
        if {vids[k]["platform"] for k in mi} & {vids[k]["platform"] for k in mj}:
            continue
        if all((min(x, y), max(x, y)) in ok for x in mi for y in mj):
            group[gi] = mi + mj
            for k in mj:
                where[k] = gi
            del group[gj]
    groups = []
    for members in group.values():
        ms = sorted((vids[k] for k in members), key=lambda v: PLATFORMS.index(v["platform"]))
        groups.append(ms)
    groups.sort(key=lambda g: (min((v["published"] or dt.date.max) for v in g), g[0]["title"]))
    return groups


def total(vals):
    vals = [x for x in vals if x is not None]
    return sum(vals) if vals else None


def weighted(vs, key):
    pairs = [(v[key], v["views"]) for v in vs if v[key] is not None and v["views"]]
    w = sum(p[1] for p in pairs)
    return sum(p[0] * p[1] for p in pairs) / w if w else None


def totals_by_platform(vids):
    out = {}
    for p in PLATFORMS:
        vs = [v for v in vids if v["platform"] == p]
        if not vs:
            continue
        t = {"videos": len(vs)}
        for k in METRICS:
            t[k] = total([v[k] for v in vs])
        t["avg_watch_s"] = weighted(vs, "avg_watch_s")
        t["completion_pct"] = weighted(vs, "completion_pct")
        out[p] = t
    return out


def read_previous(path):
    from openpyxl import load_workbook
    wb = load_workbook(path, data_only=True)
    ws = wb["Totals"]
    rows = list(ws.iter_rows(values_only=True))
    head = [str(h) for h in rows[0]]
    prev = {}
    rev = {NAMES[p]: p for p in PLATFORMS}
    for r in rows[1:]:
        if r[0] in rev:
            d = dict(zip(head, r))
            prev[rev[r[0]]] = {"videos": d.get("Videos"), "views": d.get("Views"), "likes": d.get("Likes"),
                               "comments": d.get("Comments"), "shares": d.get("Shares"), "saves": d.get("Saves"),
                               "followers": d.get("Followers gained")}
    return prev


def pct(new, old):
    if old in (None, 0) or new is None:
        return None
    return (new - old) / old * 100


def fmt(n):
    return "n/a" if n is None else f"{n:,.0f}"


def compare(cur, prev):
    lines, changes = [], []
    for p in PLATFORMS:
        if p in cur and p not in prev:
            lines.append(f"{p}: no data last week (new this week).")
            continue
        if p in prev and p not in cur:
            lines.append(f"{p}: no export this week (last week it had {fmt(prev[p]['views'])} views).")
            continue
        if p not in cur:
            continue
        bits = []
        for k in ["views", "likes", "comments", "shares", "saves", "followers"]:
            n, o = cur[p].get(k), prev[p].get(k)
            if n is None or o is None:
                continue
            c = pct(n, o)
            changes.append((abs(c) if c is not None else 0, p, k, c))
            bits.append(f"{k} {fmt(o)} -> {fmt(n)}" + (f" ({c:+.1f}%)" if c is not None else ""))
        lines.append(f"{p}: " + "; ".join(bits))
    return lines, sorted(changes, reverse=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--previous")
    ap.add_argument("--threshold", type=float, default=0.6, help="title similarity needed to match (0-1)")
    ap.add_argument("--max-days", type=int, default=2, help="max publish-date gap in days")
    ap.add_argument("--shorts-max-seconds", type=float, help="drop videos longer than this (YouTube exports hold long videos too)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    vids, notes = collect(a.inputs, a)
    if not vids:
        raise SystemExit("No videos found. " + " ".join(notes))
    groups = match(vids, a.threshold, a.max_days)
    for i, g in enumerate(groups, 1):
        for v in g:
            v["group"] = f"G{i}"
    cur = totals_by_platform(vids)
    prev = read_previous(a.previous) if a.previous and os.path.exists(a.previous) else None
    with open(RULES, encoding="utf-8") as fh:
        rules = json.load(fh)

    os.makedirs(a.out, exist_ok=True)
    write_xlsx(os.path.join(a.out, "weekly.xlsx"), vids, groups, cur, rules)
    md = build_md(vids, groups, cur, prev, rules, notes, a.previous)
    with open(os.path.join(a.out, "weekly.md"), "w", encoding="utf-8") as fh:
        fh.write(md)

    if a.json:
        print(json.dumps({
            "groups": [{"id": f"G{i}", "platforms": [v["platform"] for v in g],
                        "titles": [v["title"] for v in g]} for i, g in enumerate(groups, 1)],
            "totals": cur, "notes": notes}, indent=2, default=str))
    else:
        print(md)


def write_xlsx(path, vids, groups, cur, rules):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook()
    ws = wb.active
    ws.title = "Totals"
    head = ["Platform", "Videos", "Views", "Likes", "Comments", "Shares", "Saves", "Followers gained",
            "Avg watch time (s, weighted by views)", "Completion (%, weighted by views)", "What 'views' means"]
    ws.append(head)
    for p in PLATFORMS:
        if p in cur:
            t = cur[p]
            ws.append([NAMES[p], t["videos"], t["views"], t["likes"], t["comments"], t["shares"], t["saves"],
                       t["followers"], None if t["avg_watch_s"] is None else round(t["avg_watch_s"], 2),
                       None if t["completion_pct"] is None else round(t["completion_pct"], 2),
                       rules["platforms"][p]["definition"]])
    comb = ["All platforms (views are NOT like-for-like)", sum(t["videos"] for t in cur.values())]
    for k in METRICS:
        comb.append(total([t[k] for t in cur.values()]))
    ws.append(comb)
    for c in ws[1]:
        c.font = Font(bold=True)

    wm = wb.create_sheet("Matched")
    wm.append(["Group", "Title", "First publish date", "Platforms"] + [f"{NAMES[p]} views" for p in PLATFORMS] +
              ["Combined views (not like-for-like)", "Combined likes", "Combined comments", "Combined shares", "Combined saves"])
    for i, g in enumerate(groups, 1):
        if len(g) < 2:
            continue
        byp = {v["platform"]: v for v in g}
        wm.append([f"G{i}", g[0]["title"], min(v["published"] for v in g if v["published"]).isoformat(),
                   "+".join(v["platform"] for v in g)] + [byp[p]["views"] if p in byp else None for p in PLATFORMS] +
                  [total([v["views"] for v in g]), total([v["likes"] for v in g]), total([v["comments"] for v in g]),
                   total([v["shares"] for v in g]), total([v["saves"] for v in g])])
    for c in wm[1]:
        c.font = Font(bold=True)

    wv = wb.create_sheet("Videos")
    wv.append(["Group", "Platform", "Title", "Publish date", "Duration (s)", "Views", "Likes", "Comments", "Shares",
               "Saves", "Followers gained", "Avg watch time (s)", "Completion (%)", "Source file"])
    for g in groups:
        for v in g:
            wv.append([v["group"], NAMES[v["platform"]], v["title"], v["published"].isoformat() if v["published"] else None,
                       v["duration_s"], v["views"], v["likes"], v["comments"], v["shares"], v["saves"], v["followers"],
                       v["avg_watch_s"], v["completion_pct"], v["file"]])
    for c in wv[1]:
        c.font = Font(bold=True)

    wd = wb.create_sheet("Definitions")
    wd.append(["Platform", "Definition of a view", "Source", "Checked", "Verified"])
    for p in PLATFORMS:
        r = rules["platforms"][p]
        wd.append([NAMES[p], r["definition"], r["source_url"], r["checked"], r["verified"]])
    wd.append([])
    wd.append(["Views are not equal across platforms. Compare each platform with its own past weeks."])
    for c in wd[1]:
        c.font = Font(bold=True)
    wb.save(path)


def build_md(vids, groups, cur, prev, rules, notes, prev_path):
    L = ["# Weekly metrics", ""]
    matched = [g for g in groups if len(g) > 1]
    L.append(f"{len(vids)} videos across {len(cur)} platforms. {len(matched)} videos matched across platforms, "
             f"{len(groups) - len(matched)} appear on one platform only.")
    L.append("")
    L.append("Warning: a view is not the same thing on each platform. Compare each platform with its own past weeks, "
             "not with each other.")
    L.append("")
    L.append("## Totals by platform")
    L.append("")
    L.append("| Platform | Videos | Views | Likes | Comments | Shares | Saves | Followers gained | Avg watch (s) | Completion % |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for p in PLATFORMS:
        if p in cur:
            t = cur[p]
            aw = "n/a" if t["avg_watch_s"] is None else f"{t['avg_watch_s']:.1f}"
            cp = "n/a" if t["completion_pct"] is None else f"{t['completion_pct']:.1f}"
            L.append(f"| {NAMES[p]} | {t['videos']} | {fmt(t['views'])} | {fmt(t['likes'])} | {fmt(t['comments'])} | "
                     f"{fmt(t['shares'])} | {fmt(t['saves'])} | {fmt(t['followers'])} | {aw} | {cp} |")
    L.append("")
    L.append("## Matched videos")
    L.append("")
    if matched:
        L.append("| Group | Title | Platforms | " + " | ".join(f"{NAMES[p]} views" for p in PLATFORMS) + " |")
        L.append("|---|---|---|---|---|---|")
        for g in matched:
            byp = {v["platform"]: v for v in g}
            L.append(f"| {g[0]['group']} | {g[0]['title']} | {'+'.join(v['platform'] for v in g)} | " +
                     " | ".join(fmt(byp[p]["views"]) if p in byp else "-" for p in PLATFORMS) + " |")
    else:
        L.append("None matched (title similarity and publish date within 2 days).")
    L.append("")
    L.append("## What changed vs last week")
    L.append("")
    if prev is None:
        L.append("No previous weekly.xlsx supplied, so there is nothing to compare. Pass `--previous OLD/weekly.xlsx` next week.")
    else:
        lines, changes = compare(cur, prev)
        for ln in lines:
            L.append(f"- {ln}")
        if changes and changes[0][3] is not None:
            _, p, k, c = changes[0]
            L.append("")
            L.append(f"Biggest move: {p} {k} {'up' if c > 0 else 'down'} {abs(c):.1f}%.")
    best = max(vids, key=lambda v: v["views"] or 0)
    L.append("")
    L.append(f"Top video by views this week: '{best['title']}' on {NAMES[best['platform']]} ({fmt(best['views'])} views).")
    L.append("")
    L.append("## View definitions")
    L.append("")
    for p in PLATFORMS:
        r = rules["platforms"][p]
        L.append(f"- {NAMES[p]}: {r['definition']} Source: {r['source_url']} (checked {r['checked']}).")
        if not r["verified"] or "UNVERIFIED" in r.get("export_note", ""):
            L.append(f"  UNVERIFIED RULE: check {r['source_url']}")
    unmatched_dates = [n for n in notes if "publish date" in n]
    if notes:
        L.append("")
        L.append("## Notes")
        L.append("")
        for n in notes:
            L.append(f"- {n}")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
