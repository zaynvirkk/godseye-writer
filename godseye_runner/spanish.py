"""How to say Spanish, written for an English speaker: DON-deh es-TAH el BAH-nyoh.

Spanish is said the way it is spelled, so code writes this and every pin says a word the same way (12-27: a model had
written "TYE-nen" for tiene, and a different spelling system on each pin). Latin American sounds; the stressed part is
in capitals."""
from __future__ import annotations

import re

ACCENT = dict(zip("áéíóú", "aeiou"))
STRONG, WEAK = set("aeoáéóíú"), set("iuü")
OPEN = {"a": "ah", "e": "eh", "i": "ee", "o": "oh", "u": "oo"}
CLOSED = {"a": "a", "e": "e", "i": "ee", "o": "o", "u": "oo"}
PAIRS = {"ai": "eye", "ei": "ay", "oi": "oy", "au": "ow", "eu": "eh-oo", "ou": "oh"}
JOINED = {a + b for a in ("p", "b", "f", "g", "k", "t", "d") for b in "rl"} - {"tl", "dl"}
LIGHT = set("el la los las un de del al en a y o e u te me se lo le les nos mi tu su mis tus sus con por que si es".split())
SOUND = {"v": "b", "z": "s", "j": "h", "ñ": "ny"}


def _sounds(w: str) -> list[tuple[str, bool]]:
    """The word as consonants (sound, False) and vowel groups (letters, True)."""
    out, i = [], 0
    while i < len(w):
        c, rest = w[i], w[i + 1:]
        soft = bool(rest) and rest[0] in "eiéí"
        if c in STRONG | WEAK or c == "y" and not rest:
            j = i + 1
            while j < len(w) and (w[j] in STRONG | WEAK or w[j] == "y" and j == len(w) - 1):
                j += 1
            out += [(g, True) for g in _groups(w[i:j].replace("y", "i"))]
            i = j
            continue
        two = w[i:i + 2]
        if two == "ch" or two == "rr":
            out.append((two, False))
            i += 2
        elif two == "ll":
            out.append(("y", False))
            i += 2
        elif two == "qu" or two == "gu" and w[i + 2:i + 3] in tuple("eiéí"):
            out.append(("k" if c == "q" else "g", False))
            i += 2
        else:
            if c == "x":
                out += [("h", False)] if w.startswith(("méx", "mex")) else [("k", False), ("s", False)]
            elif c == "c":
                out.append(("s" if soft else "k", False))
            elif c == "g":
                out.append(("h" if soft else "g", False))
            elif c != "h":
                out.append((SOUND.get(c, c), False))
            i += 1
    return out


def _groups(v: str) -> list[str]:
    """Vowels in a row, cut where a new syllable starts: a weak one leans on its neighbour, two strong ones part."""
    out = [v[0]]
    for c in v[1:]:
        if c in STRONG and out[-1][-1] in STRONG or len(out[-1]) > 1 and out[-1][-1] in WEAK and out[-1][-2] in STRONG:
            out.append(c)
        elif c in "íú" or out[-1][-1] in "íú":
            out.append(c)
        else:
            out[-1] += c
    return out


def _vowels(g: str, closed: bool) -> str:
    g = "".join(ACCENT.get(c, c) for c in g).replace("ü", "u")
    glide = ""
    if len(g) > 1 and g[0] in "iu":
        glide, g = {"i": "y", "u": "w"}[g[0]], g[1:]
    return glide + (PAIRS.get(g) or (CLOSED if closed else OPEN).get(g, g))


def word(w: str) -> str:
    parts = _sounds(w)
    at = [i for i, (_, v) in enumerate(parts) if v]
    if not at:
        return w
    starts = [0]
    for a, b in zip(at, at[1:]):
        between = [s for s, _ in parts[a + 1:b]]
        n = len(between)
        starts.append(b - (0 if not n else 2 if n > 1 and "".join(between[-2:]) in JOINED else 1))
    out = []
    for n, s in enumerate(starts):
        mine = parts[s:starts[n + 1] if n + 1 < len(starts) else len(parts)]
        out.append("".join(_vowels(x, i + 1 < len(mine)) if v else x for i, (x, v) in enumerate(mine)))
    marked = next((n for n, i in enumerate(at) if any(c in ACCENT for c in parts[i][0])), None)
    loud = marked if marked is not None else max(len(at) - 2, 0) if w[-1] in "aeiouns" else len(at) - 1
    if len(at) > 1 or w not in LIGHT:
        out[loud] = out[loud].upper()
    return "-".join(out)


def say(text: str) -> str:
    return " ".join(word(w) for w in re.findall(r"[a-záéíóúüñ]+", text.lower()))
