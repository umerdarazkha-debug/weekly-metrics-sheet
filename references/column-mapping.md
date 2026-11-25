# Export column mapping

Headers are matched after lower-casing. The first name in each cell that exists in your file wins. Checked 2026-11-26.

| Common metric | Instagram | TikTok | YouTube (advanced mode, Table data.csv) |
|---|---|---|---|
| id | `Post ID` | `Video link` | `Content` |
| title | `Description` (first line, hashtags dropped) | `Video title` | `Video title` |
| published | `Publish time` | `Post time` | `Video publish time` |
| duration | `Duration (sec)` | `Duration` | `Duration` (seconds) |
| views | `Views` | `Total views` | `Views` |
| likes | `Likes` | `Total likes` | `Likes` |
| comments | `Comments` | `Total comments` | `Comments added` |
| shares | `Shares` | `Total shares` | `Shares` |
| saves | `Saves` | `Total saves` / `Total favorites` | none (YouTube has no save count) |
| avg watch time | `Average watch time` | `Average watch time` | `Average view duration` (H:M:S) |
| completion | none | `Watched full video (%)` | `Average percentage viewed (%)` |
| followers gained | `Follows` | `New followers` | `Subscribers gained`, else `Subscribers` |

Completion is not the same measure: TikTok's is the share who watched to the end, YouTube's is the average share of the video watched. Do not compare them.

Date formats read: `2026-11-16`, `2026-11-16 18:00[:00]`, `11/16/2026 06:00 PM`, `Nov 16, 2026`, ISO with time.

Skipped on purpose: `Total` rows, files with no title and views columns (YouTube `Chart data.csv`, `Totals.csv`), files whose platform cannot be recognised. Each skip is listed under Notes in weekly.md.

## Where each header comes from

- YouTube: a public walkthrough of the advanced mode export lists Content, Video title, Video publish time, Duration, Views, Watch time, Subscribers, Average view duration, Impressions, Impressions click-through rate (%), and a Total row at the top. https://www.freecodecamp.org/news/extract-youtube-analytics-data-and-analyze-in-python/ . Likes, Comments added, Shares and Average percentage viewed appear when you add them to the report; their exact header text is verified: false. Google's own page on the export path: https://support.google.com/youtube/answer/9717005
- Instagram: Meta documents API metric names (views, reach, likes, comments, shares, saved, ig_reels_avg_watch_time, follows): https://developers.facebook.com/docs/instagram-platform/reference/instagram-media/insights/ . The Meta Business Suite CSV header names are verified: false (no official page found).
- TikTok: no official page lists the export headers. verified: false. UNVERIFIED RULE: open your file and compare. A third-party template lists Video title, Video link, Post time, Total likes, Total comments, Total shares, Total views: https://help.social.conviva.com/en/articles/4076984-importing-tiktok-data-into-conviva-social-insights . TikTok Studio's CSV export is reported to be desktop only and limited to about 60 days of account history.

If a header in your file is not in the table, add its lower-case name to the `ALIASES` dict at the top of `scripts/weekly.py`.
