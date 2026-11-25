#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
F=tests/fixtures
W="uv run --python 3.12 scripts/weekly.py"
OUT="$(mktemp -d)"
fail=0
expect() { if grep -qF -- "$3" <<<"$2"; then echo "ok   $1"; else echo "FAIL $1: missing '$3'"; fail=1; fi; }
refute() { if grep -qF -- "$3" <<<"$2"; then echo "FAIL $1: should not contain '$3'"; fail=1; else echo "ok   $1"; fi; }

# last week first, then this week with --previous
$W --inputs $F/week1 --out "$OUT/w1" --json >/dev/null || { echo "FAIL week1 run"; exit 1; }
json=$($W --inputs $F/week2 --out "$OUT/w2" --previous "$OUT/w1/weekly.xlsx" --json)

n=$(jq '.groups | length' <<<"$json")
[ "$n" = "6" ] && echo "ok   group-count" || { echo "FAIL group-count=$n want 6"; fail=1; }
three=$(jq '[.groups[] | select(.platforms | length == 3)] | length' <<<"$json")
[ "$three" = "2" ] && echo "ok   three-platform-groups" || { echo "FAIL three-platform=$three want 2"; fail=1; }
two=$(jq -r '[.groups[] | select(.platforms | length == 2) | .platforms | join("+")] | join(",")' <<<"$json")
[ "$two" = "instagram+youtube" ] && echo "ok   two-platform-group" || { echo "FAIL two-platform='$two'"; fail=1; }

# negatives: same title but 9 days apart must stay alone; same date window but different title must stay alone
alone=$(jq -r '[.groups[] | select(.platforms | length == 1) | .titles[0]] | sort | join("|")' <<<"$json")
[ "$alone" = "5 editing mistakes killing your reels|Cat falls off the shelf|Messy desk tour part two" ] \
  && echo "ok   unmatched-singles" || { echo "FAIL unmatched='$alone'"; fail=1; }
# the repost (2026-11-25) is not in the group of the 16 Nov video
g1=$(jq -r '.groups[0].platforms | join("+")' <<<"$json")
[ "$g1" = "instagram+tiktok+youtube" ] && echo "ok   first-group" || { echo "FAIL first group $g1"; fail=1; }

# skipped helper files reported
expect note-chart "$(jq -r '.notes[]' <<<"$json")" "platform not recognised, skipped"
expect note-totals "$(jq -r '.notes[]' <<<"$json")" "Totals.csv: platform not recognised, skipped"

# totals from JSON
v=$(jq '.totals.tiktok.views | floor' <<<"$json"); [ "$v" = "44000" ] && echo "ok   json-tiktok-views" || { echo "FAIL tiktok views $v"; fail=1; }

# xlsx contents
uv run --python 3.12 tests/check_xlsx.py "$OUT/w2/weekly.xlsx" || fail=1

# markdown: week-over-week text
md=$(cat "$OUT/w2/weekly.md")
expect md-ig "$md" "instagram: views 12,000 -> 18,000 (+50.0%)"
expect md-tt "$md" "tiktok: views 55,000 -> 44,000 (-20.0%)"
expect md-yt "$md" "youtube: views 40,000 -> 53,000 (+32.5%)"
expect md-biggest "$md" "Biggest move:"
expect md-warning "$md" "a view is not the same thing on each platform"
expect md-unverified "$md" "UNVERIFIED RULE: check https://ads.tiktok.com/help/article/video-play"
expect md-top "$md" "Top video by views this week: '5 editing mistakes killing your reels' on YouTube Shorts (40,000 views)"
refute md-no-prev-msg "$md" "No previous weekly.xlsx"

# no previous: says so
$W --inputs $F/week2 --out "$OUT/w3" >/dev/null
expect md-noprev "$(cat "$OUT/w3/weekly.md")" "No previous weekly.xlsx supplied"

# empty folder fails
empty=$(mktemp -d)
$W --inputs "$empty" --out "$OUT/w4" >/dev/null 2>&1 && { echo "FAIL empty folder accepted"; fail=1; } || echo "ok   empty-folder-rejected"

[ $fail -eq 0 ] && echo "ALL PASS" || { echo "FAILED"; exit 1; }
