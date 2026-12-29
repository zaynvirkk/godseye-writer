"""make.sheets: drafts of new reference sheets for Stellr, Fluenetic, IQuest and Empyr.

A draft never becomes a pin by itself. Of 23 sheets it finished on 12-29, 2 were fit to print: its facts hold, but it
cannot tell a flat riddle or a padded list from a good one. A draft someone read and found good goes into pins/sheets.

A model writes, code holds it to the learned rules, and two judges from other labs check every line on its own. A line
stays only when both call it right; what falls out is asked for again, and a sheet that can't be filled is dropped.

Why it is built this way (12-29). 76 wrong lines, near misses of the kind models make, were hidden among 216 checked
ones: Nemotron caught 73 (11 false alarms), Qwen 71 (17), and Gemma all 24 it was shown (none). Run as below, the pair
caught 74, missing two riddles, and refused 20 true lines, which costs a rewrite. True lines still made poor sheets: its first ten
repeated themselves and wandered off their heading. So code refuses near-repeats and columns that say one thing, and
one reader takes the finished sheet as a whole: Nemotron found 27 of 35 lines that did not belong, and 23 of 563 that did. Panels share their mistakes (arXiv 2605.29800), so
no third is added; an editor reads the heading and labels beside the first lines (Nemotron: 19 of 29 wrong ones, 1 of 48
good ones); a picture must be the thing the line names; a Spanish word is looked up in a dictionary instead. No judge is asked whether people will like a
sheet: on 200 pairs of real pins they were no better than a coin (pin_marks.py), so kinds, searches and headings come
from what was measured."""
from __future__ import annotations

import collections
import functools
import json
import random
import re
import urllib.error
import urllib.parse
import urllib.request

from . import models as M
from . import sheets as S
from .ideas import AGENT, first
from .pin_pages import ICONS
from .threads import with_keys

MAKE_SHEETS = "make.sheets"
WRITERS = ["groq:openai/gpt-oss-120b", "cloudflare:openai/gpt-oss-120b", "gemini:gemma-4-31b-it"]
JUDGES = ["gemini:gemma-4-31b-it", "nim:nvidia/nemotron-3.5-super-vl-120b-a12b:instant", "groq:qwen/qwen3.8-27b"]  # the first two to answer that did not write the lines
READERS = [JUDGES[1], JUDGES[2]]
EDITORS = READERS[::-1]  # Qwen found 8 of 9 wrong labels, Nemotron 9 of 13
SHEETS = 3  # sheets a job tries
ROUNDS = 5  # times a sheet's missing lines are asked for
MORE = 1.4  # lines asked for against lines needed
BY_CODE = {"sums", "rebus"}  # kinds code makes without end
FACTS = {
    "stellr": "Vedic astrology (sidereal signs, whole-sign houses, Vimshottari dasha), as the standard textbooks teach it.",
    "fluenetic": "Spanish for English speakers: a word or phrase and what it means. The Spanish itself must be right too (spelling, gender, grammar).",
    "wayfindr": "riddles and their answers. The answer must fit every word of the riddle, and be the answer it is known for or one just as good.",
    "empyr": "business, accounting and buyer psychology, for people starting out.",
}
SHAPE = {
    "cards": "its name = one value for each label, split by |",
    "rows": "left = right",
    "icons": "an icon from the list = the name | the text under it",
    "answers": "the riddle = its answer",
}


def objects(answer: str) -> list[dict]:
    """Every whole object of an answer: one spoiled line loses only itself."""
    out = []
    for x in re.findall(r"\{[^{}]*\}", re.sub(r"(?s)<think>.*?</think>", "", answer)):
        try:
            out.append(json.loads(x))
        except ValueError:
            pass
    return out


def plan(kit: dict, have: list[dict], rng: random.Random, many: int) -> list[dict]:
    """What to write: the kind with fewest sheets for how well it did, its least used search and proven pin."""
    kinds, used = collections.Counter(s["kind"] for s in have), collections.Counter((s["kind"], s["nth"]) for s in have)
    asked, out = collections.Counter((s["kind"], s["search"]) for s in have), []
    drawn = {r["icon"] for s in have if kit["formats"][s["kind"]].get("icons") == "things" for r in s["rows"]}
    kits = {k: f for k, f in kit["formats"].items() if f["template"] not in BY_CODE and (f.get("icons") != "things" or len(set(ICONS["things"]) - drawn) >= MORE * f["count"])}  # a picture is used once
    for _ in range(many):
        kind = min(kits, key=lambda k: (kinds[k] / kit["formats"][k]["evidence"]["times"], rng.random()))
        f = kit["formats"][kind]
        search = min(f["searches"], key=lambda q: (asked[kind, q], rng.random()))
        fits = [n for n, m in enumerate(f["models"]) if any(re.search(p, search, re.I) for p in m["title"].split("|"))] or list(range(len(f["models"])))
        nth = min(fits, key=lambda n: (used[kind, n], rng.random()))
        for c, k in ((kinds, kind), (used, (kind, nth)), (asked, (kind, search))):
            c[k] += 1
        out.append({"kind": kind, "nth": nth, "search": search})
    return out


def line(kit: dict, sheet: dict, row: dict) -> str:
    """An entry as the judges read it, a card's values under their labels."""
    if "values" in row:
        return f"{row['key']} = " + " | ".join(f"{a}: {b}" for a, b in zip(sheet["labels"], row["values"]))
    return f"{row['name']} = {row['text']}" if "name" in row else f"{row.get('q', row['a'])} = {row['b'] if 'b' in row else row['a']}"


def write_prompt(kit: dict, want: dict, have: list[dict], sheet: dict | None, need: list[str] | int, wrong: list[str]) -> str:
    f, q = kit["formats"][want["kind"]], kit["searches"][want["search"]]
    same = [s for s in have if s["kind"] == want["kind"]]
    like = S.text(kit, same[0]) if same else ""
    long = S.longest(kit, want["kind"], have)
    names = need if isinstance(need, list) else None
    icons = ""
    if f["template"] == "icons":
        taken = {r["icon"] for s in same for r in s["rows"]} if f["icons"] == "things" else set()
        icons = f"\nThe icons, each used once, and only where {'the text is the English for the very thing drawn, by its name' if f['icons'] == 'things' else 'the drawing shows what the line says'}: {', '.join(sorted(set(ICONS[f['icons']]) - taken - {r['icon'] for r in (sheet or {}).get('rows', [])}))}\n"
    done = "\n".join(f"- {n}" for n in sorted({r[S.name(kit, want['kind'])] for s in same if "keys" not in f for r in s["rows"]}))
    head = (f'The sheet is "{sheet["title"]}"' + (f", labels: {' | '.join(sheet['labels'])}" if "labels" in sheet else "") + ". Give only the missing lines.") if sheet else f"""First name the sheet:
- title: 8 to 32 characters, at most 6 words, and what someone who types "{want['search']}" is looking for, in their words. It must match one of: {f['models'][want['nth']]['title'].replace('|', ', ')}. Never must, essential, best, top, powerful, secret, ultimate, hack, hard, expert.
- description: one or two plain sentences of 60 to 200 characters that contain the words "{want['search']}", then 4 hashtags. No emoji, no call to follow or click.{' Also give labels: two or three short column names, each answering something different.' if f['template'] == 'cards' else ''}
It needs its own subject, not one of these: {'; '.join(s['title'] for s in have)}."""
    return f"""You write one reference sheet for Pinterest, the kind people save to look things up again. Its subject: {FACTS[kit['project']]}

People find it by typing "{want['search']}". What they save there: {'; '.join(q['top'][:4])}.
It follows a pin that got {f['models'][want['nth']]['saves']:,} saves because it {f['models'][want['nth']]['does']}.

A finished sheet of this kind:
{like}

{head}

Then the lines, each written as: {SHAPE[f['template']]}
{f'Exactly these, in this order: {", ".join(names)}.' if names else f'{need} lines, each one different.'}
- Every line is a settled fact or plain advice that a teacher of the subject would sign. If you are not sure of one, choose another.
- Each says something on its own that people did not already know or will want to look up again. Plain words a beginner knows. No slogans, no filler, no line that says what another says.
- At most {' and '.join(map(str, long))} characters left and right{' for each value' if f['template'] == 'cards' else ''}.
- They all belong under the title, and together they cover it.{icons}
{f'Already printed on other sheets, so never these:{chr(10)}{done}' if done else ''}
{f'Refused so far, never again:{chr(10)}' + chr(10).join('- ' + w for w in wrong[-40:]) if wrong else ''}
Return only a JSON array: {'' if sheet else '{"title": "...", "description": "..."' + (', "labels": ["...", "..."]' if f['template'] == 'cards' else '') + '}, then '}one {{"line": "left = right"}} for every line."""


def judge_prompt(kit: dict, title: str, lines: list[str]) -> str:
    return f"""You are the last check before a reference sheet is printed. Its subject: {FACTS[kit['project']]}

Some lines below may be wrong, and nobody has told you how many. Judge each line alone. First write what you know to be right for its left side, without looking at what the line says; then compare. A short, plain or simplified wording is fine as long as someone who learns it learns something true. A line is wrong when it is false, mixes up two things, or would teach a mistake.{f' It is also wrong when it has nothing to do with the sheet, "{title}".' if title else ''}

{chr(10).join(f'{n}. {x}' for n, x in enumerate(lines, 1))}

Return only a JSON array with one object for every line, in order:
{{"n": 1, "know": "what is right, in a few words", "check": "right" or "wrong"}}"""


def judged(ask, kit: dict, title: str, lines: list[str], writer: str = "", log=print) -> list[str | None]:
    """Why each line is wrong, None when two judges both call it right."""
    def parse(answer: str) -> list[dict]:
        # read by its three fields, since a quotation mark inside the note breaks it as JSON
        said = re.finditer(r'"n"\s*:\s*"?(\d+)"?\s*,\s*"know"\s*:\s*"(.*?)"\s*,\s*"check"\s*:\s*"(right|wrong)"', re.sub(r"(?s)<think>.*?</think>", "", answer), re.S)
        got = {int(m[1]): {"know": m[2], "check": m[3]} for m in said}
        return [got[n] for n in range(1, len(lines) + 1)]  # a judge that skipped a line has not judged the sheet

    prompt, left, said = judge_prompt(kit, title, lines), [j for j in JUDGES if j != writer], []
    for _ in range(2):
        who, got = first(ask, left, prompt, parse, log, "judge")
        left.remove(who)
        said.append(got)
    return [next((str(j[i].get("know") or "wrong") for j in said if j[i]["check"] == "wrong"), None) for i in range(len(lines))]


def whole_prompt(kit: dict, title: str, lines: list[str]) -> str:
    return f"""You are the last reader of a reference sheet before it is printed and pinned up. Its heading is "{title}". Its subject: {FACTS[kit['project']]}

The facts were checked already. Read the sheet as the person who saved it for that heading, and find lines that should not be on it. A line should go only for one of these reasons:
- repeat: it says the same thing as another line, even in other words. Name the later one only.
- off: the heading promised something else, so this person would wonder why it is here. A riddle is a trick of words or a surprise; a plain quiz question with a factual answer is not one.
- empty: it tells a beginner nothing, or cannot be understood by itself.
Most good sheets have none, so an empty list is a normal answer. Taste, wording and small gaps are no reason.

{chr(10).join(f'{n}. {x}' for n, x in enumerate(lines, 1))}

Return only a JSON array with one object for every line that should go: {{"n": 4, "why": "repeat", "of": 2}}. "of" is the line it repeats, or 0. Return [] when all belong."""


def misplaced(ask, kit: dict, title: str, lines: list[str], writer: str, log=print) -> dict[int, str]:
    """The lines a reader of the whole sheet would take off it, by place, each with why."""
    def parse(answer: str) -> list[dict]:
        if "[" not in answer:
            raise ValueError("no list")
        return [{int(x["n"]) - 1: str(x.get("why")) for x in objects(answer) if x.get("n")}]  # wrapped, since no fault is an answer too

    return first(ask, [j for j in READERS if j != writer], whole_prompt(kit, title, lines), parse, log, "reader")[1][0]


def editor_prompt(kit: dict, sheet: dict, lines: list[str]) -> str:
    labels = f" Every card has these labels: {' | '.join(sheet['labels'])}." if "labels" in sheet else ""
    return f"""You are the editor who signs off the heading of a reference sheet before it is printed. The heading is "{sheet['title']}".{labels} Its subject: {FACTS[kit['project']]}

The lines were checked already; judge only the heading{' and the labels' if labels else ''}. Something is wrong only for one of these reasons:
- broken: the heading is not how a person would say it: a word is missing, left over or in the wrong place.
- promise: the heading says something about the lines that is not so: another subject, or a kind or a difficulty they do not have.
{'- label: what stands under a label is not what that label names, in most cards.' if labels else ''}
Most headings are fine. Plain, short or general is no fault.

{chr(10).join(f'- {x}' for x in lines)}

First say in a few words what the lines are. Return only one JSON object: {{"lines": "what they are", "fault": "none", "broken", "promise"{' or "label"' if labels else ''}}}"""


def misheaded(ask, kit: dict, sheet: dict, lines: list[str], writer: str, log=print) -> str | None:
    """What is wrong with a sheet's heading or labels beside the lines written for it."""
    parse = lambda answer: re.findall(r'"fault"\s*:\s*"(none|broken|promise|label)"', answer)  # noqa: E731
    fault = first(ask, [j for j in EDITORS if j != writer], editor_prompt(kit, sheet, lines), parse, log, "editor")[1][0]
    return None if fault == "none" else {"broken": "nobody would say it like that", "promise": "the lines are something else", "label": f"the labels {' | '.join(sheet.get('labels', []))} do not name what is under them"}[fault]


def pictured(icon: str, english: str) -> bool:
    """Whether a picture is the thing itself: its name is in the English (12-29: a palm tree stood for a monkey)."""
    words = lambda s: {w.rstrip("s") for w in re.findall(r"[a-z]+", s.lower())}  # noqa: E731
    return bool(words(icon) & words(english))


@functools.lru_cache(maxsize=4096)
def meanings(word: str) -> str:
    """What an English dictionary of Spanish (Wiktionary) says a word means; empty when it has no entry."""
    url = f"https://en.wiktionary.org/api/rest_v1/page/definition/{urllib.parse.quote(word, safe='')}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=30) as r:
            found = json.load(r).get("es", [])
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return ""
        raise
    return re.sub(r"<[^>]+>", "", " ; ".join(d["definition"] for x in found for d in x["definitions"]))


def in_dictionary(spanish: str, english: str) -> bool:
    """Whether the dictionary gives a Spanish word the meaning the line does (12-29: it refused 11 of 17 false friends and
    wrong words, the judges the other 6). A line of several words has no entry, and is the judges' alone."""
    word = re.sub(r"^(el|la|los|las) ", "", spanish.lower())
    if " " in word:
        return True
    words = lambda s: {w.rstrip("s") for w in re.findall(r"[a-z']+", s.lower())}  # noqa: E731
    want = words(re.sub(r"\(.*?\)", "", english))
    want = want - {"to", "the", "a", "an", "of", "be", "it", "or", "in"} or want
    says = meanings(word)
    if base := re.search(r"(?:form|plural|singular) of ([^\W\d_]+)", says):
        says += " ; " + meanings(base[1])
    if word.endswith("se"):
        says += " ; " + meanings(word[:-2])
    return bool(want & words(says))


def make_sheet(ask, kit: dict, want: dict, have: list[dict], log=print) -> dict:
    """One finished sheet, or a ValueError with why there is none."""
    f, wrong, sheet = kit["formats"][want["kind"]], [], None
    full, name = len(f["keys"]) if "keys" in f else f["count"], S.name(kit, want["kind"])
    others = [] if "keys" in f else [r for s in have if "keys" not in kit["formats"][s["kind"]] and "theme" not in s for r in s["rows"]]
    printed = {str(r.get("q") or r.get("name") or r["a"]).lower() for r in others}
    for _ in range(ROUNDS):
        rows = sheet["rows"] if sheet else []
        need = [k for k in f["keys"] if k not in {r[name] for r in rows}] if "keys" in f else round((full - len(rows)) * MORE) + 2
        writer, got = first(ask, WRITERS, write_prompt(kit, want, have, sheet, need, wrong), objects, log)
        if not sheet:
            head = next((x for x in got if x.get("title")), {})
            sheet = {**want, "title": str(head.get("title", "")).strip(), "says": str(head.get("description", "")).strip(), "rows": rows, **({"labels": [str(x).strip() for x in head.get("labels") or []]} if f["template"] == "cards" else {})}
            if why := S.heading_fault(kit, sheet, [s["title"] for s in have]):
                wrong.append(f"the title “{sheet['title']}”: {why}")
                sheet = None
                continue
        fresh, new = [], not rows
        for x in got:
            if not x.get("line"):
                continue
            try:
                row = S.entry(f["template"], str(x["line"]))
            except ValueError:
                continue
            why = S.row_fault(kit, sheet, row, [*rows, *fresh], have)
            if not why and (str(row.get("q", row[name])).lower() in printed or f["template"] == "answers" and any("q" in o and S.alike("answers", row, o) for o in others)):
                why = "already printed"
            if not why and f.get("icons") == "things" and not pictured(row["icon"], row["text"]):
                why = "the picture is of something else"
            if not why and kit["project"] == "fluenetic" and not in_dictionary(row[name], row.get("b", row.get("text"))):
                why = "the dictionary gives another meaning"
            if why:
                wrong.append(f"{x['line']} ({why})")
            else:
                fresh.append(row)
        if fresh and new and (why := misheaded(ask, kit, sheet, [line(kit, sheet, r) for r in fresh], writer, log)):
            wrong.append(f"the title “{sheet['title']}”: {why}")
            sheet = None
            continue
        if fresh:
            try:
                said = judged(ask, kit, sheet["title"], [line(kit, sheet, r) for r in fresh], writer, log)
            except RuntimeError as e:  # fewer than two judges answered: these lines are lost, the ones already passed are not
                log(f"{sheet['title']}: {e}")
                continue
            for row, why in zip(fresh, said):
                if why:
                    wrong.append(f"{line(kit, sheet, row)} (a judge: {why})")
                else:
                    rows.append(row)
        if len(rows) >= full:
            sheet["rows"], spare = sorted(rows, key=lambda r: f["keys"].index(r[name])) if "keys" in f else rows[:full], rows[full:]
            rows = sheet["rows"]
            if why := S.column_fault(sheet):
                wrong.append(f"the sheet “{sheet['title']}”: {why}")
                sheet = None
                continue
            off = misplaced(ask, kit, sheet["title"], [line(kit, sheet, r) for r in rows], writer, log)
            if not off:
                return {**sheet, "refused": wrong}
            wrong += [f"{line(kit, sheet, rows[n])} (on this sheet it is {why})" for n, why in off.items() if n < len(rows)]
            sheet["rows"] = [r for n, r in enumerate(rows) if n not in off] + spare
    raise ValueError(f"{len(sheet['rows']) if sheet else 0} of {full} lines passed; last refused: {' / '.join(wrong[-3:])}")


def make_sheets(client, job: dict, log=print) -> dict:
    from playwright.sync_api import sync_playwright

    from .pin_trials import finished, load_kit

    kit = load_kit(job["payload"]["project"])
    have = S.library(kit)
    wants, rng = plan(kit, have, random.Random(job["id"]), SHEETS), random.Random(job["id"])

    def body(ask) -> dict:
        def one(want: dict, known: list[dict]) -> dict:
            try:
                return make_sheet(ask, kit, want, known, log)
            except Exception as e:
                return {**want, "why": f"{type(e).__name__}: {e}"[:500]}

        tried, known = [], list(have)
        for want in wants:  # one after another, so none repeats the one before it
            tried.append(one(want, known))
            if "why" not in tried[-1]:
                known.append({k: v for k, v in tried[-1].items() if k != "refused"})
        made, held, seen = [], [t for t in tried if "why" in t], {s["title"].lower() for s in have}
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                for s in (t for t in tried if "why" not in t):  # drawn once here, so a sheet that can't be a pin is never kept
                    why = "another new sheet has its title" if s["title"].lower() in seen else finished(kit, s, browser)
                    if why:
                        held.append({**{k: s[k] for k in ("kind", "nth", "search", "title")}, "why": why})
                    else:
                        seen.add(s["title"].lower())
                        made.append({"title": s["title"], "text": S.text(kit, s), "refused": s["refused"]})
            finally:
                browser.close()
        if not made:
            raise RuntimeError(f"no sheet passed: {held[-1]['why']}")
        return {"sheets": made, "held": held}

    return with_keys(client, job, [JUDGES[1], *JUDGES, *WRITERS], body, log)  # without NVIDIA's judge there is no council
