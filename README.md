# weekly-metrics-sheet

A Claude Code skill that merges the weekly analytics exports from Instagram, TikTok and YouTube Shorts into one workbook and a short summary.

## Install

```bash
git clone https://github.com/umerdarazkha-debug/weekly-metrics-sheet ~/.claude/skills/weekly-metrics-sheet
```

Copy the folder to `~/.claude/skills/weekly-metrics-sheet/`. Needs `uv`. The script installs `openpyxl` on first run through its inline header.

## Use

1. Put the three exports in one folder.
2. Run:

```bash
uv run --python 3.12 scripts/weekly.py --inputs exports/ --out this-week/ --previous last-week/weekly.xlsx
```

3. Open `this-week/weekly.xlsx` (sheets: Totals, Matched, Videos, Definitions) and `this-week/weekly.md`.

## What it does

- Reads each platform's export and maps its column names to common metrics (table in `references/column-mapping.md`).
- Sums views, likes, comments, shares, saves and followers gained per platform. Averages watch time and completion weighted by views.
- Matches one video across platforms when the titles are similar (difflib ratio or word overlap, default 0.6) and publish dates are within 2 days. A group never holds two videos from the same platform.
- Compares each platform's totals with last week's `weekly.xlsx` and writes the change in words.

## Views differ by platform

YouTube counts a view when playback starts. Instagram's "views" replaced plays and impressions. TikTok's published definition (ads side) counts starts and not replays, and the organic rule is unconfirmed. Sources, check dates and verified flags are in `references/view-definitions.md`. The sheet labels any cross-platform sum as not like-for-like.

## Limits

- Header names for the Instagram and TikTok CSV exports are not on official pages. Verified status is listed in the mapping file. Add an alias in `scripts/weekly.py` if your header differs.
- Matching is by text and date only. Check the Matched sheet.
- No platform API calls. An API route is not tested.

## Tests

`bash tests/run.sh` (offline, made-up channel and numbers). Asserts 6 groups (2 across three platforms, 1 across two, 3 unmatched including a same-title repost 9 days later), per-platform totals, and the week-over-week lines.

## Who made this

Built by [Umer Daraz Khan](https://umerdarazkha-debug.github.io/), an SEO and AI search consultant. More free tools are on [my site](https://umerdarazkha-debug.github.io/#tools).

## License

MIT
