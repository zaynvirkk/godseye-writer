"""REDLOCK's pins: training weeks and muscle sheets put together by code from the moves REDLOCK draws.

Models wrote these until 12-28. Given the rules they still planned 8-second planks, called rows "side by side" and had most
sheets refused, so four trials gave 2 to 5 usable pins. A sound week has a known shape: each day is a line of slots, the
heaviest first, and any move in a slot does that slot's job. What changes from pin to pin is the split and the moves."""
from __future__ import annotations

import random
import re

from . import pin_pages as P

BENCH, INCLINE, DIP = ("bench-press", "dumbbell-press", "machine-chest-press"), ("incline-bench", "incline-dumbbell-press"), ("dip", "chest-fly", "pec-deck")
PRESS, SIDE, REAR = ("overhead-press", "dumbbell-shoulder-press", "machine-shoulder-press"), ("lateral-raise", "cable-lateral-raise"), ("rear-delt-fly", "reverse-pec-deck", "face-pull")
ROW, SEATED, PULL = ("barbell-row", "dumbbell-row"), ("seated-row", "chest-supported-row"), ("pull-up", "chin-up", "lat-pulldown")
CURL, HAMMER, TRICEPS = ("biceps-curl", "cable-curl", "preacher-curl"), ("hammer-curl", "reverse-curl"), ("triceps-pushdown", "overhead-extension", "skull-crusher")
SQUAT, HINGE, GLUTE = ("squat", "front-squat", "hack-squat", "leg-press"), ("romanian-deadlift", "dumbbell-rdl"), ("hip-thrust", "glute-bridge")
QUAD, HAM, CALF = ("leg-extension", "lunge", "bulgarian-split-squat"), ("leg-curl", "seated-leg-curl"), ("calf-raise", "seated-calf-raise", "leg-press-calf-raise")
CORE = ("plank", "hanging-leg-raise", "cable-crunch")
# The slots of a day; a week of 5 or 6 days shows the first five, a shorter one all six.
DAY = {
    "push": [BENCH, PRESS, INCLINE, SIDE, TRICEPS, DIP],
    "pull": [ROW, PULL, SEATED, REAR, CURL, HAMMER],
    "legs": [SQUAT, HINGE, QUAD, HAM, CALF, GLUTE],
    "lower": [SQUAT, HINGE, QUAD, HAM, CALF, CORE],
    "upper": [BENCH, ROW, PRESS, PULL, TRICEPS, CURL],
    "full body": [SQUAT, BENCH, ROW, HINGE, PRESS, CORE],
    "chest": [BENCH, INCLINE, ("dip",), ("chest-fly", "pec-deck"), ("push-up", "feet-up-push-up")],
    "back": [("deadlift", "trap-bar-deadlift"), PULL, ROW, SEATED, ("back-extension",)],
    "shoulders": [PRESS, SIDE, ("rear-delt-fly", "reverse-pec-deck"), ("face-pull",), ("shrug",)],
    "arms": [("preacher-curl", "cable-curl"), ("skull-crusher", "triceps-pushdown"), HAMMER, ("overhead-extension",), ("wrist-curl", "reverse-wrist-curl")],
    "dumbbells": [("goblet-squat", "bulgarian-split-squat", "lunge"), ("dumbbell-press", "incline-dumbbell-press"), ("dumbbell-row", "chest-supported-row"), ("dumbbell-rdl",), ("dumbbell-shoulder-press", "lateral-raise"), ("hammer-curl", "biceps-curl", "overhead-extension")],
}
SAID = {"dumbbells": "full body", "shoulders": "delts"}  # a day's name on the page, where the slot name is untrue or too wide
# Heading, the search it answers, the proven pin it is shaped like, its days, what the description says and its hashtags.
WEEKS = [
    ("6-Day Push Pull Legs Workout", "push pull legs workout", 1, ["Mon push", "Tue pull", "Wed legs", "Thu push", "Fri pull", "Sat legs"], "A six-day push pull legs workout that trains every muscle twice a week.", "#pushpulllegs #pplworkout #workoutsplit #gymworkout"),
    ("3-Day Push Pull Legs Workout", "push pull legs workout", 1, ["Mon push", "Wed pull", "Fri legs"], "A three-day push pull legs workout with a rest day after each session.", "#pushpulllegs #pplworkout #3dayworkout #gymworkout"),
    ("4-Day Upper Lower Workout Split", "workout split", 3, ["Mon upper", "Tue lower", "Thu upper", "Fri lower"], "A four-day upper lower workout split with three rest days.", "#upperlowersplit #workoutsplit #4dayworkout #gymworkout"),
    ("5-Day Body Part Workout Split", "workout split", 0, ["Mon chest", "Tue back", "Wed legs", "Thu shoulders", "Fri arms"], "A five-day workout split with one body part a day and the weekend off.", "#workoutsplit #brosplit #5dayworkout #gymworkout"),
    ("3-Day Full Body Gym Workout Plan", "gym workout plan", 2, ["Mon full body", "Wed full body", "Fri full body"], "A three-day full body gym workout plan with a rest day after each session.", "#fullbodyworkout #gymworkoutplan #3dayworkout #beginnerworkout"),
    ("3-Day Dumbbell Workout Plan", "dumbbell workout plan", 4, ["Mon dumbbells", "Wed dumbbells", "Fri dumbbells"], "A three-day full body workout plan that needs only dumbbells and a bench.", "#dumbbellworkout #dumbbellworkoutplan #fullbodyworkout #workoutplan"),
]
# The columns of a muscle sheet and the drawn moves that belong in each (12-27: a model had put the machine press under
# lower chest and a prone raise under side delts). A column is named only for what at least three drawn moves do.
PARTS = {
    "chest": {"Incline": ["incline-bench", "incline-dumbbell-press", "feet-up-push-up"], "Flat": ["bench-press", "dumbbell-press", "machine-chest-press", "push-up"], "Fly and dip": ["chest-fly", "pec-deck", "dip"]},
    "back": {"Lats": ["pull-up", "chin-up", "lat-pulldown"], "Upper back": ["barbell-row", "dumbbell-row", "chest-supported-row", "seated-row"], "Lower back": ["deadlift", "trap-bar-deadlift", "back-extension"]},
    "shoulder": {"Press": ["overhead-press", "dumbbell-shoulder-press", "machine-shoulder-press"], "Raise": ["lateral-raise", "cable-lateral-raise", "prone-y-raise"], "Rear delts": ["rear-delt-fly", "reverse-pec-deck", "face-pull"]},
    "arm": {"Biceps": ["biceps-curl", "hammer-curl", "cable-curl", "preacher-curl"], "Triceps": ["triceps-pushdown", "overhead-extension", "skull-crusher"], "Forearms": ["wrist-curl", "reverse-wrist-curl", "reverse-curl"]},
    "leg": {"Quads": ["squat", "front-squat", "hack-squat", "leg-press", "lunge", "bulgarian-split-squat", "leg-extension"], "Hamstrings": ["romanian-deadlift", "dumbbell-rdl", "leg-curl", "seated-leg-curl"], "Calves": ["calf-raise", "seated-calf-raise", "single-leg-calf-raise", "leg-press-calf-raise"]},
    "core": {"Crunches": ["crunch", "cable-crunch", "bicycle-crunch"], "Leg raises": ["hanging-leg-raise", "lying-leg-raise", "reverse-crunch"], "Holds": ["plank", "side-plank", "dead-bug", "pallof-press"]},
}
SEARCH = {"chest": "chest workout gym", "back": "back workout gym", "shoulder": "shoulder workout"}  # the others answer the search for a gym plan
HEAVY = {"bench-press", "squat", "front-squat", "overhead-press", "barbell-row", "incline-bench", "leg-press", "hack-squat", "romanian-deadlift", "hip-thrust"}
LIGHT = {"lateral-raise", "cable-lateral-raise", "rear-delt-fly", "reverse-pec-deck", "face-pull", "prone-y-raise", "wrist-curl", "reverse-wrist-curl", "leg-extension", "shrug", "push-up", "feet-up-push-up", "back-extension"}


def slug(title: str) -> str:
    """A workout's page on redlock.club/workouts, made by scripts/redlock-workouts.py, where its pin's link opens."""
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def sheet_title(muscle: str) -> str:
    return f"{muscle.capitalize()} Workout for the Gym"


def dose(move: str) -> dict:
    """The sets and reps of a move: heavy barbell lifts low, raises and small muscles high, planks by the clock."""
    if move in ("plank", "side-plank"):
        reps = "30–45 s"
    elif move in ("deadlift", "trap-bar-deadlift"):
        reps = "4–6"
    elif move in HEAVY:
        reps = "6–8"
    elif move in LIGHT or P.MOVES[move]["muscle"] in ("calves", "core"):
        reps = "12–15"
    else:
        reps = "8–10" if P.MOVES[move]["muscle"] in ("chest", "back", "shoulders", "quads", "hamstrings", "glutes") else "10–12"
    return {"move": move, "sets": 3, "reps": reps}


def focus(moves: list[dict]) -> str:
    """The muscles a day trains, in the order it trains them, as many as fit beside its name."""
    out = ""
    for muscle in dict.fromkeys(P.MOVES[m["move"]]["muscle"] for m in moves):
        more = f"{out}, {muscle}" if out else muscle
        out = more if len(more) <= 18 else out
    return out


def week(days: list[str], rng: random.Random) -> list[dict]:
    """The days of a plan. A day that comes back takes other moves wherever its slots have them."""
    out, used = [], set()
    for d in days:
        day, name = d.split(" ", 1)
        moves = []
        for slot in DAY[name][:6 if len(days) <= 4 else 5]:
            fresh = [m for m in slot if m not in used] or [m for m in slot if m not in {x["move"] for x in moves}]
            moves.append(dose(rng.choice(fresh)))
            used.add(moves[-1]["move"])
        trains = focus(moves)
        out.append({"day": day, "name": SAID.get(name, name), "focus": "" if trains == name else trains, "moves": moves})
    return out


def sheet(muscle: str, rng: random.Random) -> list[dict]:
    """Three columns of three moves, the heavier ones first."""
    of = lambda part, moves: sorted(rng.sample(moves, 3), key=lambda m: (m not in HEAVY, m in LIGHT, moves.index(m)))  # noqa: E731
    return [{"part": part, "moves": [dose(m) for m in of(part, moves)]} for part, moves in PARTS[muscle].items()]


def workouts(before: set[str], rng: random.Random, many: int) -> list[dict]:
    """A set of pins, half weeks and half muscles, those the last set did not show first."""
    weeks = [{"title": t, "search": q, "kind": "weekly plan", "nth": n, "days": week(d, rng), "says": f"{says} Every move is drawn, with its sets and reps.", "tags": tags} for t, q, n, d, says, tags in WEEKS]
    sheets = [{"title": sheet_title(m), "search": SEARCH.get(m, "gym workout plan"), "kind": "one muscle", "nth": 0, "parts": sheet(m, rng),
               "says": f"{'An' if m == 'arm' else 'A'} {m} workout for the gym: nine moves in three groups, {', '.join(x.lower() for x in list(p)[:2])}, and {list(p)[2].lower()}. Every move is drawn, with its sets and reps.", "tags": f"#{m}workout #{m}day #gymworkout #workoutplan"} for m, p in PARTS.items()]
    out = []
    for kind in (weeks, sheets):
        rng.shuffle(kind)
        out.append(sorted(kind, key=lambda x: x["title"] in before)[:many // 2])
    return [x for pair in zip(*out) for x in pair]
