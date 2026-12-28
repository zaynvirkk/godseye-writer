"""trial.pins: the pins GodsEye would post on Pinterest by itself, shown to the owner on Trials and booked nowhere.

What a pin may be is learned, not guessed (12-26). review/pinterest-stills-3/src/learn.py compared 1,079 real pins with
others of the same age in the same search, and wrote pins/gates.json (the rules, each with its figure) and, in each
project's kit, its kinds, its searches, the topics that did badly and the proven pins a sheet is modelled on. Dreadr's
kit comes from outfits.py beside it (12-27): 640 pins from the searches people who buy dark shirts type.
Pinterest shows nobody else's clicks, so saves stand in for them until GodsEye's own pins have visits.

No model is asked for anything. Code picks each set, lays it out and words it from facts it holds: Dreadr's outfits here,
REDLOCK's workouts in `workouts.py`, the sheets of the other four in `sheets.py`. A browser sizes the words to the page,
and `pin_marks.py` sets the finished pin against the best real ones. The heading is also the pin's title, kept short."""
from __future__ import annotations

import collections
import json
import random
import re
import urllib.request

from . import pin_pages as P
from .client import BadJob
from .pin_marks import mark
from .pin_rules import problem
from .sheets import SECOND, library, page, sheets, shows
from .workouts import slug, workouts

TRIAL_PINS = "trial.pins"
MAKE_PINS = "make.pins"  # the same set for a pins line, whose good ones GodsEye books (control/src/pinline.ts)
UPLOAD_PIN = "upload.pin"
GATES = json.loads((P.DATA / "gates.json").read_text())["gates"]
SHOWN = 6  # pins a trial shows for each project
TWICE = 2  # outfits one proven pin may lend its shape to in a set
LONG_SKIRTS = {"velvet", "maxi"}
WOMENS, MENS = {"lipstick", "choker"}, ["beanie", "studbelt", "cap"]  # left off a men's outfit, and what fills the places
SKIRTS = LONG_SKIRTS | P.SHORT
upper = lambda s: str(s).strip()[:1].upper() + str(s).strip()[1:]  # noqa: E731


def load_kit(project: str) -> dict:
    f = P.DATA / f"{project}.json"
    if not re.fullmatch(r"[a-z]+", project) or not f.is_file():
        raise BadJob(f"no Pinterest kit for {project}")
    return {**json.loads(f.read_text()), "project": project}


def models(kit: dict, kind: str) -> dict[str, dict]:
    """The proven pins of one kind, by the short name an idea gives."""
    return {f"{kind[:1].upper()}{list(kit['formats']).index(kind) + 1}.{n + 1}": m for n, m in enumerate(kit["formats"][kind].get("models", []))}


def evidence(kit: dict, kind: str, search: str, model: str) -> dict:
    """The measured facts a pin rests on, as the page shows them."""
    e, s = kit["formats"][kind]["evidence"], kit["searches"][search]
    like = {k: models(kit, kind)[model][k] for k in ("id", "does", "saves", "days")}
    return {"kind": kind, **{k: e[k] for k in ("times", "low", "pins")}, "search": search, "saves": s["saves"], "best": s["best"], "measured": kit["measured"], "model": like}


def outfits(kit: dict, avoid: list[str], worn: set[str], rng: random.Random) -> list[dict]:
    """A set of outfits, all of it chosen by code: garments the last set did not wear, each search and garment once, each
    proven pin twice at most, and only pieces that answer the search."""
    kind = next(iter(kit["formats"]))
    every = [{"kind": kind, "search": q, "model": m, "art": a, "title": upper(s["title"].format(kit["art"][a]["name"]))} for q, s in kit["searches"].items() for m in models(kit, kind) for a in kit["art"] if a not in worn]
    every = [i for i in every if not clash(kit, i) and i["title"] not in avoid]
    rng.shuffle(every)
    out, lent = [], collections.Counter()
    while len(out) < SHOWN and (left := [i for i in every if lent[i["model"]] < TWICE and not {i["art"], i["search"]} & {x[k] for x in out for k in ("art", "search")}]):
        i = min(left, key=lambda i: (lent[i["model"]], sum(j["search"] == i["search"] for j in left)))  # the search with the fewest garments goes first
        out.append({**i, "nth": lent[i["model"]]})
        lent[i["model"]] += 1
    return out


def clash(kit: dict, idea: dict) -> str | None:
    """Why an outfit does not answer its own search: hoodie, skirt, skeleton and men's searches want exactly that."""
    wears, a, q = models(kit, idea["kind"])[idea["model"]]["wears"], kit["art"][idea["art"]], idea["search"]
    hoodie, skirt = a["product"].endswith("-hoodie"), bool(SKIRTS & set(wears["bottoms"]))
    if hoodie != ("hoodie" in q) or hoodie != ("hoodie" in models(kit, idea["kind"])[idea["model"]]["does"]):
        return "a hoodie goes with the hoodie searches and the proven hoodie pin, a tee with neither"
    if "skeleton" in q and "skeleton" not in a["name"]:
        return "the garment shows no skeleton"
    if "skirt" in q and not skirt or re.search(r"\bmen\b", q) and skirt:
        return "the proven pin does not wear what the search asks for"
    for style, arts in kit["styles"].items():
        if style in q and (idea["art"] not in arts or not LONG_SKIRTS & set(wears["bottoms"])):
            return f"{style} is a long skirt with one of: {', '.join(arts)}"
    return None


def dress(kit: dict, idea: dict) -> dict:
    """What lies beside the garment: the pieces its proven pin wears, and first the one thing that belongs to this garment."""
    a, wears = kit["art"][idea["art"]], models(kit, idea["kind"])[idea["model"]]["wears"]
    n, rng = idea.get("nth", 0) % 2, random.Random(idea["art"])
    small = [x for x in wears["small"] if x != a["prop"]]
    small = [a["prop"], *rng.sample(small, len(small))]
    if men := bool(re.search(r"\bmen\b", idea["search"])):
        small = [x for x in dict.fromkeys([*small, *MENS]) if x not in WOMENS]
    small = small[:9 if wears["bottoms"][n] in P.SHORT else 7]  # as many as the page has places for
    return {"top": f"{idea['art']}-{a['product'].split('-')[-1]}", "bottom": wears["bottoms"][n], "shoes": wears["shoes"][n], "bag": "backpack" if men else wears["bags"][n], "small": small}


def on_sale(url: str) -> bool:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": "Mozilla/5.0"}), timeout=60) as r:
            return r.status == 200
    except OSError:
        return False


def marked(kit: dict, lines: int, url: str, pin: dict) -> dict:
    return {**pin, "link": url, "mark": mark(kit, pin, lines, url)}


def code_pin(kit: dict, idea: dict, pin: dict, page: str, draw, url: str, wants: str, **more) -> dict:
    """A pin no model was asked about: its picture is made of pieces that exist and its words are facts code knows."""
    if why := problem(pin):
        raise ValueError(f"pin {why} breaks its rules")
    html, spills, lines = draw(page)
    if spills:
        raise ValueError(f"too long for its box: {'; '.join(spills)}")
    return marked(kit, lines, url, {"title": idea["title"], "subtitle": idea.get("subtitle", ""), "pin": pin, "why": f"Someone who searches “{idea['search']}” and wants {wants}", "evidence": evidence(kit, idea["kind"], idea["search"], idea["model"]), "html": html, **more})


def make_outfit(kit: dict, idea: dict, look: int, draw) -> dict:
    a, q = kit["art"][idea["art"]], kit["searches"][idea["search"]]
    if not on_sale(url := f"{kit['page']}products/{a['product']}"):
        raise ValueError("the shop is not selling it")
    pin = {"title": idea["title"], "description": f"{q['says']} {a['print']} {q['tags']}"}
    return code_pin(kit, idea, pin, P.outfit(kit["project"], {"wears": dress(kit, idea)}, look), draw, url, "a whole outfit to copy", art=idea["art"], shows=[idea["art"]])


def make_workout(kit: dict, w: dict, look: int, draw) -> dict:
    idea = {**w, "model": list(models(kit, w["kind"]))[w["nth"]], "subtitle": "Every move, with sets and reps"}
    page = P.TEMPLATES[kit["formats"][w["kind"]]["template"]](kit["project"], idea, look)
    return code_pin(kit, idea, {"title": w["title"], "description": f"{w['says']} {w['tags']}"}, page, draw, f"{kit['page']}workouts/{slug(w['title'])}", "a sheet to take to the gym", shows=[w["title"]])


def opens(kit: dict, search: str) -> str:
    """The page that gives a person their own answer to what they searched: the first whose words are in the search."""
    return next((url for words, url in kit.get("pages", {}).items() if words in search), kit["page"])


def make_sheet(kit: dict, s: dict, look: int, draw) -> dict:
    idea = {**s, "model": list(models(kit, s["kind"]))[s["nth"]], "subtitle": SECOND.get(s["kind"], "")}
    html, answer = page(kit, s, random.Random(f"{s['title']}{look}"), look)
    return code_pin(kit, idea, {"title": s["title"], "description": s["says"]}, html, draw, opens(kit, s["search"]), "a sheet to keep", shows=shows(kit, s), **answer)


def finished(kit: dict, s: dict, browser) -> str | None:
    """Why a new sheet can't be a pin GodsEye would post; None when it can."""
    try:
        m = make_sheet(kit, s, 0, lambda html: P.fit(browser, html))["mark"]
    except ValueError as e:
        return str(e)
    return None if m["post"] else f"{m['saves']} {m['page']}"


def make_pins(client, job: dict, log=print) -> dict:
    from playwright.sync_api import sync_playwright

    kit = load_kit(project := job["payload"]["project"])
    avoid, last, rng = list(job["payload"]["avoid"]), {x for b in job["payload"]["shown"] for x in b}, random.Random(job["id"])
    if "art" in kit:
        ideas, make = outfits(kit, avoid, last, rng), make_outfit
    elif project == "redlock":
        ideas, make = workouts(last, rng, SHOWN), make_workout
    else:
        ideas, make = sheets(kit, avoid, last, rng, SHOWN, job["payload"]["more"]), make_sheet
    pins, given_up = [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for look, idea in enumerate(ideas):
                try:
                    pins.append({"id": f"p{len(pins) + 1}", **make(kit, idea, look, lambda html: P.fit(browser, html))})
                except Exception as e:
                    given_up.append({"title": idea["title"], "why": f"{type(e).__name__}: {e}"[:400]})
                    log(f"{project}: gave up {idea['title']}: {e}")
        finally:
            browser.close()
    if not pins:
        raise RuntimeError(f"no pin passed: {given_up[-1]['why'] if given_up else 'no ideas'}")
    weak = [{"rule": f"Nothing on this: {w['measured']}.", **{k: w[k] for k in ("measured", "times", "low", "high", "pins")}} for w in kit["weak"]]
    unseen = None if "art" in kit or project == "redlock" else len({s["title"] for s in library(kit, job["payload"]["more"])} - set(avoid))
    return {"pins": pins, "given_up": given_up, "rules": [*GATES, *weak], "unseen": unseen}


def upload_pin(client, job: dict) -> dict:
    """A booked pin's page as its picture, sent to the post waiting for it."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            picture = P.picture(browser, job["payload"]["html"])
        finally:
            browser.close()
    to = client.upload_target(job, job["payload"]["publication_id"], len(picture), "image/png")
    if not to.get("ok"):
        raise RuntimeError(f"no upload target: {to.get('error')}")
    with urllib.request.urlopen(urllib.request.Request(to["upload_url"], data=picture, method=to["method"], headers=to["headers"]), timeout=300) as r:
        r.read()
    return {"publication_id": job["payload"]["publication_id"]}
