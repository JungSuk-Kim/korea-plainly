#!/usr/bin/env python3
"""Write the script for the next short video from one of the site's articles.

    python scripts/write_short.py            # next article in content/shorts/queue.json (or the newest guide not done)
    python scripts/write_short.py <slug>     # a given article

Writes content/shorts/<slug>.json for scripts/make_short.py and prints its path.
Every slide shows exactly what its narration names: a Wikimedia photo already on
the site whose title matches, or a Commons search for that place or thing.
Google Maps photos are never used in videos.
"""
import json
import os
import re
import sys
from html import unescape
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from video_text import SHORT_OUTRO  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SHORTS = ROOT / "content" / "shorts"
QUEUE = SHORTS / "queue.json"
MODEL = os.environ.get("OPENAI_MODEL", "gpt-6-luna").strip()
MAX_WORDS = 50           # 12 Dec 2026: 25-30 s like the hand-made Shorts that work (62-151% watched vs our 30-40%)
MAX_SLIDES = 5           # content slides, before the outro
TRACKS = json.loads((SHORTS / "music.json").read_text(encoding="utf-8"))["tracks"]
# 30 Nov 2026: every Short is a Korea-vs-home comparison, but the build changes from one Short to the next (YouTube
# demonetises channels whose videos look stamped from one template). The hand-made comparison Shorts set the pattern.
FORMATS = [
    ("mistakes", 'MISTAKES: "Doing it the way you do at home? Three things trip tourists up here." Each slide is one '
                 'home habit and what to do in Korea instead.'),
    ("budget", 'BUDGET: "What the same money gets you": compare what a visitor pays or gets at home with Korea. Only '
               'use prices the article gives, as rough amounts; otherwise compare what you get, not prices.'),
    ("quiz", 'QUIZ: the hook asks a yes/no question a visitor would get wrong ("Tip in Korean restaurants?"), slide 2 '
             'answers it at once, the rest explain with home-vs-Korea contrasts.'),
    ("steps", 'STEPS: follow a first visit in order (arrive, pay, use, leave), each step showing where Korea differs '
              'from home.'),
]


def read(p):
    return Path(p).read_text(encoding="utf-8")


def done():
    """Articles that already have a short (a script, or an uploaded video)."""
    have = {p.stem for p in SHORTS.glob("*.json")} - {"queue", "music", "photos", "uploads", "clips", "retitle"}
    for name in ("uploads.json",):
        p = SHORTS / name
        if p.exists():
            have |= {v.get("article", k) for k, v in json.loads(read(p)).items() if v.get("format") != "long"}
    return have


def next_article():
    have = done()
    queue = json.loads(read(QUEUE)).get("queue", []) if QUEUE.exists() else []
    for slug in queue:
        if slug not in have and (ROOT / f"{slug}.html").exists():
            return slug
    # then the newest hand-picked or generated guides (not regional place articles)
    guides = re.findall(r'<a\s+class="guide-card"\s+href="([^"]+)\.html"', read(ROOT / "guides.html"))
    dates = json.loads(read(ROOT / "content" / "page_dates.json"))
    for slug in sorted(set(guides), key=lambda s: dates.get(s + ".html", ""), reverse=True):
        if slug not in have and "kp-redirect" not in read(ROOT / f"{slug}.html"):
            return slug
    return None


def article_text(slug):
    s = read(ROOT / f"{slug}.html")
    title = unescape(re.sub(r"<[^>]+>", "", re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S).group(1))).strip()
    body = re.search(r"<article.*?</article>", s, re.S)
    body = body.group(0) if body else s
    body = re.sub(r"<(script|style|nav)[^>]*>.*?</\1>", " ", body, flags=re.S)
    body = re.sub(r'<(section|div|aside)[^>]*class="(?:related-guides|kp-related)[^"]*".*?</\1>', " ", body, flags=re.S)
    body = re.sub(r"</(p|h2|h3|li)>", "\n", body)
    text = unescape(re.sub(r"<[^>]+>", " ", body))
    text = re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", text)).strip()
    cover = re.search(r'<img\b[^>]*class="cover"[^>]*\bsrc="([^"]+)"', s, re.S)
    return title, text[:7000], cover.group(1) if cover else None


def site_photos():
    """{file: what it shows} for the site's own Wikimedia photos (never the Google Maps ones)."""
    out = {}
    for name, prefix in (("guide_photos.json", None), ("regional_photos.json", "regional-")):
        for key, e in json.loads(read(ROOT / "content" / name)).items():
            if not isinstance(e, dict) or "commons.wikimedia.org" not in e.get("source", ""):
                continue
            f = e.get("file") or f"{prefix}{key}.jpg"
            if (ROOT / f).exists():
                shows = unquote(e["source"].rsplit("File:", 1)[-1]).rsplit(".", 1)[0]
                out[f] = shows.replace("_", " ").strip()
    # the owner's own photos (photo-own-*.jpg), described by their alt text on the site
    for page in ROOT.glob("*.html"):
        for f, alt in re.findall(r'<img\b[^>]*\bsrc="(photo-own-[^"]+\.jpg)"[^>]*\balt="([^"]*)"', read(page)):
            if (ROOT / f).exists() and f not in out:
                what = alt.strip() or f[len("photo-own-"):-4].replace("-", " ")
                out[f] = what + " (owner's own photo)"
    return out


PROMPT = """You write vertical short videos (YouTube Shorts / Reels) for Korea Plainly, an English travel guide
for first-time visitors to Korea. Turn the article below into one short.

Return JSON only, in this form:
{{"title": "...", "summary": "...", "hashtags": "#Korea #KoreaTravel ...",
 "thumb": {{"korea": "SEOUL", "home": "TOKYO", "line1": "3 MISTAKES", "line2": "on the Seoul subway"}}, "slides": [
  {{"kicker": "...", "title": "...", "sub": "...", "voice": "...", "image": "...",
    "vs": {{"label": "JAPAN", "text": "...", "photo_query": "...", "require": ["..."]}}}} or
  {{"kicker": "...", "title": "...", "sub": "...", "voice": "...", "photo_query": "...", "require": ["..."]}}
]}}

This Short's structure: {format}
{compare_intro}
Rules:
- 4 slides, 25-30 seconds in total (the subscribe ending is included in that). Viewers swipe away fast, so
  every second must earn its place. (12 Dec 2026: our hand-made Shorts at 25-37 s are watched 62-151% through and
  reach 300-1,400 views; our 35-54 s automatic ones are watched 25-40% and stop at about 100.)
- The FIRST FRAME must make people stop: the hook slide's on-screen "title" is a concrete number or price from the
  article in big words ("₩1,500 subway ride", "3 cards you need", "-10°C in January"), never a general title.
- Give every slide a "clip_query": 2-5 words for a short moving stock clip of exactly what that slide shows, in
  Korea ("Seoul subway gate", "Korean street food stall", "snow Seoul street"). Moving footage holds viewers better
  than still photos.
- Slide 1 is the hook, and the first two seconds decide everything (most viewers who leave do so in the first
  five seconds). Its "voice" is at most 10 spoken words: a concrete promise, or a mistake to avoid, that names the
  viewer's own problem with THIS place or topic. Model: "Korea in November swings from autumn to winter. Pack layers."
  Others: "Most first-timers waste day one in Seoul. Here's the fix.", "Busan in one day? Do it in this order."
  Never start with a greeting, the channel name, the series name, "In this video" or "Welcome", and do not just read
  out the video title or the slide title. The hook's on-screen "title" says the same promise in a few words.
- The hook must promise something the viewer gains (what to pack, wear or do, the order to do it). Never open with a
  warning that something may be cancelled, closed or dangerous: "Ice Festivals Can Cancel" kept only 38% of viewers
  past the first quarter. Put such cautions on slide 3 or later as "check before you go".
- 28 Nov 2026 review of 26 Shorts: by a quarter of the way in (about 9 seconds) only 63% of viewers are still
  there, and practical "how it works" topics (transit card, airport, money exchange, SIM) do worst: about 29%
  watched on average, 30-40 views. So the hook must carry a number or a mistake the viewer recognises as their
  own, and practical topics are told as "the mistake tourists make, then the fix", never as a neutral explainer:
  * a number from the article, said and shown: "Three things in your bag decide your January trip."
  * or the common mistake, then the fix: "Tourists queue for the wrong airport train. Take this one."
  The first three spoken words name the place or thing (the same words as the start of the video title), the
  on-screen "title" of slide 1 shows the number or the mistake in at most four words, and slide 2 gives the fix
  at once. This is about a mistake that costs the viewer time or money, not a scare: the rule above still holds.
  Only say tourists get something wrong when the article itself says so; never invent a mistake, a price or a fee.
{compare_rules}- What has worked best on our channel (Nov 2026): "Korea in January: What to Pack and Do" (37 s, 6 slides, hook
  "January: Pack For Seoul's Cold") is the best so far: 111% watched on average (viewers rewatch it), 113% still
  there at the halfway point. "Korea in November" (37 s, 4 slides) is the other model: 56% watched on average.
  Copy their shape exactly:
  hook = month or topic + the viewer's problem + a 2-word action ("Korea in November swings from autumn to winter.
  Pack layers."), then slide 2 immediately pays off that action with a concrete, countable answer ("Thin top, warm
  jumper, proper jacket"), not a general sentence. Each "voice" one or two short sentences, one plain useful fact
  per slide. Month and whole-trip topics get clicks ("Korea in December" 444 views, "Korea 7 Day Itinerary" 284),
  but in both, slide 2 was general and half the viewers left at the hand-off from slide 1 to slide 2.
  Avoid long lists of days or places (8-slide videos lost most viewers by the middle).
- Slide 2 starts the first tip straight away (no "first, let's talk about", no recap of the hook). Its "sub" must
  be the concrete list or number the hook promised (e.g. 3 items: "Thin top, warm jumper, proper jacket"), and its
  picture must show that exact thing (the clothes, the ticket, the dish), never a loosely related site photo.
  Slides 2 onwards: one concrete tip each, said in one or two short sentences, in the order a visitor would use them.
  Do not add an ending slide; it is added for you.
- The video title says what the viewer gets ("What to Pack and Do"), never "Safety Tips" or a warning that
  something may be cancelled, closed or dangerous. A counted mistake to avoid is a gain and is welcome after the
  search words ("Seoul T-Money Card: 3 Mistakes Tourists Make", "Korean Street Food: Don't Overpay for These").
- Narration ("voice"): warm, plain spoken English, like a friendly local. All slides together at most {max_words} words.
  Short sentences. Spell numbers as they are spoken. No hashtags or emoji in the voice.
- On screen: "kicker" is 1-4 words in capitals (e.g. "DAY 1", "TIP 2", "BUSAN"); "title" at most 32 characters;
  "sub" at most 45 characters, one concrete tip. Use the article's facts only; never invent prices, hours or dates.
  Where something changes (hours, prices), say "check before you go" rather than a number.
- Every slide's picture must show exactly what that slide's narration is about.
  * If one of the site photos below clearly shows it, set "image" to that file name.
  * Otherwise set "photo_query" to a short (2-5 words) search for that exact place or thing in Korea
    (e.g. "Haedong Yonggungsa Temple Busan", "Gamcheon Culture Village"), and "require" to 1-3 lowercase words
    that must appear in the photo's file title (e.g. ["haedong", "yonggungsa"]).
  * For a general tip with no single place, pick the site photo that fits best, or a concrete thing
    (e.g. "T-money card", "Incheon Airport arrivals hall").
- A slide whose point is an idea rather than a place (a quiz question, money, a tip jar, a ticket in a hand, a
  suitcase) may instead have "ai_image": a one-sentence description of a simple illustration for it, as the
  hand-made Shorts used ChatGPT images. At most two per Short, never on a slide with "vs", and never of a real place,
  landmark, shop, sign, written text, banknote design or a person's face; real places are always real photos. Still
  give "image" (a site photo) as a fallback.
- Never use the same site photo twice in one video.
- "title" of the video: at most 60 characters. Start with the words a traveller would type into YouTube search
  (place + what they want), then a short promise, e.g. "Busan One Day Itinerary: The Easy East Coast Route",
  "Seoul Subway for Foreigners: 5 Things to Know", "Korea in December: What to Pack and Do". Title Case.
{title_rule}  For a topic about the whole country, start with "Korea" (e.g. "Korea in January: ...", "Korea 10 Day Itinerary: ...").
  For anything seasonal, name the month, not the season: viewers search and click month names ("Korea in December"
  444 views, "Korea in November" 226) far more than seasons ("Korea Autumn Leaves" 11). So "Korea in January:
  Winter Festivals to See", not "Korea Winter Festivals"; "Jeju in December: ...", not "Jeju in Winter". Use the
  month(s) the article itself gives; the hook and the first slide's on-screen title name the month too.
- "summary": one or two plain sentences for the top of the description, naming the place and what the viewer learns.
- "hashtags": 4-6 hashtags, the place first.

Site photos (file: what it shows):
{photos}

Article: {title}
{text}
"""


# 8 Dec 2026, owner's call: the "Korea vs" comparison is the hand-made series' job (they got 300-1,200 views; the
# automatic "vs US" ones about 100-200 and one repeated the hand-made tipping topic). Automatic Shorts go back to plain
# Korea Shorts with the 28 Nov rules. The comparison build below is kept, switched off: KP_SHORTS_COMPARE=1 brings it back.
COMPARE = os.environ.get("KP_SHORTS_COMPARE", "") == "1"
PLAIN_FORMATS = [
    ("mistakes", 'MISTAKES: "Three things trip first-timers up here." Each slide is one mistake the article names and '
                 'what to do instead.'),
    ("numbers", 'NUMBERS: the hook gives a number from the article ("Three things in your bag decide your January '
                'trip."), slide 2 pays it off at once, one item per slide.'),
    ("quiz", 'QUIZ: the hook asks a yes/no question a visitor would get wrong, slide 2 answers it at once, the rest '
             'explain.'),
    ("steps", 'STEPS: follow a first visit in order (arrive, pay, use, leave), one step per slide.'),
]
COMPARE_INTRO = """This Short compares Korea with: {partner}. Use it only where you are sure of a widely known, true fact about
{partner} for this topic (how people pay, tip, ride, eat, bathe there); for any slide where you are not sure,
compare with Japan or simply "home" instead. Never guess a price or rule for another country.
"""
PLAIN_INTRO = """This is a plain Korea Short: do NOT compare Korea with another country or with "home", and leave out
"vs" and "thumb". Our hand-made "Korea vs" series covers comparisons; this Short must not repeat its topics or
hooks. The hand-made series has already covered: {handmade}.
"""
COMPARE_RULES = """- 30 Nov 2026: tell every Short as a COMPARISON between Korea and what the viewer knows from home (or Japan, the
  country most first-timers compare Korea with). Our hand-made comparison Shorts ("Stop Tipping in Korea: 4 Things
  Tourists Get Wrong" 920 views, "Is Myeongdong a Tourist Trap? ₩10,000 vs ¥1,000" 458) beat the neutral explainers
  (about 60 views) many times over. The facts stay the article's; only the frame changes:
  * hook: home habit, then the Korean difference: "Seoul subway: at home you tap out anywhere. Here, tap twice."
    or "Korean bathhouses aren't Japanese onsen. Five steps differ."
  * each tip slide: one "back home / in Korea" contrast in one or two short sentences, the Korean side being the
    article's fact. The "elsewhere" side must be common, true knowledge (tipping in the US, onsen in Japan, paying
    by card abroad); never invent a fact about another country, and if no honest contrast exists for a slide,
    just give the Korean tip plainly.
  * kicker may say "KOREA VS HOME", "NOT LIKE JAPAN", "DIFFERENT HERE"; slide 2 still pays off the hook at once.
  * no mocking of any country, Korea included; the tone is "here's what's different", friendly and useful.
  * The screen is split like our hand-made comparison Shorts: on slides with a contrast (the hook and at least two
    more), add "vs" (Korea is shown on top, the other place below): "label" = the other place in capitals, 1-2 words ("JAPAN", "TOKYO", "THE US", "HOME");
    "text" = the home side in at most 26 characters ("Tap out at any gate"); "photo_query" = a short (2-5 words) stock search, used on Pixabay and Wikimedia Commons,
    search for a photo of exactly that home-side thing ("Tokyo Metro ticket gate"), "require" = 1-2 lowercase words
    that must be in its file title. The slide's own photo is the Korean side. Leave "vs" out where there is no
    honest contrast. "thumb" (as on our hand-made thumbnails): "korea" and "home" place labels in capitals
    ("SEOUL" / "TOKYO", "JJIMJILBANG · KOREA" / "ONSEN · JAPAN"). The other side must be a real country or city,
    never just "HOME": if you cannot name one with a sure fact, leave "vs" out and the Short is a plain one.
    Compare like with like: a country with a country (KOREA vs THE US) or a city with a city (SEOUL vs NEW YORK),
    never a country with a city, and use the same pair on every slide and on the thumbnail.
    A comparison Short names both sides in its TITLE, as our hand-made ones do: "Jjimjilbang vs Onsen: ...",
    "Korea vs the US: 4 Money Mistakes", "Korean Convenience Stores Don't Work Like Japan's". The Korea label names the place the Korean photos
    really show ("JEONGDONGJIN", "BUSAN"); use "SEOUL" only for Seoul, and "KOREA" when unsure. "line1" a short number or hook of at most 18
    characters ("3 MISTAKES", "5 steps", "Convenience stores"), "line2" what it is about in at most 22 characters
    ("on the Seoul subway", "for first-timers", "work differently").
"""
COMPARE_TITLE_RULE = """  Nearly half of our views come from YouTube search (1,156, against 1,347 from the Shorts feed, by 27 Nov 2026),
  so the search words must sit in the first four words. Since 1 Dec 2026 the title may also open like our best
  hand-made Shorts, with "Stop", "Don't" or a question, as long as the place and topic follow at once:
  "Stop Tipping in Korea: 4 Things Tourists Get Wrong" (920 views), "Is Myeongdong a Tourist Trap? ₩10,000 vs ¥1,000",
  "Don't Ride the Seoul Subway Like This: 3 Tourist Mistakes". Use such an opening for about half the Shorts and
  only when the article backs the mistake; otherwise start with the search words. The first two seconds (hook
  slide) show the number or the mistake. The part after the colon carries the pull: a number, a mistake to avoid, or what they save. A comparison is welcome right after the
  search words or after the colon: "Jjimjilbang vs Onsen: 5 Steps That Differ", "Korean Convenience Stores: Not Like
  Japan's", "Korea in December: What's Different From Home".
"""
PLAIN_TITLE_RULE = """  Nearly half of our views come from YouTube search (1,156, against 1,347 from the Shorts feed, by 27 Nov 2026),
  so the search words always come first and stay plain: never open the title with a question, "Stop", "Don't" or
  "Why" (those openings belong to the hand-made "Korea vs" series), and never put "vs" in it. The part after the
  colon carries the pull: a number, a mistake to avoid, or what they save ("Seoul T-Money Card: 3 Mistakes Tourists
  Make", "Korean Street Food: Don't Overpay for These"). The first two seconds (hook slide) show the number or the
  mistake.
"""


def handmade_titles():
    p = SHORTS / "uploads.json"
    if not p.exists():
        return "nothing yet"
    t = [v.get("title", "") for v in json.loads(read(p)).values() if v.get("handmade") and v.get("title")]
    return "; ".join(f'"{x}"' for x in t) or "nothing yet"


def trim_words(slides, max_words):
    """Cut narration from the end until all slides together fit max_words (so no Short runs past about 40 s).
    Whole sentences go first; a slide keeps at least its first sentence (cut to fit if it must)."""
    def total():
        return sum(len(s.get("voice", "").split()) for s in slides)
    for s in reversed(slides[1:]):
        sentences = re.split(r"(?<=[.?!])\s+", s.get("voice", "").strip())
        while total() > max_words and len(sentences) > 1:
            sentences.pop()
            s["voice"] = " ".join(sentences)
    for s in reversed(slides):
        over = total() - max_words
        if over <= 0:
            break
        words = s.get("voice", "").split()
        keep = max(len(words) - over, min(4, len(words)))
        if keep < len(words):
            s["voice"] = " ".join(words[:keep]).rstrip(",;:") + ("" if words[keep - 1][-1:] in ".?!" else ".")
    return slides


# The hand-made series' plan (30 Nov 2026): Japan first, then the countries that send the most visitors or that
# travellers weigh against Korea. China is left out (no YouTube there).
PARTNERS = ["Japan", "Taiwan", "the US", "the Philippines", "Thailand", "Vietnam"]


def partner():
    return PARTNERS[(len(done()) - 31) % len(PARTNERS)]   # 31 Shorts were made before the plan, so Japan goes first


def fmt():
    """The structure for the next Short, in turn (counted from the Shorts already made)."""
    forms = FORMATS if COMPARE else PLAIN_FORMATS
    return forms[len(done()) % len(forms)]


def clean_vs(v):
    if not isinstance(v, dict) or not v.get("label") or not v.get("text"):
        return None
    out = {"label": str(v["label"]).upper()[:14], "text": str(v["text"])[:40]}
    if v.get("photo_query"):
        out["photo_query"] = str(v["photo_query"])
        out["require"] = [str(w).lower() for w in v.get("require", [])][:3]
    return out


NUM = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]


def fix_count(spec, slides):
    """If slides were dropped to fit the time, renumber "TIP 3"-style kickers and correct the promised count
    ("4 Ways", "four changes") in the title, hook and thumbnail, so the video never promises more than it shows."""
    numbered = [x for x in slides[1:] if re.match(r"^[A-Z ]+\s\d+$", x.get("kicker", ""))]
    for i, x in enumerate(numbered, 1):
        x["kicker"] = re.sub(r"\d+$", str(i), x["kicker"])
    n = len(numbered)
    if n < 2:   # too few numbered slides to say what the count should be
        return
    shown = set()
    for m in re.finditer(r"\b(\d+|" + "|".join(NUM[2:]) + r")\b", spec.get("title", "") + " " + slides[0].get("voice", ""), re.I):
        v = m.group(1).lower()
        shown.add(int(v) if v.isdigit() else NUM.index(v))
    for old in shown - {n}:
        if not 2 <= old <= 10:
            continue
        def sub(t):
            t = re.sub(rf"\b{old}\b", str(n), t)
            return re.sub(rf"\b{NUM[old]}\b", lambda m: NUM[n].capitalize() if m.group(0)[0].isupper() else NUM[n], t,
                          flags=re.I)
        spec["title"] = sub(spec["title"])
        for key in ("voice", "title", "sub"):
            if slides[0].get(key):
                slides[0][key] = sub(slides[0][key])
        th = spec.get("thumb")
        if isinstance(th, dict):
            for key in ("line1", "line", "line2"):
                if th.get(key):
                    th[key] = sub(th[key])


COUNTRIES = {"KOREA", "SOUTH KOREA", "JAPAN", "TAIWAN", "THE US", "USA", "THE USA", "AMERICA", "THE PHILIPPINES",
             "PHILIPPINES", "THAILAND", "VIETNAM", "CHINA", "THE UK", "UK", "BRITAIN", "FRANCE", "GERMANY", "AUSTRALIA",
             "CANADA", "SINGAPORE", "HONG KONG", "INDONESIA", "MALAYSIA", "INDIA"}


def same_level(spec, slides):
    """Country with country, city with city (5 Dec 2026, owner): a pair that mixes them becomes country vs country."""
    th = spec.setdefault("thumb", {})
    others = {x["vs"]["label"] for x in slides if x.get("vs")}
    korea = th.get("korea", "KOREA")
    country_pair = korea in COUNTRIES and all(o in COUNTRIES for o in others) and th.get("home", "") in COUNTRIES | {""}
    city_pair = korea not in COUNTRIES and not (others & COUNTRIES) and th.get("home", "") not in COUNTRIES
    if country_pair or (city_pair and len(others) == 1 and th.get("home") in others):
        return
    country = next((o for o in others if o in COUNTRIES), None) or spec.get("partner", "").upper() or "JAPAN"
    th["korea"], th["home"] = "KOREA", country
    for x in slides:
        if x.get("vs"):
            x["vs"]["label"] = country


def name_both(spec, slides):
    """The title of a comparison names the other side (a country, its people, or a city in the pair)."""
    th = spec.get("thumb", {})
    other = (th.get("home") or "").replace("THE ", "").strip()
    if not other:
        return
    words = {other.lower(), other.lower().rstrip("s"), {"US": "american", "USA": "american", "JAPAN": "japanese",
             "TAIWAN": "taiwanese", "PHILIPPINES": "filipino", "THAILAND": "thai", "VIETNAM": "vietnamese"}.get(other, "~")}
    if any(w in spec["title"].lower() for w in words if len(w) > 1):
        return
    pretty = {"US": "the US", "USA": "the US", "UK": "the UK", "PHILIPPINES": "the Philippines"}.get(other, other.title())
    head, _, tail = spec["title"].partition(":")
    spec["title"] = f"{head.strip()} vs {pretty}: {tail.strip()}" if tail else f"{head.strip()} vs {pretty}"


def write(slug):
    from openai import OpenAI
    title, text, cover = article_text(slug)
    photos = site_photos()
    form = fmt()
    if COMPARE:
        intro, rules, title_rule = COMPARE_INTRO.format(partner=partner()), COMPARE_RULES, COMPARE_TITLE_RULE
    else:
        intro, rules, title_rule = PLAIN_INTRO.format(handmade=handmade_titles()), "", PLAIN_TITLE_RULE
    prompt = PROMPT.format(max_words=MAX_WORDS, title=title, text=text, format=form[1], compare_intro=intro,
                           compare_rules=rules, title_rule=title_rule,
                           photos="\n".join(f"{f}: {d}" for f, d in sorted(photos.items())))
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    spec = None
    for attempt in range(3):   # the reply is sometimes not clean JSON (a stray quote, a note after it): ask again
        r = client.responses.create(model=MODEL, input=prompt if attempt == 0 else
                                    prompt + "\n\nReply with ONLY the JSON object: valid JSON, double quotes, no comments.")
        raw = r.output_text.strip()
        try:
            spec = json.loads(raw[raw.find("{"): raw.rfind("}") + 1])
            break
        except json.JSONDecodeError as e:
            print(f"reply was not valid JSON ({e}); asking again", file=sys.stderr)
            print(raw[:1500], file=sys.stderr)
    if spec is None:
        sys.exit("no valid JSON after three tries")
    slides = []
    for s in spec["slides"][:MAX_SLIDES]:  # extras dropped from the end, before the outro
        vs = clean_vs(s.get("vs")) if COMPARE else None
        s = {k: v for k, v in s.items() if k in ("kicker", "title", "sub", "voice", "image", "photo_query", "require", "clip_query",
                                                  "ai_image")}
        if vs:
            s["vs"] = vs
            s.pop("ai_image", None)
        if s.get("ai_image") and sum(1 for x in slides if x.get("ai_image")) >= 2:
            s.pop("ai_image")
        if s.get("image") and s["image"] not in photos:
            s.pop("image")  # not one of ours: search instead
            s.setdefault("photo_query", s["title"] + " Korea")
        if s.get("image") and s["image"] in {x.get("image") for x in slides}:
            s["photo_query"] = s.pop("image") and f"{s['title']} Korea"  # the same photo twice: find another
        if not s.get("image") and not s.get("photo_query"):
            s["image"] = cover if cover in photos else next(iter(photos))
        s["kicker"] = s.get("kicker", "").upper()[:28]
        slides.append(s)
    # the hook: at most 10 spoken words (keep its first sentence if the model ran long)
    hook = slides[0].get("voice", "") if slides else ""
    if len(hook.split()) > 10:
        first = re.split(r"(?<=[.?!])\s+", hook.strip())[0]
        if len(first.split()) <= 10:
            slides[0]["voice"] = first
    # keep the narration short: drop middle slides until it fits
    while sum(len(s["voice"].split()) for s in slides) > MAX_WORDS and len(slides) > 4:
        slides.pop(-2)
    trim_words(slides, MAX_WORDS)
    fix_count(spec, slides)   # the title's count must match the numbered slides shown (dropped, or miscounted)
    # a comparison needs a real place on the other side: "HOME" alone is not one (5 Dec 2026, owner). Without at
    # least two slides naming a country or city, drop the split screen and the VS thumbnail; it is a plain Short.
    vague = {"HOME", "ABROAD", "BACK HOME", "ELSEWHERE", "YOUR COUNTRY", "OTHER COUNTRIES"}
    real = [x for x in slides if x.get("vs") and x["vs"]["label"] not in vague]
    if len(real) < 2:
        for x in slides:
            x.pop("vs", None)
        spec["thumb"] = {"plain": True, "line1": (spec.get("thumb") or {}).get("line1") or slides[0].get("title", ""),
                         "line2": (spec.get("thumb") or {}).get("line2", "")}
    else:
        for x in slides:
            if x.get("vs") and x["vs"]["label"] in vague:
                x.pop("vs")
        same_level(spec, slides)
        name_both(spec, slides)
    slides.append({"end": True, "title": "New Korea tips", "sub": "Five days a week",
                   "voice": SHORT_OUTRO})
    # the photo used when a slide's Commons search finds nothing: the cover, else any site photo the slides use
    fallback = cover if cover in photos else next((x["image"] for x in slides if x.get("image")), next(iter(photos), ""))
    out = {"article": slug, "fallback": fallback, "title": spec["title"][:90],
           "summary": spec.get("summary", ""), "hashtags": spec.get("hashtags", "#Korea #KoreaTravel"),
           "music": TRACKS[len(done()) % len(TRACKS)], "format": form[0], "partner": partner() if COMPARE else None,
           "slides": slides}
    th = spec.get("thumb") if isinstance(spec.get("thumb"), dict) else {}
    if th.get("plain"):
        out["thumb"] = {"plain": True, "line1": str(th["line1"])[:20], "line2": str(th.get("line2", ""))[:24]}
    elif th.get("home") and (th.get("line1") or th.get("line")):
        out["thumb"] = {"home": str(th["home"]).upper()[:24], "korea": str(th.get("korea") or "KOREA").upper()[:24],
                        "line1": str(th.get("line1") or th.get("line"))[:20], "line2": str(th.get("line2", ""))[:24]}
    path = SHORTS / f"{slug}.json"
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def main():
    slug = sys.argv[1] if len(sys.argv) > 1 else next_article()
    if not slug:
        print("no article left for a short")
        return
    print(write(slug).relative_to(ROOT))


if __name__ == "__main__":
    main()
