#!/usr/bin/env python3
"""Hand-run YouTube housekeeping (workflow "YouTube cleanup").

delete ID...   deletes private drafts. Refuses any video that is public, unlisted or scheduled, or that the site
               logs in content/shorts/uploads.json, so a live video can never be removed by mistake.
thumbs ID...   prints each video's thumbnails and saves the largest to _shorts/thumbcheck-<id>.jpg to look at.
"""
import json
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from youtube_shorts import token  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
API = "https://www.googleapis.com/youtube/v3/videos"


def info(auth, ids):
    r = requests.get(API, headers=auth, timeout=30, params={"part": "snippet,status", "id": ",".join(ids)})
    r.raise_for_status()
    return {v["id"]: v for v in r.json().get("items", [])}


def delete(ids):
    auth = token()
    logged = {v.get("youtube") for v in json.loads((ROOT / "content/shorts/uploads.json").read_text()).values()}
    found = info(auth, ids)
    for vid in ids:
        v = found.get(vid)
        if not v:
            print(f"{vid}: not found (already gone?)")
            continue
        st = v["status"]
        if vid in logged or st.get("privacyStatus") != "private" or st.get("publishAt"):
            print(f"{vid}: NOT deleted ({st.get('privacyStatus')}, scheduled={bool(st.get('publishAt'))}, logged={vid in logged})")
            continue
        r = requests.delete(API, headers=auth, timeout=30, params={"id": vid})
        print(f"{vid}: {'deleted' if r.status_code == 204 else f'failed {r.status_code} {r.text[:200]}'} - {v['snippet']['title']}")


def thumbs(ids):
    auth = token()
    for vid, v in info(auth, ids).items():
        t = v["snippet"].get("thumbnails", {})
        print(vid, v["snippet"]["title"], {k: (x.get("width"), x.get("height"), x.get("url")) for k, x in t.items()})
        best = max(t.values(), key=lambda x: x.get("width", 0), default=None)
        if best:
            img = requests.get(best["url"], timeout=30)
            if img.ok:
                (ROOT / "_shorts" / f"thumbcheck-{vid}.jpg").write_bytes(img.content)


if __name__ == "__main__":
    cmd, ids = sys.argv[1], sys.argv[2:]
    {"delete": delete, "thumbs": thumbs}[cmd](ids)
