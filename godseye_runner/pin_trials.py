"""trial.pins: the pins GodsEye would post on Pinterest by itself, shown to the owner on Trials and booked nowhere.

What a pin may be is learned, not guessed (12-26). review/pinterest-stills-3/src/learn.py compared 1,079 real pins with
others of the same age in the same search, and wrote pins/gates.json (the rules, each with its figure) and, in each
project's kit, its kinds, its searches, the topics that did badly and the proven pins an idea may be modelled on. Dreadr's
kit comes from outfits.py beside it (12-27): 640 pins from the searches people who buy dark shirts type.
Pinterest shows nobody else's clicks, so saves stand in for them until GodsEye's own pins have visits.

1. Ideas: a writer proposes ideas, each modelled on one proven pin. Code refuses any that breaks a rule.
2. Pick: the kinds take turns, the best measured first, and no search is used twice while another is free.
3. Write: the writer fills the kind's template. Code checks it (counts, lengths, repeats, real moves, a balanced week).
4. Edit: a copy editor puts the heading and the Pinterest words into plain English and names lines that read wrong.
5. Read: a second model answers every riddle blind and reads every other line for anything false, vague or said twice;
   what it names goes back to the writer. A puzzle is made and solved by code, never by a model.
6. Fit: a browser sizes the words to the page, and what still spills goes back to be shortened.
The pins still missing are made side by side, and when the ideas run out before six pins pass, more are asked for.
The figures shown under a pin come from the kit, never from a model."""
from __future__ import annotations

import collections
import json
import random
import re
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from . import pin_pages as P
from .client import BadJob
from .ideas import WRITERS as LINES, bullets, close, drafts_in, first
from .pin_rules import RULES, problem
from .spanish import say
from .threads import with_keys

TRIAL_PINS = "trial.pins"
# The reader thinks before it answers. On the first trial (12-25) an instant reading passed "EBITDA: profit before tax and
# interest"; read again three times each way, only the thinking one also caught "current assets minus liabilities" every time.
GATES = json.loads((P.DATA / "gates.json").read_text())["gates"]
NEMOTRON = "nim:nvidia/nemotron-3.5-super-vl-120b-a12b"
# 12-26: Google turned every Gemma call away for hours and no pin was written. Given the same two prompts, thinking Nemotron
# had 23 of 28 ideas pass the rules, Qwen 20 and GPT-OSS 14 of 26, so it writes whenever Gemma is busy.
WRITERS = [*LINES, NEMOTRON]
READERS = [NEMOTRON, "groq:qwen/qwen3.8-27b", *LINES]
EDITORS = [READERS[1], READERS[0], *LINES]  # another model first than the reader's, so two judges see a pin
SHOWN = 6  # pins a trial shows for each project
IDEAS = 14  # ideas asked for at a time, so a kind whose first idea fails has another
ASKED = 3  # times ideas are asked for in one job
TRIES = 4  # times one pin is written before its idea is given up
STOP_AT = 100 * 60  # seconds into a job after which no new idea starts
TITLE, SUBTITLE = 46, 40  # characters that still read on a phone
HEADING_WORDS, PIN_TITLE = 6, 60  # pins/gates.json: longer ones are saved less
TWICE = 2  # ideas one proven pin may lend its shape to in a job
SPARE = {"rows": 6, "answers": 7, "icons": 4, "rebus": 8}  # entries asked for beyond the count, so a wrong one can go
SUM_SETS = {"fruit": ["apple", "banana", "cherry"], "snacks": ["pizza", "cookie", "coffee"], "animals": ["cat", "fish", "bird"], "space": ["rocket", "star", "moon"],
            "vehicles": ["car", "bike", "bus"], "music": ["guitar", "drum", "bell"]}  # the pictures of a sums puzzle, by the theme its idea names
WORN = re.compile(r"\b(must|essentials?|best|top|powerful|secrets?|ultimate|hacks?|game.?changer|you won't believe|mind.?blowing|nobody tells you|unlock|elevate|insane|genius)\b", re.I)
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
# What a day of each name trains: every move on it must be one of these.
TRAINS = {"push": {"chest", "shoulders", "triceps"}, "pull": {"back", "biceps", "traps", "shoulders", "forearms"}, "legs": {"quads", "hamstrings", "glutes", "calves"},
          "lower": {"quads", "hamstrings", "glutes", "calves", "core"}, "upper": {"chest", "back", "shoulders", "biceps", "triceps", "traps"}, "full body": set(m["muscle"] for m in P.MOVES.values()),
          "chest": {"chest", "triceps"}, "back": {"back", "biceps", "traps"}, "shoulders": {"shoulders", "traps", "triceps"}, "arms": {"biceps", "triceps", "forearms"}, "core": {"core"}, "glutes": {"glutes", "hamstrings", "quads"}}
REAR = {"rear-delt-fly", "reverse-pec-deck", "face-pull", "prone-y-raise"}  # shoulder moves that pull; every other one pushes
ONE_A_DAY = re.compile(r"\b(one|a|single) (muscle|body)( group| part)? ((a|each|every|per) day|daily)\b", re.I)
SINGLE = ["chest", "back", "shoulders", "arms", "legs", "glutes", "core"]  # the days that train one body part
WEEK = {"chest", "back", "shoulders", "quads", "hamstrings"}  # what a whole week must reach
# The columns a muscle sheet can have and the drawn moves that belong in each (12-27: a model had put the machine press
# under lower chest and a prone raise under side delts). A column is named only for what at least three drawn moves do.
PARTS = {
    "chest": {"Incline": ["incline-bench", "incline-dumbbell-press", "feet-up-push-up"], "Flat": ["bench-press", "dumbbell-press", "machine-chest-press", "push-up"], "Fly and dip": ["chest-fly", "pec-deck", "dip"]},
    "back": {"Lats": ["pull-up", "chin-up", "lat-pulldown"], "Upper back": ["barbell-row", "dumbbell-row", "chest-supported-row", "seated-row"], "Lower back": ["deadlift", "trap-bar-deadlift", "back-extension"]},
    "shoulders": {"Press": ["overhead-press", "dumbbell-shoulder-press", "machine-shoulder-press"], "Raise": ["lateral-raise", "cable-lateral-raise", "prone-y-raise"], "Rear delts": ["rear-delt-fly", "reverse-pec-deck", "face-pull"]},
    "arms": {"Biceps": ["biceps-curl", "hammer-curl", "cable-curl", "preacher-curl"], "Triceps": ["triceps-pushdown", "overhead-extension", "skull-crusher"], "Forearms": ["wrist-curl", "reverse-wrist-curl", "farmers-carry", "reverse-curl"]},
    "legs": {"Quads": ["squat", "front-squat", "goblet-squat", "hack-squat", "leg-press", "lunge", "bulgarian-split-squat", "leg-extension"], "Hamstrings": ["romanian-deadlift", "dumbbell-rdl", "leg-curl", "seated-leg-curl", "single-leg-hinge"],
             "Glutes": ["hip-thrust", "glute-bridge", "cable-kickback", "hip-abduction", "side-lying-hip-raise"], "Calves": ["calf-raise", "seated-calf-raise", "single-leg-calf-raise", "leg-press-calf-raise"]},
    "core": {"Crunches": ["crunch", "cable-crunch", "bicycle-crunch"], "Leg raises": ["hanging-leg-raise", "lying-leg-raise", "reverse-crunch"], "Holds": ["plank", "side-plank", "dead-bug", "pallof-press"]},
}


LONG_SKIRTS = {"velvet", "maxi"}
SKIRTS = LONG_SKIRTS | P.SHORT
STYLES = re.compile(r"\b(goth|alt|grunge|whimsigoth|dark academia|emo|punk|y2k|streetwear)\b", re.I)
OTHER_CLOTHES = re.compile(r"\b(jeans|denim|cargos?|trousers|pants|boots|shoes|sneakers|bag|jacket|coat|dress|tights|layers|layered|belts?|chokers?|necklaces?|jewell?ery|rings|cuffs?|beanie|sunglasses|backpack|mary janes|arm warmers|witch\w*)\b", re.I)


def load_kit(project: str) -> dict:
    f = P.DATA / f"{project}.json"
    if not re.fullmatch(r"[a-z]+", project) or not f.is_file():
        raise BadJob(f"no Pinterest kit for {project}")
    return {**json.loads(f.read_text()), "project": project}


def evidence(kit: dict, kind: str, search: str, model: str | None = None) -> dict:
    """The measured facts a pin rests on, as the page shows them."""
    e, s = kit["formats"][kind]["evidence"], kit["searches"][search]
    like = {"model": {k: models(kit, kind)[model][k] for k in ("id", "does", "saves", "days")}} if model else {}
    return {"kind": kind, **{k: e[k] for k in ("times", "low", "pins")}, "search": search, "saves": s["saves"], "best": s["best"], "measured": kit["measured"], **like}


def models(kit: dict, kind: str) -> dict[str, dict]:
    """The proven pins of one kind, by the short name an idea gives."""
    return {f"{kind[:1].upper()}{list(kit['formats']).index(kind) + 1}.{n + 1}": m for n, m in enumerate(kit["formats"][kind].get("models", []))}


def weak(kit: dict, text: str) -> str | None:
    return next((f"{w['measured']} had {w['times']} times the saves of others" for w in kit["weak"] if re.search(w["words"], text, re.I)), None)


def verdicts(kit: dict, marks: list[dict]) -> str:
    """What the owner kept and turned down: the kit's, then their marks on Trials, newest first."""
    yes = [m["title"] for m in marks if m["liked"]] + kit["liked"]
    no = [f"{m['title']} ({m['reason'] or 'no reason given'})" for m in marks if not m["liked"]] + [f"{r['text']} ({r['reason']})" for r in kit["rejected"]]
    return f"The owner liked:\n{bullets(yes[:20])}\n\nThe owner turned down, with the reason; propose nothing that earns the same one:\n{bullets(no[:30])}"


def ideas_prompt(kit: dict, avoid: list[str], marks: list[dict], full: list[str] = ()) -> str:
    proven = lambda k: "".join(f"\n    {n}: {m['does']}. {m['saves']:,} saves in {m['days']} days. The title keeps one of: {m['title'].replace('|', ', ').replace(' ?', ' ')}" for n, m in models(kit, k).items())  # noqa: E731
    kinds = "\n".join(f"- \"{k}\": {f['what']} {f['evidence']['times']} times the saves of other pins. Searches it answers: {', '.join(f['searches'])}{'. Proven pins:' + proven(k) if f.get('models') else ''}" for k, f in kit["formats"].items() if k not in full)
    found = "\n".join(f"- \"{q}\": a typical pin has {s['saves']:g} saves, the best {s['best']:,}. Most saved titles: {' | '.join(s['top'])}" for q, s in kit["searches"].items())
    drawings = "\nWhat the shop sells, by id. Each idea dresses one, each at most once. A hoodie answers the hoodie searches and is modelled on the proven hoodie pin; a tee does neither. The title is the Pinterest search said as a phrase, about the style of the outfit and what the garment shows; it never names the trousers, shoes or bag, and says skirt only when the proven pin wears one:\n" + "\n".join(f"- {k}: {a['product'].split('-')[-1]}. {a['shows']}" for k, a in kit["art"].items()) + "\n" if "art" in kit else ""
    pictures = f', "pictures": "for picture sums only: exactly one of these words, and the title fits what it shows: {"; ".join(f"{k} ({chr(44).join(v)})" for k, v in SUM_SETS.items())}"' if any(f["template"] == "sums" for f in kit["formats"].values()) else ""
    drawn = f"\nA pin of picture words can only show these, so its topic is one that 20 of them belong to: {', '.join(P.ICONS['things'])}\n" if any(f.get("icons") == "things" for f in kit["formats"].values()) else ""
    model = ', "model": "the short name of the proven pin it is modelled on, like ' + next(iter(models(kit, next(iter(kit["formats"])))), "") + '"' if any(f.get("models") for f in kit["formats"].values()) else ""
    return f"""You plan Pinterest pins for {kit['project']}. People reach a pin by typing a search, save the ones they will need again and tap the ones that leave them wanting more.

Who sees them:
{kit['audience']}

The kinds of pin you may use, with how each did among {kit['compared']:,} real pins of the same age, and the proven pins of that kind:
{kinds}

Rules learned from those pins. An idea that breaks one is thrown away:
{bullets([g['rule'] for g in GATES] + [f"Nothing about this: {w['measured']} had {w['times']} times the saves of others." for w in kit['weak']])}

The searches, with what people save there:
{found}
{drawings}{drawn}
What always holds here:
{bullets(kit['voice'])}

{verdicts(kit, marks)}

Already made, so never again, nor the same thing reworded:
{bullets(avoid[:60])}

What makes someone stop, save and tap:
- It answers one narrow thing a real person searches for, not a whole subject. "What each Moon sign does when it's hurt" beats "Moon signs explained".
- The reader looks for themselves in it at once: their sign, their level, their goal, the trip they are taking.
- It does for a new subject exactly what one proven pin above did for its own: the same promise, the same kind of entry. Never copy a title or make the same pin again.
- Every entry will be worth reading by itself, and someone would keep it to use again.
- The title says exactly what they get in plain words, close to what they typed, as one natural phrase: "What each Moon sign needs in love", never two halves joined by a colon. No hype.
- Every entry can keep the title's promise. A theme too narrow to fill the whole pin well is no theme.

Propose {IDEAS} ideas, strongest first, spread over the kinds and the searches. Return only a JSON array of objects:
{{"kind": "one of the kinds, exactly", "search": "one of the searches that kind answers, exactly"{model}, "title": "the heading on the picture, 2 to {HEADING_WORDS} words, never over {TITLE} characters", "subtitle": "a second line of at most 6 words that adds something, or empty", "reader": "who types this search and why they stop at this pin"{', "art": "the id of what the shop sells"' if 'art' in kit else ''}{pictures}}}"""


def idea_problem(kit: dict, idea: dict, avoid: list[str]) -> str | None:
    kind, title, sub = idea.get("kind"), str(idea.get("title") or "").strip(), str(idea.get("subtitle") or "").strip()
    if kind not in kit["formats"] or idea.get("search") not in kit["formats"][kind]["searches"]:
        return "kind or search is not one measured"
    if not 8 <= len(title) <= TITLE or len(sub) > SUBTITLE:
        return "title or second line too long"
    if len(title.split()) > HEADING_WORDS:
        return "heading over six words"
    if WORN.search(f"{title} {sub}") or EMOJI.search(f"{title} {sub}"):
        return "hype or emoji"
    if why := weak(kit, title):
        return why
    if known := models(kit, kind):
        if idea.get("model") not in known:
            return "modelled on no proven pin of its kind"
        if not re.search(known[idea["model"]]["title"], title, re.I):
            return "not about what its proven pin is about"
    if "art" in kit and idea.get("art") not in kit["art"]:
        return "the shop has no such thing"
    if "art" in kit and (why := clash(kit, idea)):
        return why
    if kit["formats"][kind]["template"] == "sums" and idea.get("pictures") not in SUM_SETS:
        return "no such pictures"
    if kit["formats"][kind]["template"] == "moves" and re.search(r"dumbbell|home|bodyweight|equipment", f"{title} {sub}", re.I):
        return "too few drawn moves for that equipment"
    if kit["formats"][kind]["template"] == "moves" and re.search(r"\b(every|all|complete|entire|library|machines?|upper|middle|mid|lower|inner|outer|front|side)\b", re.sub(r"(upper|lower) back", "", f"{title} {sub}", flags=re.I), re.I):
        return "promises moves or parts the sheet does not have"
    if kit["formats"][kind]["template"] in ("cards", "rows") and re.search(r"\b(one|a|single|two|three|four|five|\d) (\w+ )?(words?|lines?|sentences?|questions?)\b", re.sub(r"\d\d+ \w+", "", f"{title} {sub}"), re.I):
        return "promises a count of words, lines or questions that the entries do not keep"
    if kit["formats"][kind]["template"] == "cards":
        if other := next((x for x in ("sign", "house", "planet") if x not in kind and re.search(rf"\b{x}s?\b", f"{title} {sub}", re.I)), None):
            return f"promises {other}s on a sheet of {kind}"
    if kit["formats"][kind]["template"] == "moves" and re.search(r"\b(rules?|laws?|methods?|tricks?|formula)\b", f"{title} {sub}", re.I):
        return "promises a rule on a sheet of moves"
    if any(close(title, a) for a in avoid):
        return "already made"
    return None


def clash(kit: dict, idea: dict) -> str | None:
    """Why an outfit does not answer its own search: hoodie, skirt and men's searches want exactly that."""
    wears = models(kit, idea["kind"])[idea["model"]]["wears"]
    hoodie, skirt = kit["art"][idea["art"]]["product"].endswith("-hoodie"), bool(SKIRTS & set(wears["bottoms"]))
    said = f"{idea['title']} {idea.get('subtitle') or ''}"
    if hoodie != ("hoodie" in idea["search"]) or hoodie != ("hoodie" in models(kit, idea["kind"])[idea["model"]]["does"]):
        return "a hoodie goes with the hoodie searches and the proven hoodie pin, a tee with neither"
    if "skirt" in idea["search"] and not skirt or re.search(r"\bmen\b", idea["search"]) and skirt:
        return "the proven pin does not wear what the search asks for"
    if re.search(r"\bskirts?\b", said, re.I) and not skirt or OTHER_CLOTHES.search(said):
        return "names clothes the shop does not sell"
    for style, arts in kit["styles"].items():
        if style in f"{idea['search']} {said}".lower() and (idea["art"] not in arts or not LONG_SKIRTS & set(wears["bottoms"])):
            return f"{style} is a long skirt with one of: {', '.join(arts)}"
    return None


def mislabels(kit: dict, idea: dict, pin: dict) -> list[str]:
    """What the words of an outfit pin get wrong: they sell one garment, in one style."""
    title, text = str(pin.get("title") or ""), str(pin.get("description") or "")
    said, bad, garment = f"{title}. {text}", [], kit["art"][idea["art"]]["product"].split("-")[-1]
    if m := OTHER_CLOTHES.search(said):
        bad.append(f"it names \"{m[0]}\", which the shop does not sell: name only the {garment} and what it shows")
    if "skirt" in said.lower() and "skirt" not in idea["search"]:
        bad.append("it names a skirt, which neither the search nor the shop offers")
    if not re.search(rf"\b{garment}s?\b", text.split("#")[0], re.I):
        bad.append(f"the description never uses the word {garment}: say the {garment} and what it shows")
    if len({m.lower() for m in STYLES.findall(text.split("#")[0])}) > 2:
        bad.append("the description is a row of styles: keep the one the search asks for")
    for style in kit["styles"]:
        if style.replace(" ", "") in said.lower().replace(" ", "") and style not in idea["search"]:
            bad.append(f"this outfit is not {style}")
    return bad


def dress(kit: dict, idea: dict) -> dict:
    """What lies beside the garment: the pieces its proven pin wears, and first the one thing that belongs to this garment."""
    a, wears = kit["art"][idea["art"]], models(kit, idea["kind"])[idea["model"]]["wears"]
    n, rng = idea.get("nth", 0) % 2, random.Random(idea["art"])
    small = [x for x in wears["small"] if x != a["prop"]]
    small = [a["prop"], *rng.sample(small, len(small))][:9 if wears["bottoms"][n] in P.SHORT else 7]  # as many as the page has places for
    return {"top": f"{idea['art']}-{a['product'].split('-')[-1]}", "bottom": wears["bottoms"][n], "shoes": wears["shoes"][n], "bag": wears["bags"][n], "small": small}


def subject(kit: dict, idea: dict) -> str | None:
    """What a workout idea is about, as its heading says it: no two pins of a set are about the same."""
    t, said = kit["formats"][idea["kind"]]["template"], f"{idea['title']} {idea.get('subtitle') or ''}".lower()
    if t == "moves":
        return next((m for m, words in {"chest": "chest", "back": "back", "shoulders": "shoulder|delt", "arms": r"\barm|bicep|tricep", "legs": r"\bleg|glute|quad", "core": r"\bcore|\bab"}.items() if re.search(words, said)), None)
    return "push pull legs" if t == "plan" and re.search(r"push|\bppl\b", said) else None


def pick(kit: dict, ideas: list[dict]) -> list[dict]:
    """The order ideas are tried in: kinds take turns, best measured first; within a kind the writer's order, a proven
    pin or a search already used going behind the others."""
    left = {k: [i for i in ideas if i["kind"] == k] for k in sorted(kit["formats"], key=lambda k: -kit["formats"][k]["evidence"]["times"])}
    out, used = [], set()
    while any(left.values()):
        for mine in left.values():
            if mine:
                i = min(mine, key=lambda x: (x.get("model") in used) * 2 + (x["search"] in used))
                mine.remove(i)
                used |= {i["search"], i.get("model") or i["title"]}
                out.append(i)
    return out


# ------------------------------------------------------------------ one pin

def shape(kit: dict, idea: dict) -> str:
    """What the writer returns for this kind of pin."""
    f = kit["formats"][idea["kind"]]
    t = f["template"]
    if t == "cards":
        return f"""One card for each of: {', '.join(f['keys'])}. Return "labels": exactly three labels, each a few words that its answer completes, about what this title itself raises (at most 14 characters each; a sheet on what unsettles people says what sets it off, what they do then and what calms them), never Who, Where, Which or Why, and "rows": one object per card in that order, {{"key": "the name, exactly", "values": ["one answer per label, at most 26 characters"]}}. An answer is something a person does, says or lives through, like \"Being ignored\", \"Overworks\" or \"Clings too much\", never a bare idea like \"Peace\" or \"Order\"; few are a single word."""
    if t == "rows" and "keys" in f:
        return f"""Return "rows": one object for each of these, in this order: {', '.join(f['keys'])}. Each is {{"a": "the name, exactly", "b": "at most 30 characters"}}."""
    if t == "rows":
        long = (26, 30) if f.get("say") else (15, 20)
        return f"""Return "rows": {f['count'] + SPARE['rows']} objects, best first, {{"a": "the Spanish, at most {long[0]} characters, every article and accent in place", "b": "the English a native speaker would really say, at most {long[1]} characters"}}."""
    if t == "icons":
        n, long = f["count"], 48 if f["count"] <= 12 else 34
        return f"""Return "rows": {f"exactly {n} objects, the steps in the order they are done" if f.get('steps') else f"{n + SPARE['icons']} objects, best first"}, {{"icon": "one of the icon names below that pictures it, each used once", "name": "at most {20 if n <= 12 else 17} characters", "text": "at most {long} characters"}}.
{'The name is the Spanish with el or la, the text its English; the icon must show that very thing.' if f['icons'] == 'things' else 'The text says, in plain words, what a term means; for a law, a move or a step, what to do.'}
Icons: {', '.join(P.ICONS[f['icons']])}"""
    if t == "plan":
        return f"""Return "days": an array of 3 to 6 objects, one for each training day, {{"day": "Mon", "name": "one of {', '.join(TRAINS)}", "moves": [{{"move": "id", "sets": 3, "reps": "8–10"}}]}}. With 3 or 4 days give each exactly 6 moves; with 5 or 6 days exactly 5. Every move belongs to its day, the heaviest first (rear delt moves on a pull day, presses and side raises on a push day; a plank is held 20 to 60 s), and the week trains chest, back, shoulders, quads and hamstrings. If the title names equipment, use only that. Any number of days in the title must match.
Moves (id: muscle, equipment): {moves_list()}"""
    if t == "moves":
        return f"""Return "muscle": one of {', '.join(PARTS)}, and "parts": 3 of that muscle's parts, {{"part": "its name, exactly", "moves": [exactly 3 of {{"move": "id", "sets": 3, "reps": "8–10"}}, heaviest first]}}. Under each part only the moves listed for it.
Parts and their moves: {json.dumps(PARTS)}"""
    if t == "answers":
        return f"""Return "rows": {f['count'] + SPARE['answers']} objects, best first, {{"q": "the riddle, at most 60 characters", "a": "the answer, at most 20 characters"}}. Mix easy and hard; each has one answer that clicks."""
    if t == "rebus":
        return f"""Return "rows": {f['count'] + SPARE['rebus']} objects, best first, {{"how": "one way below", "a": "WORD", "b": "WORD or empty", "answer": "the phrase, at most 24 characters"}}. Each answer is a phrase or word every adult knows, and the way it is drawn says the missing part. Words have at most 9 letters. Use each way at most {SAME_WAY} times.
Ways: {'; '.join(f'"{k}": {v[0]}' for k, v in WAYS.items())}"""
    return 'Return no other field; the picture is already made.'


SAME_WAY = 3
HOLDS = {"plank", "side-plank"}  # held for seconds, not counted
SMALL = re.compile(r"\b(a|an|the|of|on|in|for|with|to|and|at|by|from|that|who|what|how|when|where|which|your|you|each|is|are)\b", re.I)
upper = lambda s: str(s).strip()[:1].upper() + str(s).strip()[1:]  # noqa: E731


PHRASES = ["Push pull legs plan for six gym days", "Moon sign traits and what each one needs"]  # how a Pinterest title reads


def strung(title: str) -> str | None:
    """What makes a Pinterest title search words in a row: a long one with no small word, or one that says a word twice."""
    words = [w.lower().rstrip("s") for w in re.findall(r"[^\W\d_]{4,}", title)]
    if twice := next((w for w in words if words.count(w) > 1), None):
        return f"it says \"{twice}\" twice"
    return "it has no joining word like for, with, of or in" if len(title.split()) > 5 and not SMALL.search(title) else None


_w = lambda s: re.sub(r"[^a-z]", "", str(s).lower())  # noqa: E731
# How a phrase can be hidden in the way its words are drawn, and what its answer must then say (letters only).
WAYS = {
    "over": ('a stands on top of b, like MIND over MATTER; the answer says a over b, a on b, or b under a', lambda a, b: rf"^{a}(over|on)(the|a)?{b}$|^{b}(under|beneath)(the|a)?{a}$"),
    "inside": ("a stands in the middle of b, like JACK inside BOX; the answer says a in b", lambda a, b: rf"^(a|the)?{a}in(the|a)?{b}$"),
    "between": ("a stands between two b, like READ between LINES; the answer says between", lambda a, b: rf"^{a}betweenthe{b}s?$"),
    "double": ("a is written twice, like VISION VISION; the answer says double or two", lambda a, b: rf"^(double|two){a}s?$"),
    "broken": ("a is cracked in two, like a HEART; the answer says broken or split", lambda a, b: rf"^(broken|split){a}s?$|^{a}(break|split)$"),
    "down": ("a runs downwards, like TOWN; the answer says down", lambda a, b: rf"^down{a}$|^{a}(ing)?down$"),
    "up": ("a runs upwards, like GROW; the answer says up", lambda a, b: rf"^up{a}$|^{a}(ing)?up$"),
    "back": ("a is written backwards, like FLASH; the answer says back", lambda a, b: rf"^back{a}$|^{a}back$"),
    "big": ("a is written very large, like DEAL; the answer says big", lambda a, b: rf"^(a)?big{a}$"),
    "small": ("a is written very small, like TALK; the answer says small", lambda a, b: rf"^small{a}$"),
    **{c: (f"a is written in {c}; the answer says {c}", lambda a, b, c=c: rf"^{c}{a}s?$") for c in P.INKS},
}


def hides(r: dict) -> bool:
    """Whether the drawing really says the answer."""
    a, b, way = _w(r.get("a")), _w(r.get("b")), WAYS.get(r.get("how"))
    two = r.get("how") in ("over", "inside", "between")
    return bool(way and 2 <= len(a) <= 9 and (2 <= len(b) <= 9 if two else True) and re.search(way[1](a, b), _w(r.get("answer"))))


def moves_list() -> str:
    return ", ".join(f"{k}: {m['muscle']}, {m['kit']}" for k, m in P.MOVES.items())


def write_prompt(kit: dict, idea: dict, marks: list[dict], last: dict | None, wrong: list[str]) -> str:
    again = f"\nYour last version:\n{json.dumps(last, ensure_ascii=False)}\n\nFix all of this and keep the rest:\n{bullets(wrong)}\n" if wrong else ""
    shows = f"\nThe picture is one outfit laid out. In the middle, the only thing the shop sells: a black {kit['art'][idea['art']]['product'].split('-')[-1]} with {kit['art'][idea['art']]['shows']}. Around it lie other clothes the shop does not sell, so the words never name them. The description is one sentence before its hashtags. Name what the {kit['art'][idea['art']]['product'].split('-')[-1]} shows in the title or the description.\n" if "art" in idea else ""
    like = models(kit, idea["kind"]).get(idea.get("model"))
    return f"""You write one Pinterest pin for {kit['project']}.

Who sees it:
{kit['audience']}

The pin: {idea['title']}{f" / {idea['subtitle']}" if idea.get('subtitle') else ''}
What it is: {kit['formats'][idea['kind']]['what']}{f"""
A real pin with {like['saves']:,} saves did this: it {'has ' if not re.match(r'(gives|shows|matches|sets|names|teaches|puts|says|tells|lists|answers)', like['does']) else ''}{like['does']}. Do the same for this pin's own subject, with entries as short, concrete and personal as that. Never copy it.""" if like else ''}
The search it answers: {idea['search']}
Why they stop: {idea.get('reader', '')}
{shows}
What always holds:
{bullets(kit['voice'])}

{verdicts(kit, marks)}

Every entry is specific, true and useful by itself. None could be swapped with another entry, none says something everybody already knows, and no two say the same thing. Short plain words, no hype, no emoji. Never go past a character limit: what is too long is thrown away.

{shape(kit, idea)}

Also return "pin", the words Pinterest shows and searches{f" (the picture shows the best {kit['formats'][idea['kind']]['count']}, so any count you give is {kit['formats'][idea['kind']]['count']})" if "count" in kit['formats'][idea['kind']] else ''}:
{RULES}
- Here the title says the search inside one phrase a person would say aloud, with a joining word such as for, with, of or in: "{PHRASES[0]}" or "{PHRASES[1]}", never "push pull legs workout plan six day split". No word twice. It stops at {PIN_TITLE} characters and never says must, essential, best, top or ultimate.
{again}
Return only one JSON object with those fields: {{"pin": {{"title": "...", "description": "..."}}, ...}}"""


def answer(text: str) -> dict:
    """The one object in a model's answer that carries the pin's words."""
    text = re.sub(r"(?s)<think>.*?</think>", "", text or "")
    at, dec = 0, json.JSONDecoder()
    while (at := text.find("{", at)) != -1:
        try:
            got, _ = dec.raw_decode(text, at)
            if isinstance(got, dict) and isinstance(got.get("pin"), dict):
                return got
        except json.JSONDecodeError:
            pass
        at += 1
    raise ValueError("no pin in the answer")


REPS = re.compile(r"^\d{1,3}(–\d{1,3})?( s)?$")


def focus(moves: list) -> str:
    """The muscles a day trains, most worked first, as many as fit beside its name."""
    out = ""
    for muscle, _ in collections.Counter(P.MOVES[m["move"]]["muscle"] for m in moves if m.get("move") in P.MOVES).most_common():
        if len(out) + len(muscle) <= 18:
            out += (", " if out else "") + muscle
    return out


def _moves(moves: list, trains: set[str], where: str) -> list[str]:
    bad = []
    ids = [m.get("move") for m in moves]
    if len(set(ids)) != len(ids):
        bad.append(f"{where}: a move appears twice")
    for m in moves:
        m["reps"] = str(m.get("reps", "")).replace("-", "–")
        if m.get("move") in HOLDS and not m["reps"].endswith("s"):
            m["reps"] += " s"
        known = P.MOVES.get(m.get("move"))
        if not known:
            bad.append(f"{where}: no move called {m.get('move')}")
        elif known["muscle"] not in trains:
            bad.append(f"{where}: {m['move']} trains {known['muscle']}, not this day")
        if m.get("move") in HOLDS and REPS.match(m["reps"]) and int(re.match(r"\d+", m["reps"])[0]) < 20:
            bad.append(f"{where}: {m['move']} is held 20 to 60 s")
        if not REPS.match(m["reps"]) or m.get("sets") not in (2, 3, 4, 5):
            bad.append(f"{where}: {m.get('move')} needs 2 to 5 sets and reps like 8–10")
    return bad


def check(kit: dict, idea: dict, got: dict) -> list[str]:
    """What code can see wrong with a written pin. Entries past the count that break a rule are simply dropped."""
    f = kit["formats"][idea["kind"]]
    t, bad = f["template"], []
    if why := problem(got["pin"]):
        bad.append(f"pin {why} breaks its rules")
    name = str(got["pin"].get("title") or "")
    if len(name) > PIN_TITLE or WORN.search(name) or weak(kit, name):
        bad.append(f"the pin's title has at most {PIN_TITLE} characters, no hype word (must, essential, best, top) and {'nothing on ' + kit['weak'][0]['measured'] if kit['weak'] else 'plain words'}")
    if t == "outfit":
        bad += mislabels(kit, idea, got["pin"])
    of = lambda name: [x for x in got[name] if isinstance(x, dict)] if isinstance(got.get(name), list) else []  # noqa: E731
    if why := strung(name):
        bad.append(f"the pin's title \"{name}\" is search words in a row, because {why}: say it as \"{PHRASES[0]}\" does")
    rows = of("rows")
    if not re.search(r"^[^#]*(#\w+\s*)+$", str(got["pin"].get("description") or "").strip()):
        bad.append("hashtags come last, each one word with no space inside, like #businessterms")
    if "count" in f and any(f["count"] < int(n) <= f["count"] + SPARE[t] for n in re.findall(r"\b\d{1,3}\b", f"{got['pin'].get('title')} {got['pin'].get('description')}")):
        bad.append(f"the picture shows {f['count']}, so that is the number the pin's title and description give")
    if t == "cards":
        labels = [str(x) for x in got.get("labels") or []]
        if len(labels) != 3 or any(len(x) > 14 for x in labels):
            bad.append("exactly three labels of at most 14 characters")
        if any("?" in x or re.match(r"(who|where|which|why|is|do|does)\b", x, re.I) for x in labels):
            bad.append("a label is a few words its answer completes, like \"When hurt\", \"What helps\" or \"They hide\": no question mark, and never Who, Where, Which or Why")
        if [r.get("key") for r in rows] != f["keys"]:
            bad.append("one card for each name, in the order given")
        most, seen = 26, set()
        said = [str(v) for r in rows for v in r.get("values") or []]
        if sum(len(v.split()) == 1 for v in said) * 4 > len(said):
            bad.append("over a quarter of the answers are one bare word: say what the person does or lives through")
        for n, label in enumerate(labels):
            told = collections.Counter(re.sub(re.escape(str(r.get("key"))), "", "".join(str(v) for v in (r.get("values") or [])[n:n + 1]), flags=re.I).lower() for r in rows)
            if told and max(told.values()) > 1:
                bad.append(f"\"{label}\" has the same answer on {max(told.values())} cards, with at most the name changed")
        for r in rows:
            vs = [str(v) for v in r.get("values") or []]
            if len(vs) != len(labels) or any(len(v) > most or not v.strip() for v in vs):
                bad.append(f"{r.get('key')}: one answer per label, at most {most} characters")
            for v in vs:
                if re.search(r"\b(it|things?|stuff)$", v, re.I):
                    bad.append(f"{r.get('key')}: \"{v}\" does not say what")
                if v.lower() in seen:
                    bad.append(f"{r.get('key')}: \"{v}\" is already on another card")
                seen.add(v.lower())
    elif t in ("rows", "icons", "answers", "rebus"):
        fixed = "keys" in f
        need = {"rows": ("a", "b"), "icons": ("icon", "name", "text"), "answers": ("q", "a"), "rebus": ("answer", "how", "a")}[t]
        long = {"rows": {"a": 99 if fixed else 28 if f.get("say") else 17, "b": 32 if fixed else 32 if f.get("say") else 22}, "icons": {"icon": 40, "name": 22, "text": 52 if f.get("count", 0) <= 12 else 38}, "answers": {"q": 64, "a": 24}, "rebus": {"answer": 26, "how": 8, "a": 12}}[t]
        keep, seen, dropped = [], set(), []
        ways = collections.Counter()
        for r in rows:
            names = [str(r.get(need[1] if t == "icons" else need[0], "")).lower(), str(r.get(need[-1] if t in ("icons", "rebus") else need[1], "")).lower()]
            if any(not str(r.get(k) or "").strip() or len(str(r[k])) > long[k] for k in need) or any(EMOJI.search(str(r[k])) for k in need):
                dropped.append(f"{names[0]}: too long or empty")
            elif f.get("say") and re.search(r"[()\d/]|\b[^\Waeiouáéíóúüy\d_]{2,}\b", r["a"], re.I):
                dropped.append(f"{names[0]}: whole Spanish words only, no brackets, figures or initials")
            elif f.get("say") and ("?" in r["b"]) != ("¿" in r["a"] and "?" in r["a"]):
                dropped.append(f"{names[0]}: a question is one in both languages, with ¿ and ?")
            elif t == "icons" and (r["icon"] not in P.ICONS[f["icons"]] or r["icon"] in seen):
                dropped.append(f"{names[0]}: icon {r['icon']} is not in the list or already used")
            elif t == "rebus" and not hides(r):
                dropped.append(f"{names[0]}: written {r['how']}, {r['a']} {r.get('b') or ''} does not say that")
            elif t == "rebus" and ways[r["how"]] == SAME_WAY:
                dropped.append(f"{names[0]}: a {SAME_WAY + 1}th phrase drawn {r['how']}")
            elif names[0] in seen or names[1] in seen:
                dropped.append(f"{names[0]}: said twice")
            else:
                keep.append(r)
                seen.update(names)
                ways[r.get("how")] += 1
                if t == "icons":
                    seen.add(r["icon"])
        for r in keep:
            r |= {k: upper(r[k]) for k in (("a",) if t == "answers" else ())}
            if t == "rebus":
                r["answer"] = upper(r["answer"].lower())
        got["rows"] = [{**r, "say": say(r["a"])} for r in keep] if f.get("say") else keep
        if fixed and [r["a"] for r in keep] != f["keys"]:
            bad += ["one row for each name, in the order given", *dropped]
        elif not fixed and len(keep) < f["count"]:
            bad += [f"only {len(keep)} good entries of the {f['count']} needed", *dropped]
    elif t == "plan":
        days = of("days")
        n = 6 if len(days) in (3, 4) else 5
        if not 3 <= len(days) <= 6 or any(not isinstance(d.get("moves"), list) or len(d["moves"]) != n for d in days):
            return [*bad, "3 or 4 days of exactly 6 moves, or 5 or 6 days of exactly 5"]
        said = re.search(r"\b([1-7])[- ]?day", f"{idea['title']} {idea.get('subtitle', '')}", re.I)
        if said and int(said[1]) != len(days):
            bad.append(f"the title says {said[1]} days and the plan has {len(days)}")
        for d in days:
            name = str(d.get("name", "")).lower()
            if name not in TRAINS or str(d.get("day", ""))[:3].title() not in [*DAYS, "Sun"]:
                bad.append(f"{d.get('day')}: a day and a name from the list")
                continue
            d["day"] = d["day"][:3].title()
            bad += _moves(d["moves"], TRAINS[name], f"{d['day']} {name}")
            bad += [f"{d['day']} {name}: {m['move']} is a {'pull' if name == 'push' else 'push'} move" for m in d["moves"] if name in ("push", "pull") and P.MOVES.get(m.get("move"), {}).get("muscle") == "shoulders" and (m["move"] in REAR) == (name == "push")]
            d["focus"] = focus(d["moves"])
        names = [str(d.get("name", "")).lower() for d in days]
        if len(days) > 4 and re.search(r"beginner|new lifter|first (week|month)|starter", f"{idea['title']} {idea.get('subtitle', '')} {got['pin'].get('title')} {got['pin'].get('description')}", re.I):
            bad.append("a beginner trains 3 or 4 days, not more")
        if ONE_A_DAY.search(f"{idea['title']}. {idea.get('subtitle', '')}. {got['pin'].get('title')}. {got['pin'].get('description')}") and (len(set(names)) < len(names) or set(names) - set(SINGLE)):
            bad.append(f"one muscle a day is promised, so every day has a different name out of {', '.join(SINGLE)}; if the heading does not promise it, take it out of the pin's words")
        missing = WEEK - {P.MOVES[m["move"]]["muscle"] for d in days for m in d["moves"] if m.get("move") in P.MOVES}
        if missing:
            bad.append(f"the week never trains {', '.join(sorted(missing))}")
        if re.search(r"dumbbell", idea["title"], re.I) and any(P.MOVES.get(m.get("move"), {}).get("kit") not in ("dumbbells", "bodyweight") for d in days for m in d["moves"]):
            bad.append("the title says dumbbells, so every move uses dumbbells or bodyweight")
    elif t == "moves":
        parts = of("parts")
        mine = PARTS.get(got.get("muscle"), {})
        if len(parts) != 3 or len({p.get("part") for p in parts} & set(mine)) != 3 or any(not isinstance(p.get("moves"), list) or len(p["moves"]) != 3 for p in parts):
            return [*bad, "a muscle from the list and exactly 3 of its parts, each with exactly 3 moves"]
        for p in parts:
            bad += _moves(p["moves"], TRAINS["full body"], p["part"])
            bad += [f"{p['part']}: {m.get('move')} is not one of its moves" for m in p["moves"] if m.get("move") not in mine[p["part"]]]
    return bad


def lines(kit: dict, idea: dict, got: dict) -> list[str]:
    """A written pin as numbered lines a reader can judge; none for a pin code already proved."""
    t = kit["formats"][idea["kind"]]["template"]
    if t == "answers":
        return [f"{r['q']} Answer: {r['a']}" for r in got["rows"]]
    if t == "cards":
        return [f"{r['key']}: " + "; ".join(f"{l}: {v}" for l, v in zip(got["labels"], r["values"])) for r in got["rows"]]
    if t == "rows":
        return [" = ".join([r["a"], r["b"]]) for r in got["rows"]]
    if t == "icons":
        return [f"{r['name']}: {r['text']} (picture: {r['icon']})" for r in got["rows"]]
    if t == "moves":
        return [f"{p['part']}: " + ", ".join(f"{P.MOVES[m['move']]['name']} {m['sets']} × {m['reps']}" for m in p["moves"]) for p in got["parts"]]
    if t == "rebus":
        return [f"{r['answer']}, drawn like this: {WAYS[r['how']][0].split(',')[0]}, a = {r['a']}{', b = ' + r['b'] if r.get('b') else ''}" for r in got["rows"]]
    if t == "plan":
        return [f"{d['day']}, {d['name']} ({d['focus']}): " + ", ".join(f"{P.MOVES[m['move']]['name']} {m['sets']} × {m['reps']}" for m in d["moves"]) for d in got["days"]]
    if t == "sums":
        return [f"Four sums made of these pictures: {', '.join(SUM_SETS[idea['pictures']])}. The answer to the last is printed upside down below."]
    return []


def edit_prompt(kit: dict, idea: dict, got: dict, said: list[str]) -> str:
    f, a = kit["formats"][idea["kind"]], kit.get("art", {}).get(idea.get("art"))
    spanish = kit["project"] == "fluenetic"
    shows = f"One outfit laid out around a black {a['product'].split('-')[-1]} printed with this: {a['shows']}. The pin sells only that and names no other clothes." if a else f["what"]
    heading = "" if a else f"\nHeading: {idea['title']}\nSecond line: {idea.get('subtitle') or ''}"
    like = models(kit, idea["kind"]).get(idea.get("model"))
    keeps = f", and it keeps one of these words: {like['title'].replace('|', ', ').replace(' ?', ' ')}" if like and not a else ""
    numbered = "\n".join(f"{i + 1}. {x}" for i, x in enumerate(said))
    judge = f"""
Then the lines. For each write what it plainly says, then whether it can be printed. It cannot when a word is misspelt or missing, when a label and its answer do not make sense read together, {'when the Spanish is not what a native would write or does not say the English beside it (No tengo llave is not "I lost my key"; postponer is not a word, posponer is), ' if spanish else ''}or when it is not the kind of thing the heading names. Never over taste.
""" if said else ""
    head = "" if a else '"title": "the heading", "subtitle": "the second line, or empty", '
    tail = ', "lines": [{"n": 1, "says": "...", "print": true, "why": "empty, or what is wrong"}]' if said else ""
    return f"""You are the copy editor of {kit['project']}'s Pinterest pins, the last to touch the words. You are a native speaker of English{' and of Spanish' if spanish else ''}.

The picture: {shows}{heading}
Pinterest title: {got['pin']['title']}
Description: {got['pin']['description']}
{'The lines on the picture:' if said else ''}
{numbered}

First the words. Return each as it should be printed, unchanged when nothing is wrong:
- They read like a person wrote them: a whole natural phrase, with its articles and joining words. "Goth outfit graphic tee with skeletons" becomes "Goth outfit with a skeleton graphic tee"; "Moon sign traits with public face private need" becomes "Moon sign traits: public face and private need".
- They are true of this picture and name what the lines really are. Terms are not skills, a seller's tactics are not ways people buy, a cat is not a zoo animal, and slang from one country says which.
- The Pinterest title keeps the search "{idea['search']}" recognisable and stops at {PIN_TITLE} characters. The description is one or two sentences, then its hashtags as they are.{'' if a else f' The heading has at most {HEADING_WORDS} words and {TITLE} characters, the second line at most {SUBTITLE} characters{keeps}.'}
- No new claim, no hype word (must, essential, best, top, ultimate), no emoji.
{judge}
Return only one JSON object: {{{head}"pin": {{"title": "...", "description": "..."}}{tail}}}"""


def edit(ask, kit: dict, idea: dict, got: dict, wrote: str, log=print) -> tuple[dict, list[str]]:
    """The idea with its heading as the copy editor left it, and the lines that cannot be printed. The Pinterest words
    are changed in place. A heading that breaks a rule is put to another editor."""
    f, said = kit["formats"][idea["kind"]], lines(kit, idea, got)

    def parse(text: str) -> dict:
        r = answer(text)
        if said and {int(x["n"]) for x in r.get("lines") or []} != set(range(1, len(said) + 1)):
            raise ValueError("not every line was read")
        if "art" not in idea:
            new = {**idea, "title": str(r.get("title") or idea["title"]).strip(), "subtitle": str(r.get("subtitle") or "").strip()}
            if why := idea_problem(kit, new, []):
                raise ValueError(f"the heading \"{new['title']} / {new['subtitle']}\": {why}")
            r["idea"] = new
        return r

    _, r = first(ask, [m for m in EDITORS if m != wrote], edit_prompt(kit, idea, got, said), parse, log, "editor")
    got["pin"] = {k: str(r["pin"].get(k) or got["pin"][k]).strip() for k in ("title", "description")}
    idea = r.get("idea", idea)
    fails = {int(x["n"]) - 1: f"{said[int(x['n']) - 1]}: {x.get('why') or 'does not read right'}" for x in r.get("lines") or [] if x.get("print") is False}
    if "count" in f and len(got["rows"]) - len(fails) >= f["count"]:
        got["rows"], fails = [x for i, x in enumerate(got["rows"]) if i not in fails], {}
    return idea, list(fails.values())


def read_prompt(kit: dict, idea: dict, said: list[str]) -> str:
    count = kit["formats"][idea["kind"]].get("count")
    spare = f"\nThe pin shows the first {count} of these that pass. The others are spares, so more entries than the title's number is never a fault." if count else ""
    return f"""You check a Pinterest pin before it goes out for {kit['project']}. Its title: {idea['title']}{f" / {idea['subtitle']}" if idea.get('subtitle') else ''}

What always holds:
{bullets(kit['voice'])}

The entries:
{chr(10).join(f'{i + 1}. {x}' for i, x in enumerate(said))}
{spare}
Read each as an expert in the subject and as the person who searched for "{idea['search']}". An entry fails when it is false or a wrong translation, when the English or the Spanish is not something a native speaker would say (a missing article counts), when it does not deliver what the title promises, when it breaks something that always holds, when it says nothing a stranger could use, or when it says the same as an earlier entry. A definition that leaves out what sets the term apart from its nearest neighbour is false: recall the exact definition of each first, then compare. On a card, read each label with its answer: the two must make sense together ("What breaks it: Needs to lead" does not) and the answer must say something definite. Every label must be something the title raises: one that is not (what a sign buys, under a title about stress) fails the entry. If the title or its second line promises a match for each (a character, a myth, a figure), every card must name one, not describe the reader. If the title names a theme, an entry that is not plainly about it fails, however good it is. A picture must show the thing named. A training day may also train the muscles that help its main one: triceps with chest, biceps with back. A move named under a part of a muscle must be one that works that part most. A phrase drawn in letters must be one that nearly everybody knows, and never crude. Do not fail an entry over taste or wording you would only prefer.
The last two lines are not entries but the sheet as a whole and the words Pinterest shows with it. The sheet fails only when most of its entries are not the thing its title names (definitions under a title about laws, moves done without a machine under a title about machines), when its title or second line has a misspelt word, names something the sheet does not show or claims to hold every one of something and it does not, or when its steps stand in an order nobody would do them in. The words fail when the title is search words strung together instead of a natural phrase, or when they promise something the sheet does not show.

Return only a JSON array, one object for every entry: {{"n": 1, "verdict": "ok" or "fails", "why": "empty, or what is wrong and the right version, in one short sentence"}}"""


def words_prompt(kit: dict, idea: dict, pin: dict) -> str:
    """An outfit is laid out by code from pictures that exist, so only its Pinterest words are read."""
    a = kit["art"][idea["art"]]
    return f"""You check the words of a Pinterest pin before it goes out for {kit['project']}. Its picture is an outfit around a black {a['product'].split('-')[-1]} printed with this: {a['shows']}. The pin sells only the {a['product'].split('-')[-1]}.

Title: {pin['title']}
Description: {pin['description']}

They fail when the English is not something a native speaker would say, when the title is search words strung together instead of a natural phrase, when they say something about the print that is not so, or when a word is misspelt. Hashtags may be plain search words. Do not fail them over taste or wording you would only prefer.

Return only a JSON array with one object: [{{"n": 1, "verdict": "ok" or "fails", "why": "empty, or what is wrong and the right version, in one short sentence"}}]"""


def solve_prompt(rows: list[dict]) -> str:
    return f"""Solve each riddle. Give the one answer you are surest of, in as few words as you can.

{chr(10).join(f'{i + 1}. {r["q"]}' for i, r in enumerate(rows))}

Return only a JSON array, one object for every riddle: {{"n": 1, "verdict": "your answer"}}"""


def reading(text: str, n: int) -> dict[int, dict]:
    got = {int(x["n"]): x for x in drafts_in(text, "verdict") if str(x.get("n", "")).isdigit()}
    if set(got) != set(range(1, n + 1)):
        raise ValueError("not every entry was read")
    return got


ARTICLE = {"a", "an", "the", "your", "it", "its"}
plain = lambda s: {w.rstrip("s") for w in re.findall(r"[a-z0-9]+", str(s).lower()) if w not in ARTICLE}  # noqa: E731


def read(ask, kit: dict, idea: dict, got: dict, wrote: str, log=print) -> list[str]:
    """What a second reader, never the pin's own writer, finds wrong. Spare entries let a failed one simply go."""
    f, fails, said = kit["formats"][idea["kind"]], {}, lines(kit, idea, got)
    if f["template"] == "outfit":
        _, seen = first(ask, [r for r in READERS if r != wrote], words_prompt(kit, idea, got["pin"]), lambda t: reading(t, 1), log, "reader")
        return [] if str(seen[1]["verdict"]).lower() == "ok" else [f"the words on Pinterest: {seen[1].get('why') or 'fail'}"]
    entries = len(said)
    shown = "" if said else f" The picture: {f['what']}"
    said += [f"The sheet as a whole, under its title: {idea['title']}{' / ' + idea['subtitle'] if idea.get('subtitle') else ''}.{shown}", f"The words on Pinterest: {got['pin']['title']}. {got['pin']['description']}"]
    if f["template"] == "answers":
        rows = got["rows"]
        _, seen = first(ask, [r for r in READERS if r != wrote], solve_prompt(rows), lambda t: reading(t, len(rows)), log, "solver")
        fails = {i: f"\"{r['q']}\": someone solving it blind said {seen[i + 1]['verdict']}, not {r['a']}" for i, r in enumerate(rows) if not plain(r["a"]) & plain(seen[i + 1]["verdict"])}
    _, seen = first(ask, [r for r in READERS if r != wrote], read_prompt(kit, idea, said), lambda t: reading(t, len(said)), log, "reader")
    fails |= {i: f"{x}: {seen[i + 1].get('why') or 'fails'}" for i, x in enumerate(said) if str(seen[i + 1]["verdict"]).lower() != "ok"}
    if "count" in f:
        got["rows"] = [r for i, r in enumerate(got["rows"]) if i not in fails]
        if len(got["rows"]) >= f["count"]:
            return [why for i, why in fails.items() if i >= entries]
    return list(fails.values())


def own(kit: dict, idea: dict, got: dict) -> list[dict]:
    """What no other pin of the set may show too: its entries, or for a workout the week's order of days or the muscle."""
    f = kit["formats"][idea["kind"]]
    if f["template"] == "plan":
        return [{"name": "a week of " + ", ".join(str(d["name"]).lower() for d in got["days"])}]
    if f["template"] == "moves":
        return [{"name": f"a sheet of {got['muscle']} moves"}]
    if f["template"] == "sums":
        return [{"name": f"sums of {idea['pictures']}"}]
    return got["rows"][:f["count"]] if "count" in f else []


class Taken:
    """What the pins already made in a job show, and those of the set before it, so that no two are half the same sheet."""

    def __init__(self, before: list[list[str]] = ()):
        self.by, self.before, self.lock = set(), [{x.lower() for x in b} for b in before], threading.Lock()

    def claim(self, rows: list[dict], final: bool) -> list[str]:
        """What must change because another pin shows it; a quarter may be shared. A final claim keeps the rest for this pin."""
        name = lambda r: next(str(r[k]) for k in ("answer", "name", "a") if r.get(k))  # noqa: E731
        with self.lock:
            again = [name(r) for r in rows if name(r).lower() in self.by]
            if len(again) * 4 > len(rows):
                return [f"these are on another pin of this set, put others in their place: {', '.join(again)}"]
            for b in self.before:
                again = [name(r) for r in rows if name(r).lower() in b]
                if len(again) * 3 > len(rows):
                    return [f"an earlier pin already shows these, put others in their place: {', '.join(again)}"]
            if final:
                self.by |= {name(r).lower() for r in rows}
            return []


# ------------------------------------------------------------------ puzzles made and solved by code

def picture_sums(rng: random.Random, theme: str) -> dict:
    """Three sums give each picture's worth one after another; the fourth mixes adding and multiplying."""
    x, y, z = rng.sample(range(2, 13), 3)
    return {"pictures": SUM_SETS[theme], "answer": x + y * z,
            "sums": [[[0, 0, 0], "+", 3 * x], [[0, 1, 1], "+", x + 2 * y], [[1, 2, 2], "+", y + 2 * z], [[0, 1, 2], ["+", "×"], None]]}


def on_sale(url: str) -> bool:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": "Mozilla/5.0"}), timeout=60) as r:
            return r.status == 200
    except OSError:
        return False


# ------------------------------------------------------------------ the job

def make_pin(ask, kit: dict, idea: dict, marks: list[dict], look: int, draw, taken: Taken, log=print) -> dict:
    """One finished pin, or why its idea was given up. `draw` sizes a page's words and names what spills."""
    f = kit["formats"][idea["kind"]]
    t, fixed = f["template"], {}
    if t == "outfit":
        fixed = {"wears": dress(kit, idea)}
        if not on_sale(f"https://www.dreadr.com/products/{kit['art'][idea['art']]['product']}"):
            raise ValueError("the shop is not selling it")
    elif t == "sums":
        fixed = picture_sums(random.Random(idea["title"]), idea["pictures"])
    got, wrong, asked = None, [], idea
    for _ in range(TRIES):
        wrote, got = first(ask, WRITERS, write_prompt(kit, asked, marks, got, wrong), answer, log, "pin")
        wrong = check(kit, asked, got) or taken.claim(own(kit, asked, got), False)
        if wrong:
            continue
        idea, wrong = edit(ask, kit, asked, got, wrote, log)
        wrong = wrong or check(kit, idea, got) or read(ask, kit, idea, got, wrote, log)
        if wrong:
            continue
        got["pin"] = {k: re.sub(r"\biq\b", "IQ", v, flags=re.I) for k, v in got["pin"].items()}
        body = {k: got[k] for k in ("rows", "labels", "days", "parts") if k in got}
        if "count" in f:
            body["rows"] = body["rows"][:f["count"]]
        pin = {"title": upper(idea["title"]), "subtitle": "" if t == "outfit" else upper(idea.get("subtitle") or ""), "columns": f.get("columns"), "icons": f.get("icons"), "steps": f.get("steps"), **body, **fixed}
        html, spills = draw(P.TEMPLATES[t](kit["project"], pin, look))
        if not spills and not (wrong := taken.claim(own(kit, idea, got), True)):
            got["pin"]["title"] = upper(got["pin"]["title"])
            return {"title": pin["title"], "subtitle": pin["subtitle"], "pin": {k: got["pin"][k].strip() for k in ("title", "description")}, "why": str(idea.get("reader") or ""),
                    "evidence": evidence(kit, idea["kind"], idea["search"], idea.get("model")), "html": html, **({"answer": str(fixed["answer"])} if "answer" in fixed else {}), **({"art": idea["art"]} if t == "outfit" else {}),
                    "shows": [idea["art"]] if t == "outfit" else [next(str(r[k]) for k in ("answer", "name", "a") if r.get(k)) for r in own(kit, idea, got)]}
        wrong = wrong or [f"too long for its box: {s}" for s in spills]
    raise ValueError("; ".join(wrong)[:400])


def make_pins(client, job: dict, log=print) -> dict:
    kit = load_kit(job["payload"]["project"])
    avoid, marks, before = list(job["payload"]["avoid"]), job["payload"]["marks"], job["payload"]["shown"]
    started = time.monotonic()

    def draw(html: str) -> tuple[str, list[str]]:  # a browser belongs to the thread that opened it
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                return P.fit(browser, html)
            finally:
                browser.close()

    def body(ask) -> dict:
        seen, arts, pins, given_up, queue, asked, looks, lent, taken = list(avoid), {x for b in before for x in b if x in kit.get("art", {})}, [], [], [], 0, 0, collections.Counter(), Taken(before)

        subjects: set[str] = set()

        def ideas(text: str) -> list[dict]:
            out = []
            for i in drafts_in(text, "title"):
                why = idea_problem(kit, i, seen)
                if not why and i.get("art") in arts:
                    why = "garment used twice"
                if not why and i.get("model") and lent[i["model"]] == TWICE:
                    why = "its proven pin has lent its shape twice"
                about = None if why else subject(kit, i)
                if about in subjects:
                    why = f"another pin of the set is about {about}"
                if why:
                    log(f"idea out ({why}): {i.get('title')}")
                    continue
                seen.append(i["title"])
                if about:
                    subjects.add(about)
                i["nth"] = lent[i.get("model")]  # the second outfit of a proven pin wears its other trousers or skirt
                lent[i.get("model")] += 1
                if "art" in kit:
                    arts.add(i["art"])
                out.append(i)
            return out

        def one(idea: dict, look: int) -> dict | None:
            try:
                return make_pin(ask, kit, idea, marks, look, draw, taken, log)
            except Exception as e:
                given_up.append({"title": idea["title"], "why": f"{type(e).__name__}: {e}"[:400]})
                lent[idea.get("model")] -= 1  # its shape and its subject are free for another idea
                subjects.discard(subject(kit, idea))
                log(f"{kit['project']}: gave up {idea['title']}: {e}")
                return None

        most = SHOWN // 2 if len(kit["formats"]) > 1 else SHOWN  # pins of one kind in a set
        while len(pins) < SHOWN and time.monotonic() - started < STOP_AT:
            kinds = collections.Counter(p["evidence"]["kind"] for p in pins)
            queue = [i for i in queue if kinds[i["kind"]] < most]
            if not queue:
                if asked == ASKED:
                    break
                asked += 1
                try:
                    queue = pick(kit, first(ask, WRITERS, ideas_prompt(kit, seen[len(avoid):] + avoid, marks, [k for k in kinds if kinds[k] >= most]), ideas, log, "ideas")[1])
                except RuntimeError as e:
                    given_up.append({"title": "more ideas", "why": str(e)[:400]})
                    break
            now = []
            for i in queue:
                if len(now) < SHOWN - len(pins) and kinds[i["kind"]] < most:
                    now.append(i)
                    kinds[i["kind"]] += 1
            queue = [i for i in queue if i not in now]
            if not now:
                continue
            with ThreadPoolExecutor(len(now)) as ex:
                pins += [p for p in ex.map(one, now, range(looks, looks + len(now))) if p]
            looks += len(now)
        if not pins:
            raise RuntimeError(f"no pin passed: {given_up[-1]['why'] if given_up else 'no ideas'}")
        return {"pins": [{"id": f"p{n + 1}", **p} for n, p in enumerate(pins)], "given_up": given_up, "rules": [*GATES, *({"rule": f"Nothing on this: {w['measured']}.", **{k: w[k] for k in ("measured", "times", "low", "high", "pins")}} for w in kit["weak"])]}

    return with_keys(client, job, list(dict.fromkeys([*WRITERS, *READERS])), body, log)
