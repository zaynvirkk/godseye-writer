"""Wayfindr's "one hard puzzle" Threads posts, built in code: number and letter series of the kinds high-ceiling IQ tests
ask, each proven hard before it is posted.

12-30: in trials 21 and 22 the writers pitched 52 puzzles and none was kept. They wrote the textbook series a sharp
adult solves at a glance (gaps +1, +2, +3; n² + 1), and the fact-checker called two right answers false
(5, 8, 13, 20, 29, then 40). So the puzzle comes from a rule here, and its answer is the rule's next term. A series is
posted only when no naive rule (one gap, one ratio, gaps growing by one ratio, one second or third gap, adding the two
before, two gaps in turn) rebuilds what is shown, so the first answer most people give is wrong. Every build draws its
own numbers, so no two are alike.
"""
import random
from html import escape

from . import pin_pages as P

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
SHOWN = (5, 8)  # the fewest and most terms a post shows
TOP = 2000  # no shown number or answer above this: the reader works it out in their head


def _gaps(t: list[int]) -> list[int]:
    return [b - a for a, b in zip(t, t[1:])]


def naive(t: list[int]) -> str | None:
    """The first rule a reader tries that rebuilds every shown term, or None (the series is hard)."""
    g = _gaps(t)
    if len(set(g)) == 1:
        return "one gap"
    if 0 not in t[:-1] and all(b * t[0] == a * t[1] for a, b in zip(t, t[1:])):
        return "one ratio"
    if len(set(_gaps(g))) == 1:
        return "one second gap"
    if 0 not in g and g[0] * g[1] > 0 and all(y * g[0] == x * g[1] for x, y in zip(g, g[1:])):
        return "the gaps multiply by one ratio"  # doubling gaps, double and take one; gaps that flip sign stay hard
    if len(set(_gaps(_gaps(g)))) == 1:
        return "one third gap"
    if all(t[i] == t[i - 1] + t[i - 2] for i in range(2, len(t))):
        return "adds the two before"
    if len(set(g[::2])) == 1 and len(set(g[1::2])) == 1:
        return "two gaps in turn"
    return None


# Each family draws its own numbers and returns the terms (one more than shown, the last the answer) and the rule in
# words. The kinds are the ones published high-ceiling tests use: series woven together, gaps that double and flip,
# a number that adds its own digits, products of the two before, squares with an alternating step, a number added to
# itself backwards, neighbouring primes multiplied, gaps whose own gaps grow, and two operations taking turns.
PRIMES = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61]


def woven(r: random.Random, n: int):
    a, up, b, down = r.randint(1, 9), r.randint(1, 3), r.randint(25, 60), r.randint(2, 7)
    first = [a]
    for k in range(n):
        first.append(first[-1] + up + 2 * k)
    t = [first[i // 2] if i % 2 == 0 else b - down * (i // 2) for i in range(n + 1)]
    return t, (f"two series take turns: the odd places add {up}, {up + 2}, {up + 4} and so on; the even places fall by {down}")


def flips(r: random.Random, n: int):
    s, g = r.randint(10, 40), r.choice([2, 3])
    t = [s]
    for k in range(n):
        t.append(t[-1] + g * (-2) ** k)
    return t, f"the gaps are {g}, {-2 * g}, {4 * g}, {-8 * g}: each gap doubles and flips its sign"


def digits(r: random.Random, n: int):
    t = [r.randint(100, 199)]
    while len(t) < n + 1:
        t.append(t[-1] + sum(map(int, str(t[-1]))))
    return t, "each number adds its own digits to itself"


def products(r: random.Random, n: int):
    a, b, c = r.randint(1, 3), r.randint(2, 4), r.choice([1, 2])
    t = [a, b]
    while len(t) < n + 1:
        t.append(t[-2] * t[-1] + c)
    return t, f"multiply the two numbers before and add {c}"


def squares(r: random.Random, n: int):
    k0, c = r.randint(3, 7), r.choice([2, 3, 4])
    t = [(k0 + i) ** 2 + (c if i % 2 == 0 else -c) for i in range(n + 1)]
    return t, f"square numbers from {k0}², adding {c} and taking away {c} in turn"


def mirrored(r: random.Random, n: int):
    s = r.choice([v for v in range(13, 98) if v % 11 and v % 10 and sum(map(int, str(v))) not in (3, 6, 12)])
    t = [s]
    while len(t) < n + 1:
        t.append(t[-1] + int(str(t[-1])[::-1]))
    return t, "each number adds itself written backwards"


def primes(r: random.Random, n: int):
    i = r.randint(5, 7)
    t = [PRIMES[i + k] * PRIMES[i + k + 1] for k in range(n + 1)]
    return t, "each number is two neighbouring primes multiplied"


def growing(r: random.Random, n: int):
    s, g, m = r.randint(1, 9), r.randint(1, 4), r.choice([2, 3])
    t, step, inc = [s], g, 1
    for _ in range(n):
        t.append(t[-1] + step)
        step, inc = step + inc, inc * m
    return t, f"the gaps grow by 1, {m}, {m * m} and so on: the gaps between the gaps multiply by {m}"


def turns(r: random.Random, n: int):
    s, x, p = r.randint(2, 6), r.choice([2, 3]), r.randint(2, 9)
    t = [s]
    for k in range(n):
        t.append(t[-1] * x if k % 2 == 0 else t[-1] + p)
    return t, f"multiply by {x}, then add {p}, in turn"


NUMBER = [woven, flips, digits, products, squares, mirrored, primes, growing, turns]


def letters(r: random.Random, n: int):
    """Two letter series woven together, one walking forward and one back, every letter in the alphabet."""
    a, up, b, down = r.randint(1, 4), r.choice([3, 4, 5]), r.randint(22, 26), r.choice([2, 3])
    t = [a + up * (i // 2) if i % 2 == 0 else b - down * (i // 2) for i in range(n + 1)]
    return t, f"two series take turns: the odd places step forward {up} letters, the even places step back {down}"


def card(kind: str, terms: list[str], look: int) -> str:
    """The series drawn as the post's picture, each term on its own tile and the gap on the last (12-30: on Threads the
    puzzle posts that travel are pictures under a short question, 1-2K replies each; the one series posted as words had
    1 like)."""
    big = {1: 168, 2: 156, 3: 124, 4: 98}.get(max(map(len, terms)), 80)
    css = (f"main{{grid-template-columns:repeat(3,1fr);grid-auto-rows:1fr;gap:26px;padding:34px 8px 40px}}"
           f"b{{display:grid;place-items:center;border:7px solid var(--ink);border-radius:34px;font:900 {big}px/1 Onest;letter-spacing:-.04em;"
           f"font-variant-numeric:tabular-nums}}b:last-child{{background:var(--c);border-color:var(--c);color:#fff}}")
    tiles = "".join(f"<b>{escape(t)}</b>" for t in [*terms, "?"])
    return P._page("wayfindr", look, css, f"<header><h1>What comes next?</h1><p>{escape(kind)}</p></header><main>{tiles}</main>")


def build(r: random.Random, many: int) -> list[dict]:
    """`many` posts, each a series no naive rule rebuilds, with its answer and the rule (never posted)."""
    out: list[dict] = []
    for _ in range(many * 40):
        if len(out) == many:
            break
        word = r.random() < 0.15
        f = letters if word else r.choice(NUMBER)
        n = r.randint(*SHOWN) if f is not woven and f is not letters else r.choice([7, 8])
        t, rule = f(r, n)
        shown, answer = t[:-1], t[-1]
        if naive(shown) or max(map(abs, t)) > TOP or (word and not all(1 <= v <= 26 for v in t)):
            continue
        say = (lambda v: LETTERS[v - 1]) if word else str
        line = ", ".join(map(say, shown))
        if any(line in c["observation"] for c in out):
            continue
        kind = f"{'Letter' if word else 'Number'} series"
        out.append({"observation": f"{kind}.\n{line}, ?\nWhat comes next?", "answer": f"{say(answer)}: {rule}.", "built": True,
                    "html": card(kind, [say(v) for v in shown], r.randrange(3))})
    return out
