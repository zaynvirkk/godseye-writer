"""The mark on a finished pin: would GodsEye post it. No person and no model is asked.

A pin is marked against the best real ones on three things:
- Saves. learn.py measured what separates the most saved pins of the kinds GodsEye draws from the least saved: how full
  they are, how short the title and the heading are, a light background, no figure and no hype word. Tried on searches
  it had not seen, the half it rated higher had 1.9 times the saves of the other half (pins/scorer.json). Dreadr's pins
  carry no words, so their proof is the kind itself.
- The page. The pin's link must open on what the pin is about, in the page's title or first heading.
- The words. Code's own words are facts it knows. A model's are not posted while over one in ten pins of its project
  still had a wrong or senseless line when a whole finished set was read again after both readers (the kit's `reread`).
Models were tried as judges (12-28): shown 200 pairs of real pins without their saves, GPT-OSS picked the more saved one
in 49 of 100, Gemma 49 and Qwen 55, where a coin gets 50 and the scorer 69. So none has a say here."""
from __future__ import annotations

import bisect
import html
import json
import math
import re
import urllib.request

from . import pin_pages as P

SCORER = json.loads((P.DATA / "scorer.json").read_text())


def score(lines: int, heading: str, title: str) -> float:
    """How a pin compares with the measured ones, from what a reader sees of it before reading on. Code already refuses
    a dark page and a hype word, so those two are always kept."""
    words = re.findall(r"[a-zà-ÿ']+", heading.lower())
    has = {"lines": math.log1p(lines), "heading words": len(words), "light": 1, "figure": bool(re.search(r"\d", heading)), "title": len(title) / 60, "hype": 0}
    return sum((has[t["name"]] - t["mean"]) / t["spread"] * t["weight"] for t in SCORER["terms"])


def opening(url: str) -> str:
    """The title and first heading of a page, which is what someone who taps a pin sees first."""
    with urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": "Mozilla/5.0"}), timeout=60) as r:
        page = r.read().decode(errors="replace")
    found = [re.search(rf"(?is)<{tag}\b[^>]*>(.*?)</{tag}>", page) for tag in ("title", "h1")]
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", m[1])).strip() for m in found if m)


def mark(kit: dict, pin: dict, lines: int, url: str) -> dict:
    """{"post": bool, "saves": why, "page": why, "words": why}."""
    if real := SCORER["projects"].get(kit["project"]):
        better = round(bisect.bisect_left(real, score(lines, pin["title"], pin["pin"]["title"])) / len(real) * 100)
        saved, h = better >= SCORER["bar"], SCORER["held"]
        saves = f"Built better than {better}% of the real pins like it. " + (f"The better half got {h['times']} times the saves of the rest." if saved else f"It takes {SCORER['bar']}%.")
    else:
        e = pin["evidence"]
        saved = e["low"] > 1
        saves = f"This kind got {e['times']} times the saves of others, and at least {e['low']}."
    try:
        said = opening(url)
        fits = bool(re.search(kit["about"], said, re.I))
        page = f"Its link opens on “{said[:90].strip()}”" + ("." if fits else ", which is not what the pin shows.")
    except OSError as e:
        fits, page = False, f"Its link could not be opened ({type(e).__name__})."
    again = kit.get("reread")
    sound = not again or again["wrong"] * 10 <= again["pins"]
    words = f"A model wrote its words, and {again['wrong']} of the last {again['pins']} such pins read again had a mistake." if again else "Its words are written by code from known facts."
    return {"post": saved and fits and sound, "saves": saves, "page": page, "words": words}
