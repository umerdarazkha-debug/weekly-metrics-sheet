# /// script
# requires-python = ">=3.11"
# dependencies = ["openpyxl"]
# ///
"""Assert values inside weekly.xlsx. Exit 1 on any mismatch."""
import sys
from openpyxl import load_workbook

wb = load_workbook(sys.argv[1], data_only=True)
bad = 0


def check(label, got, want):
    global bad
    if got != want:
        print(f"FAIL {label}: got {got!r} want {want!r}")
        bad = 1
    else:
        print(f"ok   {label}")


assert wb.sheetnames == ["Totals", "Matched", "Videos", "Definitions"], wb.sheetnames
tot = {r[0]: r for r in wb["Totals"].iter_rows(min_row=2, values_only=True)}
check("ig views", tot["Instagram"][2], 18000)
check("ig videos", tot["Instagram"][1], 3)
check("tt views", tot["TikTok"][2], 44000)
check("tt followers", tot["TikTok"][7], 80)
check("yt views (Total row excluded)", tot["YouTube Shorts"][2], 53000)
check("yt videos", tot["YouTube Shorts"][1], 4)
check("yt saves blank", tot["YouTube Shorts"][6], None)
check("ig weighted watch", tot["Instagram"][8], 7.17)
check("yt weighted watch", tot["YouTube Shorts"][8], round((11*40000 + 14*9000 + 9*3000 + 8*1000) / 53000, 2))
combined = [r for r in tot if str(r).startswith("All platforms")][0]
check("combined views", tot[combined][2], 115000)
matched = list(wb["Matched"].iter_rows(min_row=2, values_only=True))
check("matched rows", len(matched), 3)
g1 = matched[0]
check("g1 platforms", g1[3], "instagram+tiktok+youtube")
check("g1 combined views", g1[7], 75000)
check("g3 platforms", matched[2][3], "instagram+youtube")
videos = list(wb["Videos"].iter_rows(min_row=2, values_only=True))
check("video rows", len(videos), 11)
sys.exit(bad)
