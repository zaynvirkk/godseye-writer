"""The pins of Stellr, Fluenetic, IQuest and Empyr: finished sheets of checked facts, chosen and laid out by code.

A model wrote these until 12-28. Read again after two model readers, 8 of its last 19 pins still had a wrong or senseless
line, while the most saved pins there are plain reference sheets of settled facts. So the facts are written down once in
pins/sheets, tests hold them to the rules learned from real pins, and code only picks: `# title | kind | which proven pin
of that kind it is modelled on | search`, a line with the description and hashtags, then the entries. A sheet with more
entries than its kind shows is a pool: each time another part of it is drawn, first what the last pins did not show."""
from __future__ import annotations

import collections
import random

from . import pin_pages as P
from .spanish import say

SAME_WAY = 3  # phrases hidden the same way on one sheet
HALF = 2  # a set holds at most one in HALF of one kind
SUM_SETS = {"fruit": ["apple", "banana", "cherry"], "snacks": ["pizza", "cookie", "coffee"], "animals": ["cat", "fish", "bird"], "space": ["rocket", "star", "moon"],
            "vehicles": ["car", "bike", "bus"], "music": ["guitar", "drum", "bell"]}
SECOND = {"phrase sheet": "With the English and how to say it", "word sheet": "40 to learn, with the English", "picture words": "20 words to learn", "riddle sheet": "18 riddles with answers",
          "picture sums": "The answer is upside down below", "word puzzles": "12 sayings hidden in words"}  # the line under a heading
NAME = {"rows": "a", "icons": "name", "answers": "a", "rebus": "answer"}  # what an entry is known by


def _entry(template: str, line: str) -> dict:
    left, right = (x.strip() for x in line.rsplit(" = ", 1))
    if template == "cards":
        return {"key": left, "values": [v.strip() for v in right.split("|")]}
    if template == "icons":
        name, text = (x.strip() for x in right.split("|"))
        return {"icon": left, "name": name, "text": text}
    if template == "rebus":
        how, a, *b = left.split()
        return {"how": how, "a": a, "b": " ".join(b), "answer": right}
    return dict(zip(("q", "a") if template == "answers" else ("a", "b"), (left, right)))


def library(kit: dict) -> list[dict]:
    """Every sheet of a project, whole."""
    out = []
    for block in (P.DATA / "sheets" / f"{kit['project']}.txt").read_text().removeprefix("# ").split("\n# "):
        head, words, *lines = [x for x in block.split("\n") if x.strip()]
        title, kind, nth, search = (x.strip() for x in head.split("|"))
        template = kit["formats"][kind]["template"]
        sheet = {"title": title, "kind": kind, "nth": int(nth) - 1, "search": search, "says": words}
        if template == "cards":
            sheet["labels"] = [x.strip() for x in lines.pop(0).removeprefix("labels:").split("|")]
        if template == "sums":
            sheet["theme"] = lines[0]
        else:
            if template == "rebus":
                lines = (P.DATA / "sheets" / "rebus.txt").read_text().splitlines()
            sheet["rows"] = [_entry(template, x) for x in lines]
        out.append(sheet)
    return out


def shows(kit: dict, sheet: dict) -> list[str]:
    """What a sheet shows, for the next set to show something else. All 12 signs are on every sheet of signs, so there it is the title."""
    if "theme" in sheet:
        return [f"sums of {sheet['theme']}"]
    if "keys" in kit["formats"][sheet["kind"]]:
        return [sheet["title"]]
    return [r[NAME[kit["formats"][sheet["kind"]]["template"]]] for r in sheet["rows"]]


def draw_from(kit: dict, sheet: dict, used: set[str], before: set[str], rng: random.Random) -> dict | None:
    """The sheet with as many entries as its kind shows; none when over a quarter of them are already in this set."""
    f = kit["formats"][sheet["kind"]]
    if "count" not in f:
        return None if used & set(shows(kit, sheet)) else sheet
    rows, name = sheet["rows"], NAME[f["template"]]
    if len(rows) > f["count"]:
        pool = sorted(rng.sample(rows, len(rows)), key=lambda r: (r[name] in used, r[name] in before))
        rows, seen, ways = [], set(), collections.Counter()
        for r in pool:
            if len(rows) < f["count"] and r[name] not in seen and ways[r.get("how", r[name])] < SAME_WAY:
                rows.append(r)
                seen.add(r[name])
                ways[r.get("how", r[name])] += 1
    return None if sum(r[name] in used for r in rows) * 4 > len(rows) else {**sheet, "rows": rows}


def sheets(kit: dict, avoid: list[str], before: set[str], rng: random.Random, many: int) -> list[dict]:
    """A set of pins: sheets not made yet, then those made longest ago; the kinds take turns, best measured first."""
    made = {t: -n for n, t in reversed(list(enumerate(avoid)))}  # `avoid` starts with the newest
    left = library(kit)
    rng.shuffle(left)
    out, used, kinds = [], set(), collections.Counter()
    while len(out) < many and (left := [s for s in left if kinds[s["kind"]] < many // HALF]):
        s = min(left, key=lambda s: (made.get(s["title"], -len(avoid)), kinds[s["kind"]], -kit["formats"][s["kind"]]["evidence"]["times"]))
        left.remove(s)
        if s := draw_from(kit, s, used, before, rng):
            out.append(s)
            used |= set(shows(kit, s))
            kinds[s["kind"]] += 1
    return out


def picture_sums(rng: random.Random, theme: str) -> dict:
    """Three sums give each picture's worth one after another; the fourth mixes adding and multiplying."""
    x, y, z = rng.sample(range(2, 13), 3)
    return {"pictures": SUM_SETS[theme], "answer": x + y * z,
            "sums": [[[0, 0, 0], "+", 3 * x], [[0, 1, 1], "+", x + 2 * y], [[1, 2, 2], "+", y + 2 * z], [[0, 1, 2], ["+", "×"], None]]}


def page(kit: dict, sheet: dict, rng: random.Random, look: int) -> tuple[str, dict]:
    """The sheet drawn, and the answer it prints when it is a sum."""
    f = kit["formats"][sheet["kind"]]
    pin = {**sheet, "subtitle": SECOND.get(sheet["kind"], ""), **{k: f.get(k) for k in ("columns", "icons", "steps")}}
    if "theme" in sheet:
        pin |= picture_sums(rng, sheet["theme"])
    if f.get("say"):
        pin["rows"] = [{**r, "say": say(r["a"])} for r in sheet["rows"]]
    return P.TEMPLATES[f["template"]](kit["project"], pin, look), {"answer": str(pin["answer"])} if "answer" in pin else {}
