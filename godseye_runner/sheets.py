"""The pins of Stellr, Fluenetic, IQuest and Empyr: finished sheets of checked facts, chosen and laid out by code.

Until 12-28 a model wrote each pin as it was made, and 8 of its last 19 still had a wrong or senseless line, while the
most saved pins there are plain reference sheets of settled facts. So facts are checked once, before any pin, and only
sheets in pins/sheets are printed; the council (pin_council.py) drafts more. All are held
to the rules learned from real pins below, and code only picks: `# title | kind | which proven pin
of that kind it is modelled on | search`, a line with the description and hashtags, then the entries. A sheet with more
entries than its kind shows is a pool: each time another part of it is drawn, first what the last pins did not show."""
from __future__ import annotations

import collections
import random
import re

from . import pin_pages as P
from .pin_rules import problem
from .spanish import say

SAME_WAY = 3  # phrases hidden the same way on one sheet
HALF = 2  # a set holds at most one in HALF of one kind
SUM_SETS = {"fruit": ["apple", "banana", "cherry"], "snacks": ["pizza", "cookie", "coffee"], "animals": ["cat", "fish", "bird"], "space": ["rocket", "star", "moon"],
            "vehicles": ["car", "bike", "bus"], "music": ["guitar", "drum", "bell"]}
SECOND = {"phrase sheet": "With the English and how to say it", "word sheet": "40 to learn, with the English", "picture words": "20 words to learn", "riddle sheet": "18 riddles with answers",
          "picture sums": "The answer is upside down below", "word puzzles": "12 sayings hidden in words"}  # the line under a heading
NAME = {"rows": "a", "icons": "name", "answers": "a", "rebus": "answer"}  # what an entry is known by
WORN = r"\b(must|essentials?|best|top|powerful|secrets?|ultimate|hacks?|game.?changer|mind.?blowing|unlock|elevate|insane|genius|hard(er|est)?|experts?)\b|\bcheat\b(?! sheets?\b)"  # and no difficulty nobody measured
ASKS = {"verbs": "verb", "slang": "slang", "mexican": "mexic", "questions": "question|ask", "rising": "rising", "moon": "moon", "nakshatra": "nakshatra", "riddles": "riddle"}  # a search that names one thing wants it in the heading
SAYS = {"over": "{a}over(the)?{b}", "inside": "{a}inthe{b}", "between": "{a}betweenthe{b}s", "double": "double{a}", "broken": "(broken|split){a}", "down": "down{a}|{a}down", "up": "up{a}|{a}up",
        "back": "back{a}|{a}back", "big": "big{a}", "small": "small{a}", **{c: c + "{a}" for c in P.INKS}}  # how a rebus is read
_letters = lambda s: re.sub(r"[^a-z]", "", s.lower())  # noqa: E731


def entry(template: str, line: str) -> dict:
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


def library(kit: dict, drafts: list[str] = ()) -> list[dict]:
    """Every sheet of a project, whole: the checked ones, then any `drafts` given."""
    out = []
    for block in "\n".join([(P.DATA / "sheets" / f"{kit['project']}.txt").read_text(), *drafts]).removeprefix("# ").split("\n# "):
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
            sheet["rows"] = [entry(template, x) for x in lines]
        out.append(sheet)
    return out


def text(kit: dict, sheet: dict) -> str:
    """A sheet as library() reads it."""
    left = {"cards": lambda r: f"{r['key']} = {' | '.join(r['values'])}", "icons": lambda r: f"{r['icon']} = {r['name']} | {r['text']}",
            "answers": lambda r: f"{r['q']} = {r['a']}", "rows": lambda r: f"{r['a']} = {r['b']}"}[kit["formats"][sheet["kind"]]["template"]]
    labels = [f"labels: {' | '.join(sheet['labels'])}"] if "labels" in sheet else []
    return "\n".join([f"# {sheet['title']} | {sheet['kind']} | {sheet['nth'] + 1} | {sheet['search']}", sheet["says"], *labels, *map(left, sheet["rows"])]) + "\n"


def name(kit: dict, kind: str) -> str:
    return NAME.get(kit["formats"][kind]["template"], "key")


SAME = 0.7  # share of words two riddles may not have in common


def _words(t: str) -> set[str]:
    return {re.sub(r"(ability|icity|ing|es|e|s)$", "", w) for w in re.findall(r"[^\W\d_]{3,}", t.lower())} - {"the", "and", "for", "end", "your", "you", "what", "can", "that", "deal", "logic", "rate", "price", "pricing"}


def alike(template: str, a: dict, b: dict) -> bool:
    """Whether two entries are one thing twice, however worded (12-28: the council's first sheets had Bundling beside
    Bundle Deal Logic, and one riddle three times)."""
    if template == "answers":
        x, y = _words(a["q"]), _words(b["q"])
        return a["a"].lower() == b["a"].lower() and len(x & y) >= SAME * min(len(x), len(y))
    x, y = (_words(e.get("name") or e.get("a") or "") for e in (a, b))
    return template == "icons" and bool(x and y) and (x <= y or y <= x)


def column_fault(sheet: dict) -> str | None:
    """A column that says nearly the same in every row tells nobody anything; the thinnest good one has 4 values for 12 signs."""
    for n, label in enumerate(sheet.get("labels", [])):
        if len({r["values"][n] for r in sheet["rows"]}) * 3 < len(sheet["rows"]):
            return f"{label} says the same in most rows"
    return None


def heading_fault(kit: dict, s: dict, taken: list[str]) -> str | None:
    """Which learned rule a sheet's title, description or labels break."""
    f, title, says = kit["formats"][s["kind"]], s["title"], s["says"]
    words = lambda t: {w.rstrip("s") for w in re.findall(r"[^\W\d_]{3,}", t.lower())} - {"the", "for", "how", "with", "and"}  # noqa: E731
    if not 8 <= len(title) <= 32 or len(title.split()) > 6 or "|" in title or title.lower() in {t.lower() for t in taken}:
        return "8 to 32 characters, 6 words, and not another sheet's"
    if worn := re.search(WORN, title, re.I):
        return f"says {worn[0]}"
    if not re.search(f["models"][s["nth"]]["title"], title, re.I):
        return "does not match its proven pin"
    if weak := next((w for w in kit["weak"] if re.search(w["words"], title, re.I)), None):
        return f"{weak['measured']} did badly"
    if not all(re.search(rx, title, re.I) for w, rx in ASKS.items() if w in s["search"]):
        return "does not answer its search"
    if s["search"] not in f["searches"] or words(s["search"]) - words(f"{title} {says}"):
        return "the description leaves out what people type"
    if problem({"title": title, "description": says}) or not re.search(r"^[^#\n]*[.?] (#\w+ ?){3,5}$", says):
        return "the description is one or two sentences, then 3 to 5 hashtags"
    if any(int(n) != len(f["keys"]) if "keys" in f else int(n) != f.get("count", int(n)) for n in re.findall(r"\b\d+\b(?! ?%)", title) + re.findall(r"\b(\d+) (?:\w+ ){0,2}(?:words|riddles|terms|phrases)\b", says)):
        return "counts what is not there"
    if "labels" in s and not (2 <= len(s["labels"]) <= 3 and all(0 < len(x) <= 20 and "|" not in x for x in s["labels"])):
        return "two or three labels of at most 20 characters"
    return None


def longest(kit: dict, kind: str, have: list[dict]) -> tuple[int, int]:
    """The longest left and right side printed on a sheet of a kind so far: what is known to fit."""
    rows = [r for s in have if s["kind"] == kind for r in s["rows"]]
    pairs = [(r["key"], max(r["values"], key=len)) if "values" in r else (r["name"], r["text"]) if "name" in r else (r.get("q", r["a"]), r["a"] if "q" in r else r["b"]) for r in rows]
    return max(len(a) for a, _ in pairs), max(len(b) for _, b in pairs)


def row_fault(kit: dict, s: dict, r: dict, before: list[dict], have: list[dict] = ()) -> str | None:
    """Which rule an entry breaks, beside the entries before it; with the library, its lengths too."""
    f, key = kit["formats"][s["kind"]], name(kit, s["kind"])
    parts = [str(v) for k, v in r.items() if k != "values" and not ("how" in r and k == "b")] + r.get("values", [])
    if not all(x.strip() for x in parts) or any("|" in x or "\n" in x for x in parts):
        return "an empty or broken line"
    if r[key].lower() in {b[key].lower() for b in before} and f["template"] != "answers":
        return "twice on one sheet"
    if twin := next((b for b in before if alike(f["template"], r, b)), None):
        return f"says the same as {twin[key]}"
    if f.get("icons") == "things" and not re.match(r"(el|la|los|las) ", r["name"]):
        return "a Spanish noun without its article"
    if "keys" in f and r[key] not in f["keys"]:
        return "not one of its names"
    if "values" in r and len(r["values"]) != len(s["labels"]):
        return "a value for each label"
    unit = lambda v: re.sub(r"^[\d,.]+\W*", "", v).rstrip("s")  # noqa: E731
    if "values" in r and (odd := next((v for b in before for v, w in zip(r["values"], b["values"]) if v[:1].isdigit() and w[:1].isdigit() and unit(v) != unit(w)), None)):
        return f"“{odd}” is worded unlike the rest of its column"
    if "icon" in r and (r["icon"] not in P.ICONS[f["icons"]] or r["icon"] in {b["icon"] for b in before}):
        return "no such icon, or used twice"
    if "how" in r and not re.fullmatch(SAYS[r["how"]].format(a=_letters(r["a"]), b=_letters(r["b"])), _letters(r["answer"])):
        return "the picture says something else"
    if f.get("say") and not ("?" in r["b"]) == ("¿" in r["a"]) == (r["a"].count("?") == 1):
        return "a question on one side only"
    if have:
        a, b = longest(kit, s["kind"], have)
        left, right = (r["key"], r["values"]) if "values" in r else (r["name"], [r["text"]]) if "name" in r else (r.get("q", r["a"]), [r["a"] if "q" in r else r["b"]])
        if len(left) > a or any(len(x) > b for x in right):
            return f"longer than {a} and {b} characters"
    return None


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
