#!/usr/bin/env python3
"""Short stock video clips from Pixabay for the Shorts' comparison slides (secret PIXABAY_API_KEY).

Pixabay's Content Licence allows commercial use without credit; we still name Pixabay in the description.
A search can return a clip of the wrong city, so a frame of each candidate is shown to the model first
(OPENAI_API_KEY) and only a clip it agrees shows the asked-for thing is used. Without either key, or with no
match, stock_clip() returns None and the caller falls back to a Wikimedia photo or a text card.
Found clips are logged in content/shorts/clips.json, so a rerun uses the same one.
"""
import base64
import json
import os
import re
import subprocess
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
CLIPS = ROOT / "_shorts" / "clips"
LOG = ROOT / "content" / "shorts" / "clips.json"
MODEL = os.environ.get("OPENAI_MODEL", "gpt-6-luna").strip()
PEOPLE = re.compile(r"(?i)\b(woman|man|girl|boy|people|person|portrait|model|selfie|couple|face)\b")


def _log():
    return json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {}


def _frame(path, out):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "1", "-i", str(path), "-frames:v", "1",
                    "-vf", "scale=512:-1", "-q:v", "5", str(out)], check=True)


def _shows(jpg, query):
    """Ask the model whether this frame really shows the query (place and thing). No key: no check, no clip."""
    if not os.environ.get("OPENAI_API_KEY"):
        return False
    from openai import OpenAI
    b64 = base64.b64encode(Path(jpg).read_bytes()).decode()
    r = OpenAI(api_key=os.environ["OPENAI_API_KEY"]).responses.create(model=MODEL, input=[{"role": "user", "content": [
        {"type": "input_text", "text": f"Does this video frame clearly show: {query}? It must be that country or city "
                                       "(signs, script, style), not somewhere else, and no person's face may be the "
                                       "main subject. Answer only YES or NO."},
        {"type": "input_image", "image_url": f"data:image/jpeg;base64,{b64}"}]}])
    return r.output_text.strip().upper().startswith("YES")


def stock_clip(query, require=(), taken=()):
    """Local path of a checked Pixabay clip for `query`, or None."""
    log = _log()
    if query in log:
        p = ROOT / log[query]["file"]
        return p if p.exists() and log[query]["file"] not in taken else None
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        return None
    try:
        r = requests.get("https://pixabay.com/api/videos/", timeout=30,
                         params={"key": key, "q": query[:100], "per_page": 12, "safesearch": "true"})
        r.raise_for_status()
        hits = r.json().get("hits", [])
    except Exception as e:  # noqa: BLE001 - stock is a nice extra; never sink a video over it
        print(f"warning: Pixabay search failed for {query!r}: {e}")
        return None
    CLIPS.mkdir(parents=True, exist_ok=True)
    tried = 0
    for h in hits:
        tags = h.get("tags", "").lower()
        if require and not any(w in tags or w in h.get("pageURL", "").lower() for w in require):
            continue
        if PEOPLE.search(tags) or not 4 <= h.get("duration", 0) <= 60:
            continue
        v = h.get("videos", {})
        src = (v.get("medium") or v.get("small") or {}).get("url")
        if not src:
            continue
        tried += 1
        if tried > 4:
            break
        path = CLIPS / f"pixabay-{h['id']}.mp4"
        if str(path.relative_to(ROOT)) in taken:
            continue
        try:
            path.write_bytes(requests.get(src, timeout=120).content)
            jpg = path.with_suffix(".jpg")
            _frame(path, jpg)
            ok = _shows(jpg, query)
        except Exception as e:  # noqa: BLE001
            print(f"warning: clip {h['id']} unusable: {e}")
            ok = False
        if ok:
            log[query] = {"file": str(path.relative_to(ROOT)), "source": h.get("pageURL", ""),
                          "credit": f"Video: {h.get('user', 'Pixabay user')} on Pixabay"}
            LOG.write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            return path
        path.unlink(missing_ok=True)
    print(f"note: no checked Pixabay clip for {query!r} ({len(hits)} found, {tried} shown to the model)")
    return None


def credit(query):
    e = _log().get(query)
    return f'{e["credit"]} ({e["source"]})' if e else None
