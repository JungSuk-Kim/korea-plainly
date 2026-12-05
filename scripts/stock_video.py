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


def _log():
    return json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {}


def _frame(path, out):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "1", "-i", str(path), "-frames:v", "1",
                    "-vf", "scale=512:-1", "-q:v", "5", str(out)], check=True)


COUNTRY = re.compile(r"(?i)\b(united states|the us|usa|american|south korea|korean|korea|japanese|japan|taiwanese|taiwan)\b")


def queries(query, require=()):
    """Stock sites match short searches: the full one, then 2-4 key words, then the required words."""
    query = re.sub(r"\(.*?\)", " ", query).strip()   # "(in the US)" is for the check, not the search
    out = [query]
    short = " ".join(COUNTRY.sub(" ", query).split()[:4])
    if short and short.lower() != query.lower():
        out.append(short)
    if require:
        out.append(" ".join(require))
    seen = []
    for q in out:
        if q.lower() not in [x.lower() for x in seen]:
            seen.append(q)
    return seen


def _shows(jpg, query, place=None):
    """Ask the model whether this picture fits the scene. A generic scene (a tip on a table, a transit card) need
    not prove its country, but must not plainly show another one; a named place must really be that place."""
    if not os.environ.get("OPENAI_API_KEY"):
        return False
    from openai import OpenAI
    b64 = base64.b64encode(Path(jpg).read_bytes()).decode()
    rule = (f"It must really be {place}." if place else
            "It is fine if the country cannot be proven from the picture, but answer NO if it clearly shows a "
            "different country from the one named (for example Korean signs for a scene in the US).")
    r = OpenAI(api_key=os.environ["OPENAI_API_KEY"]).responses.create(model=MODEL, input=[{"role": "user", "content": [
        {"type": "input_text", "text": f"Scene wanted for a travel video: {query}. Is the MAIN SUBJECT of this "
                                       "picture clearly that scene, so a viewer would recognise it at a glance? "
                                       "Answer NO for anything only loosely related (food when the scene is tipping, "
                                       f"a building when it is cash), for something else, or for a close-up face. {rule} "
                                       "Answer only YES or NO."},
        {"type": "input_image", "image_url": f"data:image/jpeg;base64,{b64}"}]}])
    ans = r.output_text.strip()
    print(f"check {query[:60]!r}: {ans[:80]!r}")
    return ans.upper().lstrip("*\"' ").startswith("YES")


def _search(kind, key, q):
    url = "https://pixabay.com/api/videos/" if kind == "video" else "https://pixabay.com/api/"
    params = {"key": key, "q": q[:100], "per_page": 15, "safesearch": "true"}
    if kind == "photo":
        params["image_type"] = "photo"
    r = requests.get(url, timeout=30, params=params)
    r.raise_for_status()
    return r.json().get("hits", [])


def _find(kind, query, require=(), taken=(), place=None):
    """A checked Pixabay video or photo for `query` (several searches, up to 6 candidates shown to the model)."""
    log = _log()
    lk = query if kind == "video" else "photo:" + query
    if lk in log:
        p = ROOT / log[lk]["file"]
        return p if p.exists() and log[lk]["file"] not in taken else None
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        return None
    CLIPS.mkdir(parents=True, exist_ok=True)
    tried, found, seen = 0, 0, set()
    for q in queries(query, require):
        try:
            hits = _search(kind, key, q)
        except Exception as e:  # noqa: BLE001 - stock is a nice extra; never sink a video over it
            print(f"warning: Pixabay {kind} search failed for {q!r}: {e}")
            continue
        found += len(hits)
        for h in hits:
            if h["id"] in seen or tried >= 6:
                continue
            seen.add(h["id"])
            if kind == "video":
                if not 4 <= h.get("duration", 0) <= 60:
                    continue
                v = h.get("videos", {})
                src = (v.get("medium") or v.get("small") or {}).get("url")
                path = CLIPS / f"pixabay-{h['id']}.mp4"
            else:
                src = h.get("largeImageURL") or h.get("webformatURL")
                path = ROOT / "_shorts" / "photos" / f"pixabay-{h['id']}.jpg"
            if not src or str(path.relative_to(ROOT)) in taken:
                continue
            tried += 1
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(requests.get(src, timeout=120).content)
                jpg = path.with_suffix(".check.jpg")
                if kind == "video":
                    _frame(path, jpg)
                else:
                    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-vf", "scale=512:-1",
                                    "-q:v", "5", str(jpg)], check=True)
                ok = _shows(jpg, query, place)
                jpg.unlink(missing_ok=True)
            except Exception as e:  # noqa: BLE001
                print(f"warning: Pixabay {kind} {h['id']} unusable: {e}")
                ok = False
            if ok:
                log[lk] = {"file": str(path.relative_to(ROOT)), "source": h.get("pageURL", ""),
                           "credit": f"{'Video' if kind == 'video' else 'Photo'}: {h.get('user', 'Pixabay user')} on Pixabay"}
                LOG.write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                return path
            path.unlink(missing_ok=True)
    print(f"note: no checked Pixabay {kind} for {query!r} ({found} found, {tried} shown to the model)")
    return None


def stock_clip(query, require=(), taken=(), place=None):
    return _find("video", query, require, taken, place)


def stock_photo(query, require=(), taken=(), place=None):
    return _find("photo", query, require, taken, place)


def credit_for_file(f):
    for e in _log().values():
        if e.get("file") == f:
            return f'{e["credit"]} ({e["source"]})'
    return None


def credit(query):
    e = _log().get(query)
    return f'{e["credit"]} ({e["source"]})' if e else None
