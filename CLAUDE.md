# Working on Korea Plainly

English travel guides for first-time foreign visitors to Korea. Owner: 김중석 (Jungsuk Kim), who writes to Claude in Korean;
reply in Korean and address him as "주인님" (not "사장님"), keep site content in plain British-leaning English. README.md explains the whole system; read it first.

## Ground rules

- **Always `git pull` (or `git fetch origin main && git rebase origin/main`) before editing.** Bots commit to `main` every day
  (Daily Publish at 08:17 KST, Site Maintenance on every push), and both share the concurrency group `site-bot`.
- Never force-push, never delete articles outright. To retire an article, merge it (see "Merging articles" in README.md):
  `content/redirects.json` + delete the page and its `content/published.json` entry.
- Do not touch `googlee6ee1fd6d2b284d0.html`, `ads.txt`, `CNAME`, `robots.txt`, `e2c6381e679c35f682125f233010d0ec.txt` (IndexNow key), and the `naver-site-verification` meta tag in `index.html` (Naver Search Advisor), and the `p:domain_verify` meta tag in `index.html` (Pinterest).
- Commit as `git -c user.name="JungSuk-Kim" -c user.email="richardjs0718@gmail.com" commit`.

## Making changes

- Pages are plain HTML, but most of their shared parts are written by `scripts/` steps run by `scripts/maintain_site.py`
  (header/footer, nav, cards, hubs, dates, structured data, breadcrumbs, TOC, related guides, sitemap). Change the
  script, not just the page, or the next run will undo or duplicate your edit.
- Every step must be idempotent. After a change:
  ```
  python3 scripts/maintain_site.py && rm -rf scripts/__pycache__ && git add -A
  python3 scripts/maintain_site.py && rm -rf scripts/__pycache__ && git diff --name-only   # must print nothing
  ```
  and `site_audit.py` must say `SITE AUDIT PASSED`.
- Some files use CRLF line endings. Preserve them (read bytes / `newline=""`); don't let a rewrite flip a whole file.
- Redirect pages contain the marker `kp-redirect`; anything that lists articles (hubs, cards, search) must skip them.
- Preview with `python3 -m http.server` and Playwright Chromium; check desktop (1280px) and mobile (390px).

## Content and photos

- Facts that change (opening hours, prices, closing days, routes) must be stated cautiously and point readers to
  Naver Map / KakaoMap. Opening hours are never stored (Google Places terms; they go stale).
- Photos: Wikimedia Commons only with a reusable licence (CC0, public domain, CC BY, CC BY-SA) and a credit line;
  never Google Maps/Places photos. Choices live in `content/guide_photos.json` and
  `content/regional_photos.json`; use `"retry": true` (optionally a new `"query"`) to get a different photo. Photo
  searches only run in GitHub Actions (`KP_FETCH_PHOTOS=1`), so push and let Site Maintenance fetch them.
- Regional articles: a local-guide voice that never narrates sources ("search results", "not confirmed").
  Fix bad ones with the "Rewrite regional articles" workflow rather than by hand.
- One article per place. The regional generator skips places already in `content/published.json`.
- 2 Nov 2026: 28 generated cafe/restaurant/hotel/brand-shop articles nobody had visited were retired (redirects to the region
  page; list in `content/retired_places.json`, which the regional generator also skips). Region sub-hubs left empty
  redirect to the region page. No Google Maps photos anywhere: no title cards are left in use.
- 16 Nov 2026 (second "low value content" result): automatic daily guides are paused while `content/guides_paused`
  exists (Daily Publish skips refill_topics and generate_post). New guides only with the owner's own experience/photos.
- 17 Nov 2026: the last 23 generated place articles (they showed Google ratings) were retired too; only places with the
  owner's own material remain as articles. Region pages are now built from `content/region_overviews.json`,
  `content/region_places.json` (places list: name, Korean name, a few lines, optional `guide`) and
  `content/region_photos.json` (`region_photos.py`: one credited photo per region; a `query`-only entry is fetched in
  Actions). Hubs with fewer than 3 articles redirect to their region page; `apply_redirects.py` relinks links to any
  redirect stub; `add_internal_links.py` rebuilds a "Related guides" block that has gone stale. Never show Google
  ratings or review counts.
- AdSense quality work (Oct 2026, after a "low value content" review): regional place articles are paused while
  `content/regional_paused` exists; `content/noindex.json` lists pages kept out of search (link-only hubs, hotel/shop
  listings, and since 18 Oct every generated regional place article without the owner's photos; re-index one only after
  improving it) and `seo_basics.py` marks them noindex; region hubs get a "Planning a trip to …" section from
  `content/region_overviews.json`; articles are bylined "Jungsuk Kim" (Person in the Article JSON-LD, about.html#author).
  The owner's own photos are `photo-own-*.jpg` (EXIF stripped), credited "Photo: Jungsuk Kim, Korea Plainly".
- 14 Dec 2026 (before the next AdSense application): `site_chrome.py` writes one footer on every page (Guides, Regions, About, How we write, Contact, Privacy) and leaves AdSense off pages without content of their own (`NO_ADS`: search, social, contact, videos; anything in `content/noindex.json` or with a robots noindex tag). `editorial-policy.html` explains who writes, sources, AI use, the "From my own trips" boxes, photos, ads and corrections; keep it true when the process changes. 22 Dec 2026 (third "low value content" result; Search Console, 90 days: 28 clicks, 6,680 impressions, average position 35.6, most generic guides at 40-80): 24 generic guides with under 18 impressions and no owner photos were added to `content/noindex.json` (noindex, no ads, out of the sitemap; still on the site, re-index one only after improving it with the owner's own material). The 12 month pages were merged the same day: March-May → `korea-in-spring`, June-August → `korea-in-summer`, September-November → `korea-in-autumn`, December-February → a month-by-month section in `korea-winter-travel-guide` (redirects in `content/redirects.json`; their Shorts now point to the season page). `embed_videos.py` shows every long-form but at most 2 Shorts (the newest) per page. Clicks came from specific places the owner can vouch for, so new articles should be specific places he has visited. 15 Dec 2026: the owner's own tips (his answers to questions, never invented) went into 23 more guides as `kp-own-tip` boxes, and region pages show one from `content/region_tips.json` (`generate_region_pages.own_tip`).

## Short videos

`scripts/make_short.py` renders a vertical short from `content/shorts/<name>.json` (workflow "Make short video"; output
in `_shorts/`, not published). Slides use a site photo (`image`) or a Commons search for the exact place named
(`photo_query`, logged in `content/shorts/photos.json`). Once the owner uploads a short, add it to `content/videos.json`
with a poster frame in `img/`; `scripts/embed_videos.py` then shows it in its article.
The "Shorts (automatic)" workflow (Mon, Wed, Thu, Fri, Sat since 21 Nov 2026: a trial of five a week; decision on 13 Dec together with the five hand-made comparison Shorts) does all of this: `write_short.py` writes the script from the next article in
`content/shorts/queue.json`, `make_short.py` renders it (narration, subtitles, Kevin MacLeod music, CC BY 4.0),
`youtube_shorts.py upload` uploads it as private (log: `content/shorts/uploads.json`), the owner makes it public,
and `youtube_shorts.py check` (every hour) adds it to the article. Videos are not committed (`_shorts/*.mp4`
is ignored); each run keeps its video as a 30-day artifact. Never use Google Maps photos in videos.
28 Nov 2026 (review of 26 Shorts): half the views come from YouTube search, month/season topics lead and practical
"how it works" topics do worst, so `queue.json` now puts the practical topics last and `write_short.py` keeps the search
words first in the title, lets a counted mistake follow the colon, and asks for a number or a mistake-then-fix hook.
30 Nov 2026: owner's call, every automatic Short is now told as a Korea-vs-home (or Japan) comparison (`write_short.py`), since the hand-made comparisons got about 10x the views. Like the hand-made ones: the structure rotates (mistakes, budget, quiz, steps: `write_short.FORMATS`), slides with a `vs` block are split exactly like the hand-made ones (Korea on top with a blue label, the other place below with a red label, black VS disc with yellow letters, Inter ExtraBold; no photo of the other place → a plain text card), and `make_short.py` writes a VS thumbnail in the hand-made thumbnails' layout (`thumb`: korea, home, line1 white, line2 yellow; `<slug>-voice-thumb.jpg`) that `youtube_shorts.py upload` sends to YouTube; but the API only fills the 16:9 slot, not the vertical Shorts thumbnail (`shortsAspectRatio`) the Shorts feed shows, so after each upload the vertical one is set in Studio (Chrome: switch to Korea Plainly, Studio video page, file input of ytcp-thumbnail-uploader, 저장; switch back). `youtube-cleanup.yml` deletes private drafts (refuses public/scheduled/logged videos) and lists thumbnails. Stock clips (since 30 Nov): `stock_video.py` searches Pixabay (secret `PIXABAY_API_KEY`, no credit required but named in the description), shows a frame to the model and uses a clip only if it really shows that place; it plays in the home half, the Korea half (slides with `photo_query`) or full screen. No key or no match → the photo as before. Log: `content/shorts/clips.json`. 1 Dec 2026, owner's call, the rest of the hand-made plan too: titles may open with "Stop", "Don't" or a question if the search words follow in the first four words; the comparison country rotates Japan → Taiwan → the US → the Philippines → Thailand → Vietnam (`write_short.PARTNERS`; when there is no sure fact about a real country the split screen is dropped and the Short gets a plain one-photo thumbnail, `make_short.plain_thumbnail`; "HOME" alone is never a comparison, 5 Dec 2026); up to two idea slides get an AI illustration (`ai_image`, OpenAI images, never a real place, photo as fallback; `_shorts/ai/` not committed), and such Shorts are uploaded with `containsSyntheticMedia`.
8 Dec 2026, owner's call: the comparison build above is switched OFF for automatic Shorts (`write_short.COMPARE`,
on again only with `KP_SHORTS_COMPARE=1`). By 7 Dec the hand-made comparisons had 275-1,193 views and the automatic
"vs US" ones 112-198 (one repeated the hand-made tipping topic), so comparisons stay hand-made and automatic Shorts are
plain Korea Shorts again: no "vs", plain one-photo thumbnail, titles open with the search words (no "Stop", "Don't" or
question openings), formats rotate (`PLAIN_FORMATS`), and the prompt lists the hand-made titles so they are not repeated.
12 Dec 2026, owner's call (hand-made Shorts are watched 62-151% through, automatic ones 25-40%): automatic Shorts are 4 slides, 25-30 s (`MAX_WORDS` 50); the first frame is only the hook, a concrete number or price in big yellow type (no series line, no Kkachi until slide 2); every slide has a `clip_query` and a checked Pixabay clip is tried first, the photo is the fallback.
20 Dec 2026, owner's call: automatic Shorts are PAUSED (the Tue/Thu cron is removed from `shorts-auto.yml`; the hourly check still runs, and mode=make still works by hand). By 18 Dec automatic plain Shorts had 48-131 views and the hand-made comparisons about 1,000-1,400, so Tue/Thu go to hand-made Shorts too.
20 Dec 2026, owner's call: hand-made "Korea vs" comparison Shorts now go out EVERY day at 22:00 KST (scheduled by hand in Studio, recorded in `uploads.json` as usual); the Sunday automatic long-form stays for now.
22 Dec 2026, owner's call (about 15,000 views but only 7 subscribers gained): hand-made comparison Shorts are a numbered series. Titles end with " | Korea vs #n" (n = order by `uploaded`; the first 17 were renamed through `retitle.json`, where an entry with only a "title" keeps the description), new ones show "KOREA VS #n" on the first frame and end with a next-episode teaser plus a follow ask, and `youtube_playlists.py` puts every hand-made Short (not long-form) in the "Korea vs the World" playlist, oldest first.
20 Dec 2026, owner's call (links in Shorts descriptions and comments cannot be clicked): the channel profile links are "Free Korea travel guides" (korea-plainly.com/?utm_source=youtube&utm_medium=channel&utm_campaign=profile) and "First day in Korea checklist" (same tags), and every Short has a Studio "related video" (관련 동영상) pointing to a long-form whose description links to the site: money, food and price Shorts → Seoul vs Tokyo Prices (FAfWgVv5jEQ); winter, December-February, Christmas and New Year → Korea in December, January and February (SElTmhw6JUM); festivals, skiing, Seollal → Korea Winter Festivals (TLc-ukGZnAc); Seoul practical (subway, maps, T-money, airport, bathhouse, Hangul) → Seoul 3 Day (aXsQ--xbyuM); other general → Korea in 7 Days (IceKAzej3Kw); itinerary Shorts → their own long-form. Set it on every new Short too (Studio only; the API cannot).
8 Dec 2026, owner's call, the weekly plan: hand-made "Korea vs" Shorts Mon/Wed/Fri 22:00 KST, automatic Shorts
Tue/Thu (`shorts-auto.yml` cron `7 1 * * 2,4`, 10:07 KST), long-form on Sunday (`longform-auto.yml` cron `23 1 * * 0`).
Hand-made "Korea vs" comparison Shorts (Sat/Sun 22:00 KST from 28 Nov, Mon/Wed/Fri from 9 Dec) are uploaded by hand, outside this queue.
12 Dec 2026, owner's call: a hand-made comparison long-form (Seoul vs Tokyo prices) takes the 13 Dec Sunday slot as a test against the automatic long-form; a Sunday (KST date) listed in `content/longform_skip` makes the scheduled "Long-form video (weekly)" run skip. Record a hand-made long-form in `uploads.json` as `"handmade-long-<id>"` with `"format": "long"` and `"handmade": true`.
After uploading one, record it so the site, Reels, Facebook and Threads pick it up: add to `content/shorts/uploads.json`
`"handmade-<youtube id>": {"article": "<guide slug>", "youtube": "<id>", "status": "private", "uploaded": "<ISO time>",
"title": "<title>", "seconds": <length>, "handmade": true}` (the hourly check turns it public on the site, using YouTube's
thumbnail as the poster; hand-made Shorts do not count in the episode numbers), and put the mp4 on the `reels` release as
`<youtube id>.mp4` (`gh release upload reels <id>.mp4`) so `post_meta.py` can make the Reel and Page video. Until that file is there, the Reel and Page video wait (only the Threads link is posted).
Long-form (16:9, 5-6 min; opens on the best view and signature food, first sentence = the promise, route map within 15 s): "Long-form video (weekly)" runs Sundays (Tuesdays until 8 Dec 2026): `write_longform.py` (script from the next article in
`content/longform/queue.json`, map stops geocoded with OSM Nominatim) → `make_longform.py` (OSM maps, chapters, subtitles,
Kkachi) → `youtube_upload.py` (private) → `youtube_shorts.py record-long`; the hourly check embeds it at the top of the
article once public (a Short for the same article moves to the end). Since 24 Nov 2026 segments stay at most 30 words and the Intro under 80 words (`intro_problems` warns; Busan retention). Kkachi the magpie mascot lives in `scripts/mascot/`;
`site_mascot.py` puts Kkachi on the site (article sign-off, About, 404) and `video_hub.py` builds videos.html and the
home page "Watch" section from `content/videos.json`.
Interactive pages (learn-hangul, packing list, cost calculator, city quiz) keep their logic in root `*.js` files;
`home_tools.py` lists them in the home page "Try it" section.
`faq_schema.py` adds FAQPage structured data from each `<section class="faq">` (h3 questions).
`rss_feed.py` writes feed.xml (newest 40 articles, dates from content/page_dates.json) and links it from index/guides.
Festivals: "Festivals (weekly)" runs `fetch_festivals.py` (KTO English TourAPI, secret `TOURAPI_KEY`) into
`content/festivals.json`; `festival_pages.py` fills korea-festivals.html and "Festivals coming up" on region hubs.
Meta: "Social posts" also runs `post_meta.py` (public videos → Instagram Reels, Facebook Page video, Threads link;
articles → Page and Threads link posts; state in `content/social_posted.json`). Reels are created from a public `video_url` (Instagram Login has no resumable upload): the Short is put on the
`reels` GitHub release and Instagram downloads it from there. "Meta token refresh" renews the 60-day
Instagram/Threads tokens into Secrets (`GH_SECRETS_TOKEN`); "Meta check" tests all tokens read-only.
Shorts are numbered episodes of "KOREA BEFORE YOU GO #n" (first slide; number from uploads.json), show a
"Follow for Korea tips" pill on the middle slide, and end with a subscribe ask and a SUBSCRIBE end card (`video_text.SHORT_OUTRO`, `make_short.end_card`); `youtube_playlists.py`
(run by the hourly check) sorts every upload into playlists (state: `content/youtube_playlists.json`). Subscribe buttons
(`.kp-sub`, `?sub_confirmation=1`) come from site_mascot.py, embed_videos.py and video_hub.py.
"YouTube stats" (daily 08:53 KST) runs `youtube_stats.py` → `content/youtube_stats.json`: views/likes/comments, channel subscriber count (same day), and with the
`yt-analytics.readonly` scope also average % viewed, subscribers gained and a retention summary per video.
Analytics calls retry on 5xx/429; if they still fail, the last good numbers are kept with `analytics_stale_since`.
"Keyword ideas (weekly)" runs `keyword_ideas.py` (Google autocomplete for travel seeds, compared with page titles) →
`content/keyword_ideas.json`: "gaps" (common searches with no page) feed new topics, "retitle" feeds title fixes.
Daily Publish runs `refill_topics.py` before the guide: under 7 unused topics, it asks the model to choose new ones
from the gaps (plus a seasonal one) and appends them to `content/topics.json` (searched phrase kept as `"query"`).
Every description starts with the link to the free guide (`scripts/video_text.py`; since 12 Dec 2026 all shared site links carry utm tags: `video_text.site_link` for YouTube, `post_social.utm` for Facebook, Threads and Bluesky, so Analytics stops lumping them into "(direct)"; the Instagram bio link is set by hand); to retitle videos already on
YouTube, list them in `content/shorts/retitle.json` and run the "YouTube titles" workflow (`youtube_meta.py`).

## Checking the bots

`gh` works through the REST API only (`gh run list` fails):
```
gh api "repos/JungSuk-Kim/korea-plainly/actions/runs?per_page=5" --jq '.workflow_runs[]|[.name,.status,.conclusion,.created_at]|@tsv'
gh api -X POST repos/JungSuk-Kim/korea-plainly/actions/workflows/daily-publish.yml/dispatches -f ref=main   # add -F 'inputs[guide_only]=true' to rerun only the guide
```

## Analytics and ads

Google Analytics 4 `G-F508WWT8G9`, AdSense `ca-pub-7379462117232471` (both added by `scripts/site_chrome.py`).
Affiliate links (since 18 Nov 2026): Klook partner id 143923; Trip.com (since 21 Nov 2026) Allianceid 11444350, SID 336630008, for hotels and flights only (a link is `[label, url, "trip"]`); Creatrip (since 21 Nov 2026) affiliate id AFF-iux2hsb, for K-pop and beauty experiences (`[label, url, "creatrip"]`). `scripts/affiliate_links.py` puts one navy "Book ahead" banner card (title, sentence, buttons; no partner images or scripts) in
each guide listed in `content/affiliates.json` (end of the section named by `after`; links get `?aid=`, `rel="sponsored nofollow"`
and a disclosure line). Keep it to one box per guide and only real klook.com, trip.com and creatrip.com pages; About and Privacy disclose it.
Long-form video descriptions list the same links under the summary with a disclosure (`video_text.booking`, at most two); Shorts and Reels do not (their links cannot be clicked).
