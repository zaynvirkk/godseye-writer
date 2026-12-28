"""A pin as a page: 1000 by 1500, drawn in HTML from what the writer returned. The page is what the owner sees on Trials
and what a browser turns into the picture. Every box that holds words carries data-fit, a word that must stay in its column data-word; `fit` shrinks the heading (--h)
and the text (--k) until nothing spills, and names what still does. Light backgrounds: over 1,079 measured pins light
beat dark for Stellr, Wayfindr, Empyr and Fluenetic and made no difference for REDLOCK."""
from __future__ import annotations

import json
from html import escape
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "pins"
MOVES = json.loads((DATA / "moves.json").read_text())
ICONS = json.loads((DATA / "icons.json").read_text())
MOVE_ART = "https://www.redlock.club/redlock/art/moves/{}.webp"
WARDROBE = "https://raw.githubusercontent.com/zaynvirkk/godseye-writer/main/pins/wardrobe/{}.webp"  # what an outfit is laid out from
FONTS = ("https://fonts.googleapis.com/css2?family=Archivo:wght@400..900&family=Onest:wght@400..900&family=Anton"
         "&family=Fraunces:opsz,wght@9..144,500..900&family=Noto+Sans+Symbols:wght@500&display=block")
SMALLEST = 0.8  # the least of its size the text may shrink to and still read on a phone

# paper, ink, main colour, second colour, tint
LOOKS = {
    "stellr": [("#fbf4e4", "#2a2438", "#a8456b", "#c9861c", "#fffdf6"), ("#f3f1fa", "#241f3d", "#5b4bb0", "#c2527c", "#ffffff"), ("#eef5f0", "#1d2f2a", "#2f7a63", "#b8742a", "#ffffff")],
    "fluenetic": [("#ffffff", "#161413", "#c8201f", "#ffd84d", "#fff6d6"), ("#fff8ec", "#1b1a17", "#0f6b5c", "#ffc83d", "#ffffff"), ("#ffffff", "#14181f", "#1d4fb8", "#ffd84d", "#eef3ff")],
    "redlock": [("#ffffff", "#121010", "#d41f27", "#1c1c1c", "#ffffff"), ("#ffffff", "#121010", "#1f4fb5", "#d41f27", "#ffffff"), ("#ffffff", "#121010", "#17784a", "#d41f27", "#ffffff")],
    "wayfindr": [("#ffffff", "#15130f", "#e0301e", "#15130f", "#ffffff"), ("#fff8e8", "#15130f", "#1d5fd1", "#15130f", "#ffffff"), ("#ffffff", "#15130f", "#0b8457", "#15130f", "#ffffff")],
    "empyr": [("#fbf5ea", "#1d1712", "#c8481a", "#1d1712", "#fffdf8"), ("#f1f5fb", "#141a24", "#1f55b5", "#141a24", "#ffffff"), ("#f2f7ef", "#152018", "#22733f", "#152018", "#ffffff")],
    "dreadr": [(p, "#161413", "#c8201f", "#161413", p) for p in ("#efece8", "#e9ebea", "#f1eee9", "#ececec", "#efeae0", "#e8e8ea")],
}
HEAD = {"stellr": "font-family:Fraunces;font-weight:800;letter-spacing:-.03em", "fluenetic": "font-family:Archivo;font-weight:900;letter-spacing:-.035em",
        "redlock": "font-family:Anton;font-weight:400;text-transform:uppercase", "wayfindr": "font-family:Onest;font-weight:900;letter-spacing:-.045em",
        "empyr": "font-family:Onest;font-weight:900;letter-spacing:-.045em", "dreadr": "font-family:Archivo"}
BODY = {"stellr": "Archivo", "fluenetic": "Archivo", "redlock": "Archivo", "wayfindr": "Onest", "empyr": "Onest", "dreadr": "Archivo"}
SYMBOLS = dict(zip("Aries Taurus Gemini Cancer Leo Virgo Libra Scorpio Sagittarius Capricorn Aquarius Pisces Sun Moon Mars Mercury Jupiter Venus Saturn Rahu Ketu".split(), "♈♉♊♋♌♍♎♏♐♑♒♓☉☽♂☿♃♀♄☊☋"))
E = lambda x: escape(str(x))  # noqa: E731
icon = lambda group, name: f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{ICONS[group][name]}</svg>'  # noqa: E731


def _page(project: str, look: int, css: str, body: str) -> str:
    paper, ink, c, d, tint = LOOKS[project][look % len(LOOKS[project])]
    return (f'<!doctype html><html style="--h:1;--k:1"><meta charset="utf-8"><link rel="stylesheet" href="{E(FONTS)}"><style>*{{box-sizing:border-box;margin:0;padding:0}}'
            f':root{{--paper:{paper};--ink:{ink};--c:{c};--d:{d};--tint:{tint}}}body{{width:1000px;height:1500px;overflow:hidden;position:relative;background:var(--paper);color:var(--ink);font-family:{BODY[project]},sans-serif}}'
            f'header{{position:absolute;left:34px;right:34px;top:26px;height:214px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;overflow:hidden}}'
            f'h1{{{HEAD[project]};font-size:calc(104px*var(--h));line-height:1.02;text-wrap:balance}}header p{{font:750 calc(42px*var(--h))/1.2 {BODY[project]};letter-spacing:-.025em;color:var(--c);margin-top:8px}}'
            f'main{{position:absolute;left:28px;right:28px;top:254px;bottom:28px;display:grid}}[data-fit]{{min-width:0;min-height:0;overflow:hidden}}{css}</style><body>{body}</body></html>')


def _head(pin: dict) -> str:
    sub = f"<p>{E(pin['subtitle'])}</p>" if pin.get("subtitle") else ""
    return f"<header data-fit=head><h1>{E(pin['title'])}</h1>{sub}</header>"


def cards(project: str, pin: dict, look: int) -> str:
    rows, labels = pin["rows"], pin["labels"]
    out = ""
    for i, r in enumerate(rows):
        mark = f"<u class=s>{SYMBOLS[r['key']]}&#xFE0E;</u>" if r["key"] in SYMBOLS else f"<u>{i + 1}</u>"
        lines = "".join(f"<p data-word>{f'<b>{E(l)}</b>' if len(labels) > 1 else ''}{E(v)}</p>" for l, v in zip(labels, r["values"]))
        out += f"<div data-fit>{mark}<h2>{E(r['key'])}</h2>{lines}</div>"
    return _page(project, look, f"""main{{grid-template-columns:repeat(3,minmax(0,1fr));grid-template-rows:repeat({-(-len(rows) // 3)},minmax(0,1fr));gap:13px}}
main div{{background:var(--tint);border:3px solid var(--c);border-radius:22px;padding:14px 14px 8px 18px;position:relative}}main div:nth-child(even){{border-color:var(--d)}}
u{{position:absolute;right:12px;top:10px;width:56px;height:56px;border-radius:50%;background:var(--c);color:#fff;text-decoration:none;display:grid;place-items:center;font:800 28px Archivo}}u.s{{font:500 33px/1 "Noto Sans Symbols"}}div:nth-child(even) u{{background:var(--d)}}
h2{{font:800 35px/1.1 Fraunces;letter-spacing:-.03em;color:var(--c);margin:8px 56px 14px 0;white-space:nowrap}}div:nth-child(even) h2{{color:var(--d)}}
main p{{font-size:calc({31 if len(labels) > 1 else 37}px*var(--k));line-height:1.12;font-weight:600;letter-spacing:-.02em;margin-bottom:9px;text-wrap:balance}}p b{{display:block;font-size:calc(19px*var(--k));font-weight:800;letter-spacing:0;opacity:.6}}""",
                 _head(pin) + f"<main data-grow>{out}</main>")


def rows(project: str, pin: dict, look: int) -> str:
    n, cols, say = len(pin["rows"]), pin["columns"], any(r.get("say") for r in pin["rows"])
    deep = -(-n // cols)
    out = "".join(f"<div data-fit><em>{i + 1}</em><b data-word>{E(r['a'])}</b><span data-word>{E(r['b'])}</span>{f'<i data-word>{E(r["say"])}</i>' if say else ''}</div>" for i, r in enumerate(pin["rows"]))
    size = 29 if n == 27 else 34
    tracks = "46px 35fr 34fr 31fr" if say else "42px 42fr 58fr" if n == 27 else "42px 1fr 1fr"
    return _page(project, look, f"""main{{grid-template-columns:repeat({cols},minmax(0,1fr));grid-template-rows:repeat({deep},minmax(0,1fr));grid-auto-flow:column;column-gap:26px}}
main div{{display:grid;grid-template-columns:{tracks};column-gap:8px;align-items:center;border-bottom:2px solid color-mix(in srgb,var(--ink) 14%,transparent)}}main div>*{{min-width:0}}
em{{font-style:normal;font-weight:800;font-size:19px;width:34px;height:34px;border-radius:50%;display:grid;place-items:center;background:color-mix(in srgb,var(--d) 45%,var(--paper))}}
b,span,i{{line-height:1.05}}b{{font-size:calc({size}px*var(--k));font-weight:800;letter-spacing:-.02em;color:var(--c)}}span{{font-size:calc({size - 4}px*var(--k));font-weight:650;letter-spacing:-.02em}}i{{font-style:normal;font-size:calc(22px*var(--k));font-weight:500;opacity:.68}}""",
                 _head(pin) + f"<main>{out}</main>")


def icons(project: str, pin: dict, look: int) -> str:
    n = len(pin["rows"])
    cols = 3 if n <= 12 else 4
    big = n <= 12
    steps = pin.get("steps")  # one path that turns at the end of every line, a numbered stop in each cell
    at = lambda i: f" style='grid-area:{i // 3 + 1}/{(3 - i % 3) if i // 3 % 2 else i % 3 + 1}' class='{'d' if i % 3 == 2 else 'l' if i // 3 % 2 else 'r'}'" if steps else ""  # noqa: E731
    out = "".join(f"<div{at(i)}><div data-fit>{f'<em>{i + 1}</em>' if steps else ''}{icon(pin['icons'], r['icon'])}<b>{E(r['name'])}</b><p>{E(r['text'])}</p></div></div>" for i, r in enumerate(pin["rows"]))
    return _page(project, look, f"""main{{grid-template-columns:repeat({cols},minmax(0,1fr));grid-template-rows:repeat({-(-n // cols)},minmax(0,1fr));gap:{'34px' if steps else '14px' if big else '10px'}}}
main>div{{position:relative;min-width:0;min-height:0}}main>div:not(:last-child).r:after,main>div:not(:last-child).l:after,main>div:not(:last-child).d:after{{content:"";position:absolute;background:var(--c)}}
.r:after{{left:100%;top:calc(50% - 5px);width:34px;height:10px}}.l:after{{right:100%;top:calc(50% - 5px);width:34px;height:10px}}.d:after{{top:100%;left:calc(50% - 5px);width:10px;height:34px}}
em{{position:absolute;left:12px;top:12px;width:48px;height:48px;border-radius:50%;background:var(--c);color:#fff;display:grid;place-items:center;font-style:normal;font-weight:850;font-size:26px}}
main div div{{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:8px {12 if big else 6}px;background:var(--tint);border:3px solid color-mix(in srgb,var(--c) 22%,var(--paper));border-radius:22px}}
svg{{width:{104 if big else 88}px;height:{104 if big else 88}px;color:var(--c);flex:none;margin-bottom:{12 if big else 6}px}}main b{{font-size:calc({35 if big else 28}px*var(--k));font-weight:850;letter-spacing:-.035em;line-height:1.12}}
main p{{font-size:calc({28 if big else 24}px*var(--k));line-height:1.14;font-weight:550;letter-spacing:-.02em;opacity:.82;text-wrap:balance;margin-top:3px}}""",
                 _head(pin) + f"<main>{out}</main>")


def _move(m: dict) -> str:
    return f"<figure data-fit><span><img src='{MOVE_ART.format(m['move'])}' alt=''></span><figcaption><b>{E(MOVES[m['move']]['name'])}</b><i>{E(m['sets'])} × {E(m['reps'])}</i></figcaption></figure>"


DAY = ["#d41f27", "#1f4fb5", "#17784a", "#b85c00", "#6b3fa0", "#0b6f80"]


def plan(project: str, pin: dict, look: int) -> str:
    days = pin["days"]
    names = list(dict.fromkeys(d["name"] for d in days))
    wide = len(days[0]["moves"]) == 5  # five in a line; six stand two deep, words beside the drawing
    out = "".join(f"<section style='--c:{DAY[names.index(d['name']) % len(DAY)]}'><h2 data-fit><small>{E(d['day'])}</small>{E(d['name'])}<p>{E(d['focus'])}</p></h2>{''.join(_move(m) for m in d['moves'])}</section>" for d in days)
    side = """section{grid-template-columns:168px repeat(3,minmax(0,1fr));grid-template-rows:repeat(2,minmax(0,1fr))}h2{grid-row:1/3}figure{display:grid;grid-template-columns:50% 1fr;align-items:center;column-gap:4px}"""
    line = """section{grid-template-columns:168px repeat(5,minmax(0,1fr))}figure{display:grid;grid-template-rows:minmax(0,1fr) auto;text-align:center;padding-bottom:6px}img{transform:none}"""
    return _page(project, look, f"""header{{height:150px}}main{{top:184px;bottom:80px;grid-auto-rows:minmax(0,1fr);gap:10px}}section{{display:grid;border:3px solid var(--c);border-radius:14px;overflow:hidden;min-height:0}}
h2{{background:var(--c);color:#fff;font:400 calc(46px*var(--k))/1.02 Anton;text-transform:uppercase;padding:0 6px 0 15px;display:flex;flex-direction:column;justify-content:center;gap:8px}}h2 small{{font:800 25px/1 Archivo;letter-spacing:.04em}}h2 p{{font:650 20px/1.1 Archivo;text-transform:none}}
span{{display:block;overflow:hidden;min-height:0;height:100%}}img{{display:block;width:100%;height:100%;object-fit:contain;transform:scale(1.14)}}figcaption{{min-width:0}}figcaption b{{display:block;font-size:calc(21px*var(--k));line-height:1.06;font-weight:800;letter-spacing:-.03em}}i{{font:400 calc(26px*var(--k))/1.25 Anton;color:var(--c)}}
{line if wide else side}footer{{position:absolute;left:0;right:0;bottom:24px;text-align:center;font-size:27px;font-weight:750;letter-spacing:-.02em}}""",
                 _head(pin) + f"<main>{out}</main><footer>All reps done? Add a little weight next time.</footer>")


def moves(project: str, pin: dict, look: int) -> str:
    """One muscle in three columns, a part in each."""
    out = "".join(f"<section style='--c:{DAY[i]}'><h2 data-fit>{E(p['part'])}</h2>{''.join(_move(m) for m in p['moves'])}</section>" for i, p in enumerate(pin["parts"]))
    return _page(project, look, """header{height:170px}main{top:206px;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
section{border:3px solid var(--c);border-radius:18px;overflow:hidden;display:grid;grid-template-rows:78px repeat(3,minmax(0,1fr));min-height:0}h2{background:var(--c);color:#fff;display:grid;place-items:center;text-align:center;font:400 calc(39px*var(--k))/1 Anton;text-transform:uppercase}
figure{display:grid;grid-template-rows:minmax(0,1fr) auto;text-align:center;padding-bottom:12px}figure+figure{border-top:2px solid color-mix(in srgb,var(--c) 30%,transparent)}span{display:block;overflow:hidden;min-height:0}img{display:block;width:100%;height:100%;object-fit:contain;transform:scale(1.04)}
figcaption b{display:block;font-size:calc(29px*var(--k));line-height:1.1;font-weight:850;letter-spacing:-.03em}i{font:400 calc(33px*var(--k))/1.2 Anton;color:var(--c)}""",
                 _head(pin) + f"<main>{out}</main>")


def answers(project: str, pin: dict, look: int) -> str:
    out = "".join(f"<div data-fit><p data-fit>{E(r['q'])}</p><b>{E(r['a'])}</b></div>" for r in pin["rows"])
    return _page(project, look, f"""main{{grid-template-columns:repeat(3,minmax(0,1fr));grid-template-rows:repeat({-(-len(pin['rows']) // 3)},minmax(0,1fr));gap:14px}}
main div{{border:4px solid var(--ink);border-radius:20px;background:var(--tint);display:grid;grid-template-rows:minmax(0,1fr) auto}}main p{{min-height:0;display:grid;align-content:center;padding:8px 14px;text-align:center;font-size:calc(31px*var(--k));line-height:1.14;font-weight:750;letter-spacing:-.025em;text-wrap:balance}}
main b{{background:var(--c);color:#fff;text-align:center;padding:12px 8px;font-size:calc(28px*var(--k));line-height:1.1;font-weight:800;letter-spacing:-.02em}}""", _head(pin) + f"<main data-grow>{out}</main>")


def _hidden(r: dict) -> str:
    """A phrase drawn the way its answer says it."""
    a, b, how = E(r["a"].upper()), E(str(r.get("b") or "").upper()), r["how"]
    half = lambda w: (len(w) + 1) // 2  # noqa: E731
    word = lambda w, css="": f"<i style='{css}'>{w}</i>"  # noqa: E731
    if how == "over":
        return word(a) + "<hr>" + word(b)
    if how == "inside":
        return word(f"{E(r['b'].upper()[:half(r['b'])])}<s>{a}</s>{E(r['b'].upper()[half(r['b']):])}")
    if how == "between":
        return word(b) + word(a, "color:var(--c)") + word(b)
    if how == "double":
        return word(a) + word(a)
    if how == "broken":
        return word(f"{E(r['a'].upper()[:half(r['a'])])}<s>⁄⁄</s>{E(r['a'].upper()[half(r['a']):])}")
    if how in ("down", "up"):
        return "".join(word(E(x), "font-size:calc(38px*var(--k));line-height:.98") for x in (r["a"].upper() if how == "down" else r["a"].upper()[::-1]))
    if how == "back":
        return word(E(r["a"].upper()[::-1]))
    if how in ("big", "small"):
        return word(a, f"font-size:calc({92 if how == 'big' else 22}px*var(--k))")
    return word(a, f"color:{INKS[how]}")


INKS = {"red": "#d8291c", "blue": "#1d5fd1", "green": "#12834f", "pink": "#e0459b", "purple": "#7a35c4", "orange": "#e8730c"}


def rebus(project: str, pin: dict, look: int) -> str:
    out = "".join(f"<div><section data-fit>{_hidden(r)}</section><b data-fit>{E(r['answer'])}</b></div>" for r in pin["rows"])
    return _page(project, look, """main{grid-template-columns:repeat(3,minmax(0,1fr));grid-template-rows:repeat(4,minmax(0,1fr));gap:15px}main div{border:4px solid var(--ink);border-radius:20px;overflow:hidden;display:grid;grid-template-rows:minmax(0,1fr) auto;background:#fff;min-width:0;min-height:0}
section{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;padding:4px 8px}i{font-style:normal;font-weight:900;font-size:calc(50px*var(--k));line-height:1.04;letter-spacing:-.03em;white-space:nowrap}i s{text-decoration:none;color:var(--c)}hr{width:72%;border:0;border-top:6px solid var(--c)}
main b{background:var(--ink);color:#fff;text-align:center;padding:13px 8px;font-size:calc(27px*var(--k));line-height:1.1;font-weight:750;letter-spacing:-.02em}""", _head(pin) + f"<main>{out}</main>")


def sums(project: str, pin: dict, look: int) -> str:
    """The sums, with the last answer upside down at the foot, so the pin holds its whole answer."""
    colour = ["#d8392b", "#1d6fd1", "#138a55"]
    pic = lambda i: f"<s style='color:{colour[i]}'>{icon('things', pin['pictures'][i])}</s>"  # noqa: E731
    out = "".join(f"<div>{f'<q>{op}</q>'.join(pic(i) for i in ids) if isinstance(op, str) else pic(ids[0]) + f'<q>{op[0]}</q>' + pic(ids[1]) + f'<q>{op[1]}</q>' + pic(ids[2])}<q>=</q><b{' class=x' if total is None else ''}>{'?' if total is None else total}</b></div>"
                  for ids, op, total in pin["sums"])
    return _page(project, look, """main{grid-auto-rows:minmax(0,1fr);gap:18px;left:40px;right:40px;bottom:84px}footer{position:absolute;left:0;right:0;bottom:24px;text-align:center;font-size:32px;font-weight:800;transform:rotate(180deg)}main div{display:flex;align-items:center;justify-content:center;gap:20px;border:5px solid var(--ink);border-radius:30px;background:var(--tint)}
s{display:block;width:158px;height:158px;text-decoration:none}s svg{width:100%;height:100%}q{quotes:none;font-size:84px;font-weight:900}main b{font-size:112px;font-weight:900;letter-spacing:-.05em;min-width:140px;text-align:center}main b.x{background:var(--c);color:#fff;border-radius:26px;line-height:1.35}""", _head(pin) + f"<main>{out}</main><footer>Answer: {E(pin['answer'])}</footer>")


SHORT = {"plaid", "mini"}  # skirts short enough for the shoes to stand under them


def outfit(project: str, pin: dict, look: int) -> str:
    """One outfit laid out the way the most saved ones are: the shop's garment large in the middle, what goes with it round it."""
    w, short, hoodie = pin["wears"], pin["wears"]["bottom"] in SHORT, pin["wears"]["top"].endswith("-hoodie")
    put = lambda name, x, y, wide, high, z: f"<img class='{'top' if name == w['top'] else ''}' src='{WARDROBE.format(name)}' alt='' style='left:{x}px;top:{y}px;width:{wide}px;height:{high}px;z-index:{z}'>"  # noqa: E731
    out = put(w["top"], *((190, 40, 570, 730) if hoodie else (150, 40, 640, 760)), 5)
    side = 165 if hoodie else 190  # a hoodie's sleeves hang down beside the small things
    left, right = [(14, 60, 165, 190), (14, 480, side, 150), (14, 660, side, 150)], [(780, 60, 206, 200)]
    if short:
        out += put(w["bottom"], 170, 690, 600, 420, 3) + put(w["shoes"], 255, 1130, 440, 340, 4) + put(w["bag"], 770, 450, 220, 370, 4)
        left += [(14, 1050, 205, 190), (14, 1275, 205, 190)]
        right += [(775, 880, 210, 180), (775, 1090, 210, 180), (775, 1290, 210, 180)]
    else:
        out += put(w["bottom"], 170, 660, 560, 810, 3) + put(w["shoes"], 700, 1190, 290, 280, 4) + put(w["bag"], 765, 480, 225, 380, 6)
        left += [(14, 900, 190, 190), (14, 1200, 190, 230)]
        right += [(780, 930, 206, 200)]
    order = [left[0], right[0], *left[1:3], right[1], *left[3:], *right[2:]]
    out += "".join(put(name, *box, 4) for name, box in zip(w["small"], order))
    return _page(project, look, "img{position:absolute;object-fit:contain;mix-blend-mode:multiply}img.top{mix-blend-mode:normal;filter:drop-shadow(0 10px 14px #0005)}", out)


TEMPLATES = {f.__name__: f for f in (cards, rows, icons, plan, moves, answers, rebus, sums, outfit)}

_FIT = """async least => { await document.fonts.ready; await Promise.all([...document.images].map(i => i.decode().catch(() => { throw new Error('no picture ' + i.src) })));
 const root = document.documentElement, over = s => [...document.querySelectorAll(s)].filter(e => e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1), wide = () => [...document.querySelectorAll('[data-word]')].filter(e => e.scrollWidth > e.clientWidth + 1);
 let h = 1, k = 1; while (over('[data-fit=head]').length && h > .5) root.style.setProperty('--h', (h -= .04).toFixed(2));
 const spills = () => over('[data-fit]:not([data-fit=head])').length || wide().length;
 if (document.querySelector('[data-grow]')) while (!spills() && k < 1.4) root.style.setProperty('--k', (k += .03).toFixed(2));
 while (spills() && k - .03 >= least) root.style.setProperty('--k', (k -= .03).toFixed(2));
 const lines = []; for (const w = document.createTreeWalker(document.body, 4); w.nextNode();) if (/\\p{L}/u.test(w.currentNode.data)) {
  const r = document.createRange(); r.selectNodeContents(w.currentNode); for (const b of r.getClientRects()) {
   const high = b.height, on = lines.find(l => Math.abs(l.y - (b.top + b.bottom) / 2) < .4 * high && b.left >= l.left && b.left - l.right < high);
   if (on) on.right = Math.max(on.right, b.right); else lines.push({ y: (b.top + b.bottom) / 2, left: b.left, right: b.right }); } }
 return { lines: lines.length, style: root.getAttribute('style'), over: [...over('[data-fit]'), ...wide()].map(e => e.innerText.replace(/\\s+/g, ' ').slice(0, 90)) } }"""


def picture(browser, html: str) -> bytes:
    """The page as a PNG at twice its size, once its fonts and drawings are in."""
    page = browser.new_page(viewport={"width": 1000, "height": 1500}, device_scale_factor=2)
    try:
        page.set_content(html, wait_until="networkidle", timeout=60_000)
        page.evaluate("document.fonts.ready.then(() => 1)")
        if page.evaluate("[...document.images].some(i => !i.naturalWidth)"):
            raise RuntimeError("a drawing did not load")
        return page.screenshot(type="png")
    finally:
        page.close()


def fit(browser, html: str) -> tuple[str, list[str], int]:
    """The page with its text sized to its boxes, the words that still spill, and how many lines of text it shows."""
    page = browser.new_page(viewport={"width": 1000, "height": 1500})
    try:
        page.set_content(html, wait_until="networkidle", timeout=60_000)
        got = page.evaluate(_FIT, SMALLEST)
        return html.replace('style="--h:1;--k:1"', f'style="{E(got["style"])}"', 1), got["over"], got["lines"]
    finally:
        page.close()
