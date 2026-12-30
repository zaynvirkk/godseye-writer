"""GodsEye's own Threads posts, from each project's kit (threads/<project>.json), run like a writers' room.

The bar is what performs, never anyone's opinion (12-28, the owner: "the marks should be based on the best performing ones
for our specific purpose which is to talk to the audience considering the platform, the goal, the website, the concept").
Two records set it: the niche's real posts with their numbers (kit `ideas.niche`, from Threads search aimed at the site's
buyers: a top one has a reach of TOP_REACH, a flop barely any) and this account's own posts with their views (`posted`,
handed in by control). Free model judges ordered the owner's kept and rejected lines below chance (12-18), and Claude's
grades went the same way (12-25), so neither stands in for it.

GodsEye writes only in formats, each learned from the niche's top posts, and in one of two ways.

An account whose kit keeps `staged` posts (all but Stellr) writes the next posts of a proven feed (12-30, the owner on the
trials: "trash threads", then "they are not hitting the mark"). The long rule lists were what staged them, and what a
post looks like never told winners from flops; what it does for its reader did. So a format is one job a post does (push
someone to the gym, let a learner off the hook), with the posts that did it at many times their account's usual reach.
1. Pitch (typed_prompt): three writers are shown those posts as a feed and write its next ones. A format that jokes is
   written as I, as people do, and turned to the reader by code (to_you).
2. Check: code cuts what breaks a rule (length, sentences, a semicolon, I/me/we, a request, links, repeats, banned words).
3. Listen (listened): a model shown real and staged posts scores how surely a person typed each draft, held to its own
   format's winners, with others of both hidden among them to prove it can tell.
4. Test (tested): one plain question asks whether a draft does its format's job, the winners hidden among them again.
5. Dress (dressed): in a shop's format each kept post gets the design whose wearer would say it, its picture going out
   beside it; a post no design fits is cut.

Stellr's lists, live and liked by the owner, are pitched from their format's rules (write_prompt), scored by a ridge model on
embeddings of the top posts and the flops (taste), and the near misses punched up and scored again.

Then for every account:
6. Edit: the finalists are read by two fact-checkers and twice by one of the site's buyers, who sorts them by point and says
   what each means, and every named fact is proved on Wikipedia; a false, unconfirmed or unproved claim, a post the reader
   had to guess at and a post both readers say makes an earlier one's point are cut. A worn turn of phrase appears once a
   batch, and no format fills more than PER_ANGLE of a trial.
6. Book: make.threads writes and books in the formats, in turn. trial.ideas shows the SHOWN best drafts. A format whose
   own posts stop reaching people (PROVEN, on their views) is no longer written in."""
from __future__ import annotations

import hashlib
import json
import random
import re
import threading
import time
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from . import models as M
from . import series as SR
from . import threads as T

TRIAL_IDEAS = "trial.ideas"
# The best each free pool serves; Requesty's are priced at zero, so nothing is ever billed. 12-19: GPT-OSS left (the owner
# kept 3 of its 21 posts, and it taught Spanish phrases when told not to) for Qwen 3.8; MiniMax left (silent or refused
# all day on NVIDIA) for Nemotron Ultra; Gemini 3.8 Flash joined, its daily quota apart from Hydrogen's on every key.
# 12-22: Kimi left (no answer in 2,000 calls since 12-19); Nemotron Ultra moved to NVIDIA, which answered in 3 s while
# Requesty takes two calls at once. Tried and not added: Inkling 2 Small (14 minutes for one pitch), GLM 5.3, MiniMax and
# Step 5 on NVIDIA (silent), and on Workers AI GLM 5.3 and DeepSeek V4.1 (not on the free plan) and GPT-OSS (dropped 12-19).
# 12-24: NVIDIA answered "function not found" for Nemotron Ultra on every key most of a night, and work queued behind
# Requesty's two slots for 3.7 hours; Nemotron 3.5 Super, on its own NVIDIA function, answered in a second.
# 12-24: no Gemini (the owner): its per-day allowance goes to the reels, which trials had left waiting since the reset.
# 12-25: Nemotron Ultra left: "function not found" in all of 850 calls over two trials, each a turn the pitch waited.
# 12-25: of the 222 shown posts Claude graded over four trials, 54 of Gemma's 111 were ones Claude would post (49%), 30 of
# Nemotron Super's 94 (32%) and 2 of Qwen 3.8's 17 (12%); Nemotron wrote 3 of 21 Dreadr posts worth posting. Gemma writes
# every draft, and the other two only read: the next trial showed 31 of 59 worth posting (53%), Dreadr 8 of 12, in about
# two hours a project instead of one.
# 12-25: Requesty's free tier carried one trial, then answered "You've hit the rate limit for free models" on all four
# accounts for hours (two trials with no posts); the same Gemma runs on Google's own API, on the Gemini keys, where each
# model has its own day (the owner: Threads may use Gemma there; the reels' Gemini models keep theirs).
# 12-29: Gemma alone took 1.5-3 hours a trial, answering 12-32 of every 58-167 calls, and Wayfindr's drafts fell into one
# frame (no posts kept in trial 17); the owner: Nemotron writes too, each format pitched once by each.
# 12-29: answering without thinking, Nemotron wrote its first few ideas every time, never the "plan 20, write the
# strongest" it was asked for (trial 19: 52 of REDLOCK's 88 drafts were repeats); it thinks as a writer, in NVIDIA's
# shorter mode (models.MEDIUM).
WRITERS = ["gemini:gemma-4-31b-it", "nim:nvidia/nemotron-3.5-super-vl-120b-a12b:medium"]
# 12-30: twelve free models were asked for the next posts of the same proven feed. Nemotron Ultra, thinking and not, and Qwen 4
# wrote things people say; gpt-oss-120b, Qwen 3.8 and Nemotron Super wrote advice columns ("consistent warmups reduce injuries
# more than any new program"); the rest never answered. All three draft every format, a pitch in seconds.
TYPISTS = ["nim:nvidia/nemotron-3-ultra-550b-a55b", "nim:nvidia/nemotron-3-ultra-550b-a55b:instant", "nim:qwen/qwen4-35b-a3b:instant"]
PER_FEED = 12  # posts a typist returns for one format
OWN = "Every one of them is about the person posting it, said as I, the way people joke about themselves, and never speaks to a you. "
ONE_TO_THREE = {1: "One sentence each, never two. ", 2: "One sentence, or two at the most. ", 3: "Three sentences at the most. "}  # 12-31: never told, half of Empyr's lines broke it
# Who tells a typed post from a staged one, strongest first (typed_prompt). 12-30, on posts it was not shown: Ultra put the
# niche's real posts over the trials' staged ones in 88-100% of pairs, answering without thinking 82-100%.
LISTENERS = ["nim:nvidia/nemotron-3-ultra-550b-a55b", "nim:nvidia/nemotron-3-ultra-550b-a55b:instant"]
HEARD = 12  # real posts and staged ones shown as examples in a listening, and as many of each hidden among the drafts
DRAWS = 3  # sets of examples a listening may try before its drafts are cut unheard
PER_LISTEN = 40  # drafts one listening scores
PASSES = 2 / 3  # a format's test counts only when it passes this share of the format's own winners, hidden among the drafts
HEARS = 0.7  # a listening counts only when it puts the hidden real posts over the hidden staged ones in this share of pairs
# The editor's readings go to the strongest reader first (12-23: with Nemotron reading, muddled lines, unexplained
# jargon and two posts about Shannon's unicycle passed; given the account's bar, Gemma caught most of Claude's C's).
# 12-25: shown two posts, one Claude graded A and one B or C, Gemma picked the A in 31 of 43, Nemotron Super in 32 of 50
# (33 thinking, at 142 s a call), GPT-OSS 120B on Groq in 22 of 50; Kimi K3.1 Pro, MiniMax M3.1, GLM 5.3 and Qwen 4 on
# NVIDIA never answered.
EDITORS = ["gemini:gemma-4-31b-it", "nim:nvidia/nemotron-3.5-super-vl-120b-a12b:instant", "groq:qwen/qwen3.8-27b"]
# Who edits for the accounts that write from real posts: Ultra and Super on two models, Gemma when they are away (12-30: with
# Gemma first, one reading waited minutes on Google's 503s).
READERS = ["nim:nvidia/nemotron-3-ultra-550b-a55b", *reversed(EDITORS[:2])]
# 12-22: NVIDIA's Nemotron embedder (71% of the owner's pairs ordered right) was down two days and failed every trial;
# of the hosted ones bge-small on Workers AI orders 67% (Gemini's 68% would share the writers' Google quota, the other
# five Workers AI models 65-66%). 12-25: it runs on GodsEye's own account (POST /runner/embed): the reels had spent
# every pool Cloudflare account two days running, and each refusal failed a trial over an embedder that needs ~50 neurons.
EMBEDDER = "@cf/baai/bge-small-en-v1.5"
EMBED_BATCH = 50
CACHE = Path.home() / ".cache" / "godseye" / "vectors.json"
RIDGE = 1.0
PER_CALL = 8  # drafts a writer returns for one angle
PUNCH = 8  # drafts just under the bar that the first writer to answer rewrites
SHOWN = 12  # drafts a trial shows the owner, from the formats it writes in
ECHO = 2  # the most of a batch's posts one distinctive word may appear in (12-23: three Dreadr posts on "a Tuesday", three Fluenetic on silence)
PER_ANGLE = 4  # the most of a trial's drafts one format may fill
LESSONS = 6  # lessons of what the project teaches (Empyr's course) handed to each pitch, a different six each time
PITCHERS = 2  # pitches drafting each format, taking the writers in turn (12-24: with every writer on
# every angle, 260-490 drafts a project took the whole job on the two writers left free and the editor read none)
PROVEN = 0.5  # a format is written in while (beat + 1) / (posted + 2) of its measured posts reached at least the account's median views
TOP_REACH = 60  # a niche post is a top one at likes + 2 replies + 3 (reposts + shares) of this; under it, a flop (only flops are kept beside the top ones)
WIKI = "https://en.wikipedia.org/w/api.php"
AGENT = "godseye-writer/1.0 (https://github.com/zaynvirkk/godseye-writer)"
ARTICLES = 2  # Wikipedia articles read for a post's named facts, and for each name in it when its search finds none
READS = 10  # readings the editor makes, each of the next best unread drafts, until a batch has its posts or EDIT_BY (12-23:
# the lineup filled with drafts the editor never read and with drafts it cut; 12-24: three readings filled 2-4 of 12
# slots in 13-40 minutes of the 160)
PASSAGES = 4  # their passages sharing most words with the post, handed to the proof
DRAFT_BY = 80 * 60  # seconds into a job after which no pitch starts again: the drafts written so far go to the editor
EDIT_BY = 160 * 60  # seconds into a job after which the editor starts no new reading and the job ends with what passed (12-23:
# five trials ran past the writer's 150 minutes and every post was lost)
BAR = 12  # top posts and flops the reader is shown as the account's bar, and flops the writer is shown
POSTED = 30  # and the lines it already posted, so a post saying one again is cut (12-23: "the recording shows a limp", then "a spasm")
MAX_WORDS = 45  # the posts that travel are one line, a short list or a moment told in two lines (12-25: the top posts in each niche run to 40 words)
SAME = 0.835  # a draft this close to a top post is that post reworded (12-22: on bge-small this marks as many of the owner's 554 lines as Nemotron's 0.83 did, where copies sat at 0.83-0.88)
TURNS_WAITED = 60  # rounds a piece of work waits while its writers are only busy, at most WAIT_MAX_S apart: about an hour
WAIT_MAX_S = 60.0
OWN_WAIT_S = 10 * 60  # how long a pitch keeps asking its own writer while Google only turns it away (12-29, trial 21: at
# Gemma's first 503 its pitches went to Nemotron, which wrote 41 of the 43 posts shown; 15 were ones Claude would post,
# against 22 of 48 the trial before; drafting took 15-24 of its 80 minutes, and Gemma's 503s came in spells of 20 minutes)
ENTRY_WORDS = 14  # one entry of a list: "Moon in the 8th: reads the room before anyone speaks"
QUOTED = re.compile(r"'[^']*'|\"[^\"]*\"|“[^”]*”|‘[^’]*’")  # quoted speech: words said, not the post's voice
LETTERS = re.compile(r"\b(?:[A-Z],\s*){2,}[A-Z]\b")  # a puzzle's letter run (R, O, Y, G, B, I) is not the word I
# 12-28: "Me gusta (to be pleasing) flips the logic." was cut as saying me: Spanish shown with its gloss is not the post's voice
GLOSSED = re.compile(r"(?:[\w¡¿áéíóúñü']+\s+){0,3}[\w¡¿áéíóúñü']+[!?]?\s*\([^)]*\)")
ROMAN = re.compile(r"\bWorld War I\b|\b[A-Z][a-z]+ I(?= of\b)")  # 12-27: "the front lines of World War I" was cut as saying I
SENTENCE = re.compile(r"[.!?]+(?=\s|$)")
FIRST_PERSON = re.compile(r"\b(i|i'm|im|i've|i'd|i'll|me|my|mine|myself|we|we're|we've|we'd|we'll|our|ours|ourselves)\b", re.I)
# "You are not underpaid because the market is tough. You are underpaid because ...": told never to, the writers still set 9 of
# Empyr's 72 drafts up this way (12-31), and the listener lets it by.
FLIPS = re.compile(r"(?:\bnot|n['’]t) (\w+)\b[^.\n]{2,70}?[.,\n]?\s+(?:it|they|you|that|this) \1(?:s|es)?\b|"
                   r"(?:\bnot|n['’]t)\b[^.\n,]{2,70}[.,\n]\s*(?:it|they|you|that|this)(?:['’](?:s|re|ve)| is| are| was| have| just)\b|, not (?:because|your|for|from)\b"
                   r"|\b(?:is|are|was)(?: not|n['’]t) [^.,;\n]{2,40}? (?:it's|it is|they're|they are) |, not [^.,;\n]{2,30}[.]?$", re.I)
# "The expert charges for the outcome. The amateur bills for the effort." 12-31: 2 of about 1,900 real posts at twice their
# account's reach were built so, and four of Empyr's kept drafts in one trial
HALVES = re.compile(r"^(?:the|a|an) [^.\n]{8,80}[.\n]\s*(?:the|a|an) [^.\n]{8,80}\.?$|^(the \w+ who)\b.+\b\1\b", re.I)
# A question to the reader is welcome; a request is not, nor a question that is the account talking about itself.
REQUESTS = re.compile(r"\brecommend me\b|\bis it just me\b|\bbe honest\b|\banyone else\b|\bwho else\b|\bam i the only\b|\btell me\b|\bthoughts\?|"
                      r"\bfollow\b.{0,20}\b(?:us|this account|for more)\b|\blink in (?:the )?bio\b|\b(?:comment|drop it) below\b|\btag (?:a|your|someone)\b|\bshare this\b|\bsubscribe\b", re.I)
WORN = ["nobody talks about", "unpopular opinion", "hits different", "hit different", "core memory", "rent free", "it's giving", "we need to talk about", "normalize",
        # 12-22, the humanizer and anti-ai-slop-writing skills' stock run-ups, deep-sounding sayings and AI words, none in a
        # line the owner kept ("quietly", "journey", "unlock" and "the power of" are, so they stay)
        "here's the thing", "let that sink in", "at its core", "the currency of", "the architecture of", "what really matters",
        "the deeper issue", "the real win", "make no mistake", "delve", "tapestry", "a testament to", "underscore", "pivotal",
        "game-changer", "game changer", "in today's world", "the art of", "navigate", "landscape", "resonate", "elevate"]
STOP = set("a an and the of to in on at is it its it's that this for with as or be are was by from just like when every".split())

# A figure or study cited as proof is one the writer made up (12-19: "measured by identical CEFR test scores").
CITED = re.compile(r"\b(?:stud(?:y|ies)|research(?:ers)?|scientists|surveys?|statistics|data) (?:show|sa[yi]|find|found|prove|suggest|confirm)\w*|\b(?:test scores|according to|clinically|proven to|measured by)\b"
                   r"|\d\s?(?:%|percent|per cent) of (?:all |the )?(?:people|adults|men|women|users|learners|lifters|students|couples|brains?)\b", re.I)
# A line that promises a list (12-22: "The universe builds itself in this order." came with none).
PROMISES = re.compile(r":\s*$|\bin (?:this|that|the following) order\b|\bas follows\b|\bthe following\b", re.I)
# Turns of phrase the writers lean on: each may appear once a batch. The owner keeps an occasional contrast ("kids aren't
# better at languages, they're just not embarrassed"), never three in twelve.
# 12-23: "Overthinkers don't solve problems; they simulate...", "didn't win by finding oil, but by owning the pipes".
TICS = {"not X, it's Y": re.compile(r"\b(?:isn't|is not|aren't|are not|wasn't|weren't|doesn't|don't|didn't)\b[^.;:!?\n]{0,60}[.;,]\s*(?:it's|it is|they're|they are|that's|it was|they|it|but)\b", re.I),
        "a polite way of": re.compile(r"\bpolite way\b", re.I)}

GOAL = "a stranger scrolling past stops, feels seen or surprised, and replies, reposts or follows. A line only the account's followers would get fails."

# What the owner's verdicts and the skills (joke-engineering, comedy-writers-room, humanizer) agree on. The owner's own
# kept lines set the voice: a contrast they kept ("kids aren't better at languages, they're just not embarrassed") stays.
# 12-22, from the comedy-writing, joke-engineering, humanizer and anti-ai-slop-writing skills, against the posts graded
# that night: a logic not randomness, never explain, works without the fandom's references (connection resilience),
# contrasts only when both halves say something, no sayings that only sound deep. Tried and dropped the same night:
# writing backwards, "one specific lived detail", dropping the first subjects and naming each post's surprise moved the
# writers into scene-setting (Nemotron wrote Fluenetic scenes wholly in Spanish) and cut Fluenetic's kept drafts from
# 19 to 5 of 32 and Redlock's from 13 to 9 on the taste model.
def craft(kit: dict, a: dict | None = None) -> str:
    """What every post keeps; `a`, the format, sets the length (a format with a `most` over two is a longer post told in
    short lines: 12-27, the owner on Wayfindr, "just a sentence instead of a thread")."""
    most, cap = (a or {}).get("most", 2), (a or {}).get("words", MAX_WORDS)
    shape = (f"One post of at most {cap} words in short lines, one sentence a line, inside {T.MAX} characters. Never a list." if most > 2
             else f"One line of at most {MAX_WORDS} words, or an opening line and a list (each entry at most {ENTRY_WORDS} words), all inside {T.MAX} characters."
             if kit["lists"] else f"One line of at most {MAX_WORDS} words, inside {T.MAX} characters. Never a list.")
    return f"""- {shape}
- A statement or a question to the reader, as the format says; never a request (follow, link in bio, "recommend me", "anyone else").
- At most {"two" if most == 2 else most} sentences, and never a semicolon.
- Never I, me, my or we, not even inside quoted speech: the account is no one person. Speaking to the reader as you is welcome. A moment that happened to someone (a parent, a lifter, a roommate, someone's grandmother) is welcome, told about them; so is a short exchange between two people, reported without "I".
- A stranger scrolling with zero context knows the world from the first words, and gets it without knowing any show, game, book or character this audience loves.
- The fewest words a person would actually type. A moment gets one plain line of setup and only the details its turn needs: no times, cities, weights or names for colour.
- The turn lands in the last words, nothing after it; cut every word before it that isn't needed.
- The turn makes sense the moment it is read: surprise with a logic, never randomness.
- Never explain it: no lesson, moral or verdict after the turn. Trust the reader to finish it.
- Push the idea one step further than the reader expects.
- Never a lesson, a slogan, something basic, or a line they have seen a hundred times.
- "Isn't X, it's Y" only when both halves tell the reader something; never knock down a view nobody holds.
- No saying that only sounds deep: when a metaphor makes an ordinary claim sound profound, say the plain thing or drop it.
- Typed like a person, not written like a writer: no stacked lists of three, no sayings that sound deep and say nothing, no long dashes, no hashtags, emoji or links. Never name the product, never sell, never mention AI."""


def words(s: object) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9']+", str(s).lower()) if w not in STOP}


def close(a: object, b: object) -> bool:
    x, y = words(a), words(b)
    return bool(x and y) and len(x & y) / len(x | y) >= 0.5


def entries(card: dict) -> list[str]:
    return [str(e) for e in card.get("list") or []]


def text(card: dict) -> str:
    """The post: the line, then a list one entry a line."""
    return "\n".join([str(card["observation"]), *entries(card)])


def one(post: str) -> str:
    return post.replace("\n", " / ")


def reach(p: dict) -> int:
    """How far a niche post went: replies and reposts carry a Threads post further than likes."""
    return p["likes"] + 2 * p["replies"] + 3 * (p["reposts"] + p["shares"])


def measured(kit: dict, angle: str | None = None) -> list[dict]:
    """This account's own posts with their views, all of them or one format's."""
    return [p for p in kit.get("posted", []) if p.get("views") is not None and (angle is None or p.get("pattern") == angle)]


def own(kit: dict) -> tuple[list[str], list[str]]:
    """This account's own posts: the third that reached the most people and the third that reached the fewest."""
    ps = sorted(measured(kit), key=lambda p: p["views"])
    k = len(ps) // 3
    return [p["text"] for p in ps[len(ps) - k:]][::-1], [p["text"] for p in ps[:k]]


def tops(kit: dict) -> list[str]:
    """The posts that did best, best first: this account's own, then the niche's."""
    niche = sorted((p for p in kit["ideas"]["niche"] if reach(p) >= TOP_REACH), key=reach, reverse=True)
    return [*own(kit)[0], *(p["post"] for p in niche)]


def flops(kit: dict) -> list[str]:
    """The posts that reached almost nobody: this account's own, then the niche's."""
    return [*own(kit)[1], *(p["post"] for p in kit["ideas"]["niche"] if reach(p) < TOP_REACH)]


def best_in(kit: dict, angle: str) -> list[str]:
    """This account's posts in one format that reached at least its median views, most first."""
    mid = median(kit)
    return [p["text"] for p in sorted(measured(kit, angle), key=lambda p: -p["views"]) if beat(p, mid)]


def median(kit: dict) -> float:
    v = sorted(p["views"] for p in measured(kit))
    return (v[(len(v) - 1) // 2] + v[len(v) // 2]) / 2 if v else 0.0


def beat(p: dict, mid: float) -> bool:
    return p["views"] > 0 and p["views"] >= mid


def longest(kit: dict, angle: str) -> int:
    """The most words in a post of this format: the length of the niche's top posts it was learned from."""
    return kit["ideas"]["angles"][angle].get("words", MAX_WORDS)


def longest_entry(angle: dict) -> int:
    """The most words in one list entry of the format's top posts (a puzzle runs longer), never under ENTRY_WORDS."""
    return max([ENTRY_WORDS, *(len(e.split()) for x in angle.get("models", []) for e in x["post"].split("\n")[1:])])


def drafts_in(answer: str, field: str = "observation", kind=str) -> list[dict]:
    """Every whole object with a `field` in a model's answer, wherever it sits: notes or a brainstorm before the list, a
    fence around it, or an answer cut off mid-list (12-19: GPT-OSS and Gemma lost whole batches to one of these)."""
    answer = re.sub(r"(?s)<think>.*?</think>", "", answer or "")
    out, at, dec = [], 0, json.JSONDecoder()
    while (at := answer.find("{", at)) != -1:
        try:
            obj, end = dec.raw_decode(answer, at)
        except json.JSONDecodeError:
            at += 1
            continue
        if isinstance(obj, dict) and isinstance(obj.get(field), kind) and str(obj[field]).strip():
            out.append(obj)
            at = end
        else:
            at += 1
    if not out:
        raise ValueError(f"no {field} in the answer")
    return out


def typed(kit: dict) -> bool:
    """Whether the account writes from real posts and is held to them (its kit keeps `staged` posts), or from its format's
    rules on the taste model (Stellr's lists, live and liked by the owner)."""
    return bool(kit["ideas"].get("staged"))


def bullets(xs) -> str:
    return "\n".join(f"- {one(x)}" for x in xs) or "- none yet"


def fmt(a: dict) -> str:
    """A format: its rules, the top posts it was learned from and the gates a post in it must pass (12-26, the owner:
    "obvious rules and gates which you learn from the best content that already exists")."""
    models = "\n".join(f"- {x['post']} ({x['likes']})" for x in a["models"])
    return (f"Its rules:\n{bullets(a['rules'])}\n"
            + (f"\nThe top posts it was learned from, with how they did. Take their shape (the kind of moment, where the turn sits, the length), never their subject or words:\n{models}\n" if models else ""))


def flopped(kit: dict) -> str:
    return bullets(flops(kit)[:BAR])


def taught(lessons: list[str]) -> str:
    """What the project teaches, the source of its posts (12-23, the owner on Empyr: "far too basic, consider how much
    empyr teaches"). Control hands each job a sample of the course; the course stays private."""
    return (f"\nWhat this account's course teaches. The format's rules come first: where one of these fits them, let it pick which real company, "
            f"deal or fact the post is about. Never name the course or a lesson, never teach it step by step:\n{bullets(lessons)}\n"
            if lessons else "")


def lessons_for(lessons: list[str], k: int) -> list[str]:
    """The k-th pitch's six lessons, so each pitch starts from different ones."""
    return [lessons[(k * LESSONS + i) % len(lessons)] for i in range(min(LESSONS, len(lessons)))]


def write_prompt(kit: dict, angle: str, avoid: list[str], lately: list[str], n: int, lessons: list[str], written=()) -> str:
    a, ideas = kit["ideas"]["angles"][angle], kit["ideas"]
    then = f"\nWritten already in this batch, in every format; each of yours is about a different subject from all of these:\n{bullets([one(w) for w in written])}\n" if written else ""
    late = f"\nWhat this audience answered to lately:\n{bullets(lately)}\n" if lately else ""
    return f"""You write Threads posts for {kit['project']}. The words you return are the whole post, posted exactly as written.

Who reads them:
{kit['audience']}

The goal of every post: {GOAL}

The format: {angle}. {a['what']}

{fmt(a)}
{examples(kit, angle)}
{taught(lessons)}
What the owner wants:
{bullets(ideas['taste'])}

These reached almost nobody, this account's own and the niche's; write nothing like them:
{flopped(kit)}
{late}
What makes one right for this account:
{bullets(kit['criteria'])}

Every post:
{craft(kit, a)}
{bullets(kit['musts'])}

Already posted or made, so never again:
{json.dumps(avoid[:80], ensure_ascii=False)}
{then}
First plan 20 posts in this format, each with a different subject, every one following its rules; then write only the {n} strongest, the ones that would sit beside its top posts. Count the words: a post, or a list's opening line, over {longest(kit, angle)} words is thrown away, however good. Return only a JSON array of objects:
{{"id": "short_snake_id", "feeling": "what the reader feels", "shared_by": "who passes it on, and why", {fields(kit, a)}}}"""


TO_YOU = {"i": "you", "i'm": "you're", "im": "you're", "i've": "you've", "i'd": "you'd", "i'll": "you'll", "me": "you", "my": "your", "mine": "yours", "myself": "yourself",
          "we": "you", "we're": "you're", "we've": "you've", "we'd": "you'd", "we'll": "you'll", "our": "your", "ours": "yours", "ourselves": "yourselves"}

ME = re.compile(rf"\b({'|'.join(sorted(TO_YOU, key=len, reverse=True))})\b", re.I)  # "I'm" before "I"


def to_you(post: str) -> str:
    """A joke told about oneself, told to the reader: the account is no one person, and people joke about themselves. Told to
    say "you", the writers left the person out ("Tarot decides dinner plans and major life choices equally"); told to say "I",
    they wrote "i have a favorite knurling pattern and i am not ashamed" (12-31). So a format with `own` is written as I and
    turned here, word for word. "" for a post that speaks
    to somebody already or quotes an I ("rehearse saying 'I don't know'" would say you don't)."""
    post = post.replace("’", "'")
    if not FIRST_PERSON.search(post):
        return post
    if re.search(r"\b(you|your|yours|you're|you've|you'd|you'll|yourself|y'all|u|ur|ya)\b", post, re.I) or any(FIRST_PERSON.search(q) for q in re.findall(r"(?<!\w)['\"“].+?['\"”](?!\w)", post)):
        return ""
    post = re.sub(r"\b(I) (am|was)\b", lambda m: f"{m[1]} {'are' if m[2].lower() == 'am' else 'were'}", post, flags=re.I)
    post = re.sub(r"\b(am|was) (I)\b", lambda m: f"{'are' if m[1].lower() == 'am' else 'were'} {m[2]}", post, flags=re.I)

    def turn(m: re.Match) -> str:
        you = TO_YOU[m[0].lower()]
        return you.capitalize() if m[0][0].isupper() and re.search(r"(^|[.!?]\s+|\n)$", post[:m.start()]) else you

    return ME.sub(turn, post)


def typed_prompt(kit: dict, angle: str, avoid: list[str], n: int, written=(), seed: int = 0) -> str:
    """The format's proven posts as a feed, and the next ones asked for. 12-30, the owner on trials 25 and 26: "they are not
    hitting the mark". 1,326 posts of 14 text-first accounts, each against its own account's median: length, "you", lists and
    questions were as common in the flops as in the winners, and no model could pick the winner of a pair (54-56%), so
    neither more rules nor a jury helps. What the winners share is that they say something for the reader ("shit day? go
    gym.", "it was never a phase"); the trials only remarked on things ("Food eaten after lifting tastes better"), as the
    flops do. Asked to work out each winner's feeling first, Nemotron Ultra wrote slogans ("iron fixes the head better than
    scrolling"); shown the feed and asked for its next posts, "missed a week go monday missed a month go today"."""
    a = kit["ideas"]["angles"][angle]
    told = [x["post"] for x in a["models"] if a.get("own") or not FIRST_PERSON.search(x["post"])]  # shown "I need an emotional support gargoyle", 16 of Dreadr's 24 drafts said "my"
    feed = random.Random(seed).sample(told, len(told))  # another order each pitch, so no one post leads them all
    own = best_in(kit, angle)[:BAR]
    ends = " Every one of them is only the question, with nothing in front of it, and ends in a question mark." if a.get("question") else ""
    return f"""This is a Threads account's feed. Every one of these did many times its usual numbers:

{chr(10).join([*map(one, own), *map(one, feed)])}

Now the same account writes only for these people: {kit['audience']}

{a['what']} {a['why']}

Write the next {n} posts in the feed. They sound like the same person typed them on a phone: the same length, the same bluntness, plain spoken words, whole thoughts. True for most of these people. {a.get('style', 'No metaphors, no wordplay, no poetry, no "it is not this, it is that", no slogan built from two matching halves, no advice column.')} {'Every one of them is a yes to this: ' + a['test'] + ' ' if a.get('test') else ''}Each is about something different, and no two open the same way or are built on the same sentence.
{OWN if a.get('own') else 'The account is no one person, so a post with I, me, my, we or our in it is thrown away. '}{ONE_TO_THREE.get(a.get('most'), '')}At most {longest(kit, angle)} words{', ' + a['voice'] if a.get('voice') else ', with normal capitals and punctuation'}. No hashtags, emoji, dashes, semicolons or links. Never ask for a follow, a share or a comment, never name a product, never mention AI.
{bullets(kit['musts'])}

Already written, so none of yours is about the same thing:
{bullets([one(w) for w in [*written, *avoid[:40]]])}

Those are of other kinds too. Every one of yours is only this: {a['what']}{ends}

Return only a JSON array of objects: {{"observation": "the post"}}"""

def fields(kit: dict, a: dict | None = None) -> str:
    """The post's fields in a writer's JSON. An account that posts no lists gets no list field (12-27: handed one, the
    writers put the lines of Dreadr's longer facts in it and every one was cut as a list). A puzzle carries its answer,
    never posted (12-28: the fact-checker called 7 of Wayfindr's puzzles unsure, having no answer to check)."""
    answer = ', "answer": "the one answer and the rule that gives it; never posted"' if (a or {}).get("answer") else ""
    if kit["lists"]:
        return '"observation": "the post, or a list\'s opening line", "list": ["one entry each, for a list; empty otherwise"]' + answer
    return '"observation": "the post, its lines split by a new line"' + answer


def examples(kit: dict, angle: str) -> str:
    if best := best_in(kit, angle)[:BAR]:
        return f"This account's own posts in this format that reached the most people. Match their length, rhythm and the kind of turn they take; never reuse a subject:\n{bullets(best)}"
    return "This account has no measured post in this format yet: its rules and top posts above set the bar."


def first(ask, order: list[str], prompt: str, parse, log=print, what: str = "writer", until: float = float("inf"),
          own: float = 0.0) -> tuple[str, list]:
    """The first writer in `order` whose answer parses to something. For up to `own` seconds the first writer alone is
    asked, again every BUSY_WAIT_S while Google only turns its calls away (models.Unlucky): those say nothing about the next
    call. A busy or failing writer hands the work on to the
    next at once (12-19: NVIDIA said busy all morning while Gemini, Groq and Requesty sat free). When none answers and any
    was only busy, the work waits its turn and goes round again (12-19: with Gemini resting, 123 pitches gave up after two
    minutes and most new concepts were never written). When every writer with room has its slots taken by our own work,
    the work queues for the first such writer's next free slot instead of going round again (12-22)."""
    last: Exception | None = None
    alone = min(until, time.monotonic() + own)
    while time.monotonic() < alone:
        try:
            got = parse(ask(order[0], prompt, rounds=1))
            if got:
                return order[0], got
            break
        except M.Unlucky as e:
            last = e
            time.sleep(M.BUSY_WAIT_S)
        except Exception as e:
            last = e
            break
    for round_ in range(TURNS_WAITED):
        if time.monotonic() > until:
            raise RuntimeError(f"out of time: {str(last)[:200]}")
        busy, full = False, []
        for w in order:
            try:
                got = parse(ask(w, prompt, rounds=1))
                if got:
                    return w, got
                last = RuntimeError(f"{w}: nothing usable")
            except M.Full as e:
                last, busy = e, True
                full.append(w)
                continue
            except Exception as e:
                last, busy = e, busy or isinstance(e, M.Busy)
            log(f"{what} {w}: {last}")
        if full:
            try:
                got = parse(ask(full[0], prompt, until=until))  # queues for a slot, never past the deadline
                if got:
                    return full[0], got
                last = RuntimeError(f"{full[0]}: nothing usable")
            except Exception as e:
                last = e
            log(f"{what} {full[0]}: {last}")
            continue
        if not busy:
            break
        # Google turning one call away says nothing about the next, so that wait never grows (12-26: 37 of 221 Gemma calls
        # were answered, and pins spent most of their time in waits of a minute)
        time.sleep(M.BUSY_WAIT_S if isinstance(last, M.Unlucky) else min(WAIT_MAX_S, M.BUSY_WAIT_S * 2 ** round_))
    raise RuntimeError(str(last)[:300])


def punch_prompt(kit: dict, misses: list[dict], avoid: list[str]) -> str:
    near = "\n".join(f'{n + 1}. ({c["angle"]}) {one(text(c))}' for n, c in enumerate(misses))
    formats = "\n".join(f"The format {name}. {kit['ideas']['angles'][name]['what']}\n{fmt(kit['ideas']['angles'][name])}" for name in dict.fromkeys(c["angle"] for c in misses))
    return f"""You punch up Threads posts for {kit['project']}. Each draft below nearly made it: it scored just under the posts that did best.

Who reads them:
{kit['audience']}

The goal of every post: {GOAL}

These did best, this account's own and the niche's. They are the bar:
{bullets(tops(kit)[:2 * BAR])}

{formats}
What the owner wants:
{bullets(kit['ideas']['taste'])}

What makes one right for this account:
{bullets(kit['criteria'])}

Every post:
{craft(kit, max((kit['ideas']['angles'][c['angle']] for c in misses), key=lambda x: x.get('most', 2)))}
{bullets(kit['musts'])}

Already posted or made, so never again:
{json.dumps(avoid[:80], ensure_ascii=False)}

The near misses:
{near}

Rewrite each one twice so it sits beside the posts that did best: shorter, the turn sharper and in the last words, the same subject or a better one in the same format, every rule of its format kept. Return only a JSON array of objects:
{{"from": the near miss's number, {fields(kit, {"answer": any(kit["ideas"]["angles"][c["angle"]].get("answer") for c in misses)})}}}"""


def sentences(line: str) -> int:
    """The sentences in a line, quoted speech counting as part of the one around it."""
    return len([x for x in SENTENCE.split(QUOTED.sub("Q", line.strip())) if x.strip()])


def problems(kit: dict, card: dict, avoid: list[str]) -> list[str]:
    ideas = kit["ideas"]
    if not (isinstance(card.get("observation"), str) and card["observation"].strip()):
        return ["has no observation"]
    if card.get("angle") not in ideas["angles"]:
        return ["not one of the account's formats"]
    if not isinstance(card.get("list", []), list):
        return ["list is not a list"]
    said, out = text(card), []
    if entries(card) and not kit["lists"]:
        out.append("a list; this account posts single lines")
    if not entries(card) and PROMISES.search(card["observation"]):
        out.append("promises a list but has none")
    n, cap = len(card["observation"].split()), longest(kit, card["angle"])
    if n > cap:  # the free writers padded with scenes (12-18, "At 8:15 in a Buenos Aires bakery..."); the owner keeps short lines
        out.append(f"too long: {n} words, the most here is {cap}")
    cap = longest_entry(ideas["angles"][card["angle"]])
    if long := [e for e in entries(card) if len(e.split()) > cap]:
        out.append(f"a list entry is over {cap} words: {long[0][:60]}")
    voiced = GLOSSED.sub(" ", said) if "spanish" in ideas.get("fields", {}) else said
    if FIRST_PERSON.search(ROMAN.sub(" ", LETTERS.sub(" ", voiced))):  # quoted speech too (12-25, the owner: "no I, me or anything like that")
        out.append("says I, me or my")
    if typed(kit) and FLIPS.search(said):
        out.append("sets up what it is not to say what it is")
    if typed(kit) and HALVES.search(said):
        out.append("is built from two matching halves")
    if typed(kit) and ideas["angles"].get(card.get("angle"), {}).get("question") and "?" not in said:
        out.append("asks nothing")
    if ";" in said:
        out.append("has a semicolon")
    a = ideas["angles"][card["angle"]]
    got, want, most = sentences(card["observation"]), a.get("sentences"), a.get("most", 2)
    if want and got != want:
        out.append(f"is {got} sentences; this format is {want}")
    elif got > most:
        out.append(f"is {got} sentences; the most here is {most}")
    if REQUESTS.search(QUOTED.sub(" ", card["observation"])):
        out.append("is a request")
    if hit := CITED.search(said):
        out.append(f"cites a figure or study: {hit[0]}")
    out += [f"uses '{w}'" for w in [*WORN, *ideas.get("overused", [])] if w in said.lower()]
    out += T.problems(kit, said)
    for s in ideas.get("sets", []):  # Stellr: a list for every house or sign names each one, in order
        if re.search(s["when"], card["observation"], re.I) and [e.split(":")[0].strip() for e in entries(card)] != s["starts"]:
            out.append(f"must list {', '.join(s['starts'])}, in that order, one line each")
    if a.get("answer") and not str(card.get("answer", "")).strip():
        out.append("a puzzle without its answer")
    # 12-28: "Number series: ... What comes next?" shares most words with every other series, so a puzzle repeats only when
    # one holds the other word for word (the clock puzzle came back without the hook line it was posted under)
    same = (lambda x, y: (u := " ".join(re.findall(r"[a-z0-9']+", x.lower()))) in (v := " ".join(re.findall(r"[a-z0-9']+", str(y).lower()))) or v in u) if a.get("answer") else close
    if hit := next((y for y in avoid if same(card["observation"], y)), None):
        out.append(f"repeats: {hit[:80]}")
    return out


_cache_lock = threading.Lock()


def vectors(ask, texts: list[str]) -> np.ndarray:
    """Unit vectors for texts, cached on disk: the owner's lines are embedded once, not every run."""
    with _cache_lock:
        cache = json.loads(CACHE.read_text()) if CACHE.is_file() else {}
    key = lambda t: hashlib.sha1(f"{EMBEDDER}\n{t}".encode()).hexdigest()
    missing = list(dict.fromkeys(t for t in texts if key(t) not in cache))
    for i in range(0, len(missing), EMBED_BATCH):
        part = missing[i:i + EMBED_BATCH]
        cache.update({key(t): v for t, v in zip(part, ask.embed(part))})
    if missing:
        with _cache_lock:
            CACHE.parent.mkdir(parents=True, exist_ok=True)
            CACHE.write_text(json.dumps({**(json.loads(CACHE.read_text()) if CACHE.is_file() else {}), **cache}))
    x = np.array([cache[key(t)] for t in texts], dtype=float)
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def fit(x: np.ndarray, kept: np.ndarray) -> dict:
    """Ridge on what performed (top +1, flop -1). Every line also gets the score of a model trained without it (exact
    leave-one-out), so `agree` counts the top-over-flop pairs ordered right on lines the model never saw. The bar is the
    leave-one-out score three in four of the top posts reach."""
    t, mid = np.where(kept, 1.0, -1.0), x.mean(axis=0)
    x = x - mid  # this embedder puts every short line close together; what sets them apart is how they differ from the average
    k = x @ x.T
    inv = np.linalg.inv(k + RIDGE * np.eye(len(t)))
    alpha = inv @ t
    hat = k @ inv
    loo = (k @ alpha - np.diag(hat) * t) / (1 - np.diag(hat))
    pos, neg = loo[kept], loo[~kept]
    agree = float(sum((p > n) + 0.5 * (p == n) for p in pos for n in neg))
    return {"w": x.T @ alpha, "mid": mid, "bar": float(np.quantile(pos, 0.25)), "agree": agree, "of": len(pos) * len(neg)}


def taste(kit: dict, ask) -> dict | None:
    """What performs as a model, or None while there are not both top posts and flops: drafts then go unjudged."""
    top, low = tops(kit), flops(kit)
    if not top or not low:
        return None
    lines = [*top, *low]
    x, n = vectors(ask, lines), len(top)
    return {**fit(x, np.arange(len(lines)) < n), "kept": x[:n], "lines": lines[:n]}


def scored(ask, model: dict | None, cards: list[dict]) -> None:
    if not cards:
        return
    if model is None:
        for c in cards:
            c["verdict"] = "unjudged"
        return
    x = vectors(ask, [text(c) for c in cards])
    s, near = (x - model["mid"]) @ model["w"], x @ model["kept"].T
    for c, v, n in zip(cards, s, near):
        if n.max() >= SAME:  # the taste model loves a copy
            c.update({"verdict": "cut", "checks": [f"rewords a top post: {one(model['lines'][int(n.argmax())])[:80]}"]})
            continue
        c.update({"score": round(float(v - model["bar"]), 3), "verdict": "kept" if v >= model["bar"] else "cut"})


def listen_prompt(kit: dict, real: list[str], staged: list[str], posts: list[str]) -> str:
    return f"""Posts real people typed on Threads:
{bullets(real)}

Posts a machine wrote to look like them:
{bullets(staged)}

The machine gives itself away: staged little scenes, clipped sentences set against each other, a neat twist, wording nobody says aloud, moments that don't quite make sense.

Score each post below 0 to 100: how surely did a real person type it? Judge the voice and whether the thing it says is real, never the topic. Use the whole range.
{chr(10).join(f"{i}. {one(p)}" for i, p in enumerate(posts, 1))}

Return only a JSON array, one object per post in order: [{{"n": 1, "score": 0}}]"""


def pairs(real: list[float], staged: list[float]) -> tuple[float, int]:
    return sum((a > b) + 0.5 * (a == b) for a in real for b in staged), len(real) * len(staged)


def listened(ask, kit: dict, cards: list[dict], seed: int, log=print, until: float = float("inf")) -> dict | None:
    """Scores drafts on whether a person could have typed them (12-30: asked how well a post would do, nearly every model put the
    trials' staged posts at about 80 and real posts with thousands of likes at about 55; asked who typed it, with
    examples of both, it told them apart). Real and staged posts it was not shown hide among the drafts: a listening that
    can't tell those apart is asked again, then with other examples. One format at a time: measured against the whole niche, it gave 10-40 of 100 to
    one-liners that did ten times their account's reach, and cut every draft that sounded like them. So half of the format's
    own winners are among its examples, the other half hide, and a draft is kept when it scores nearer to those winners than to
    the staged ones (their middle scores), or over the winners' lowest quarter. Returns how the hidden pairs came out; a draft nobody could score is cut."""
    def hear(angle: str, k: int, part: list[dict], draw: int = 1) -> tuple[float, int]:
        rng = random.Random(f"{seed}.{angle}.{k}.{draw}")
        a = kit["ideas"]["angles"][angle]
        won = [(to_you(p["post"]) if a.get("own") else "") or p["post"] for p in a["models"]]  # judged as its drafts are: turned to the reader
        niche = [p["post"] for p in kit["ideas"]["niche"] if reach(p) >= TOP_REACH and len(p["post"]) <= 260 and p["post"] not in won]
        won, niche = rng.sample(won, len(won)), rng.sample(niche, min(2 * HEARD, len(niche)))
        staged = rng.sample(kit["ideas"]["staged"], min(2 * HEARD, len(kit["ideas"]["staged"])))
        w, r, s = len(won) // 2, len(niche) // 2, len(staged) // 2
        hidden = [*((p, "won") for p in won[w:]), *((p, "niche") for p in niche[r:]), *((p, "staged") for p in staged[s:]),
                  *((text(c), i) for i, c in enumerate(part))]
        rng.shuffle(hidden)

        def parse(answer: str) -> list[dict]:
            got = {int(x["n"]): float(x["score"]) for x in drafts_in(answer, "score", (int, float)) if str(x.get("n", "")).isdigit()}
            if set(got) != set(range(1, len(hidden) + 1)):
                raise ValueError("the listener did not score every post")
            by = {"won": [], "niche": [], "staged": []}
            for i, (_, who) in enumerate(hidden, 1):
                by.setdefault(who, []).append(got[i])
            told, of = pairs(by["won"] + by["niche"], by["staged"])
            if told / of < HEARS:
                raise ValueError(f"the listener told {told:.0f} of {of} hidden pairs apart")
            return [by]

        try:
            _, (by,) = first(ask, LISTENERS, listen_prompt(kit, won[:w] + niche[:r], staged[:s], [p for p, _ in hidden]), parse, log, "listener", until)
        except RuntimeError as e:
            if draw < DRAWS and time.monotonic() < until:  # 12-31: one unlucky draw of examples lost Fluenetic a whole format
                return hear(angle, k, part, draw + 1)
            for c in part:
                c.update({"verdict": "cut", "checks": [f"nobody could tell if it reads as typed: {str(e)[:120]}"]})
            return 0.0, 0
        # 12-31: with the winners at 100 the middle fell at 83, over a third of the winners themselves, and "You make eye
        # contact with every crow just in case" was cut at 80: a draft above the winners' lowest quarter and the staged is kept
        middle = float(np.median(by["staged"]))
        bar_ = min((float(np.median(by["won"])) + middle) / 2, max(float(np.quantile(by["won"], 0.25)), middle))
        for i, c in enumerate(part):
            score = by[i][0] - bar_
            c.update({"score": round(score / 100, 3), "verdict": "kept" if score >= 0 else "cut"})
            if score < 0:
                c["checks"] = [f"reads as staged: {by[i][0]:.0f} of 100, the bar is {bar_:.0f}"]
        return pairs(by["won"] + by["niche"], by["staged"])

    of_angle = {a: [c for c in cards if c["angle"] == a] for a in dict.fromkeys(c["angle"] for c in cards)}
    parts = [(a, k, cs[k:k + PER_LISTEN]) for a, cs in of_angle.items() for k in range(0, len(cs), PER_LISTEN)]
    with ThreadPoolExecutor(max(1, len(parts))) as ex:
        told = list(ex.map(lambda p: hear(*p), parts))
    won, of = sum(w for w, _ in told), sum(n for _, n in told)
    return {"agree": won, "of": of} if of else None


def test_prompt(question: str, posts: list[str]) -> str:
    return f"""For each Threads post, answer one question with yes or no. Answer only the question; whether the post is good does not matter.

{question}

{chr(10).join(f"{i}. {one(p)}" for i, p in enumerate(posts, 1))}

Return only a JSON array, one object per post in order: [{{"n": 1, "say": "yes"}}]"""


def tested(ask, kit: dict, cards: list[dict], seed: int, log=print, until: float = float("inf")) -> None:
    """Cuts the drafts that are not what their format is. 12-30: asked which posts they would send on, two strict judges
    turned down 24 of 26 real winners and passed the trials' old lines, so taste is never asked. Asked a plain question
    about what a post does (the format's `test`), the same model said yes to 58 of 70 winners and to 1 of 40 of REDLOCK's
    old lines. The format's own winners hide among the drafts, and an answer that turns down over a third of them is asked again, and then cuts nothing."""
    rng = random.Random(seed)

    def judge(angle: str) -> None:
        a, part = kit["ideas"]["angles"][angle], [c for c in cards if c["angle"] == angle]
        posts = [*((x["post"], None) for x in a["models"]), *((text(c), c) for c in part)]
        rng_ = random.Random(rng.random())
        rng_.shuffle(posts)

        def parse(answer: str) -> list[dict]:
            got = {int(x["n"]): x["say"].strip().lower() == "yes" for x in drafts_in(answer, "say") if str(x.get("n", "")).isdigit()}
            if set(got) != set(range(1, len(posts) + 1)):
                raise ValueError("the test did not answer for every post")
            won = [got[i] for i, (_, c) in enumerate(posts, 1) if c is None]
            if sum(won) < PASSES * len(won):
                raise ValueError(f"the test passed {sum(won)} of {len(won)} posts that did well")
            return [got]

        try:
            _, (got,) = first(ask, LISTENERS, test_prompt(a["test"], [p for p, _ in posts]), parse, log, "test", until)
        except RuntimeError as e:  # its answer is worth nothing, so it cuts nothing: every draft here already read as typed
            log(f"test: {angle} went untested: {str(e)[:120]}")  # 12-31: 71 jokes of IQuest and Fluenetic were lost in one trial
            return
        for i, (_, c) in enumerate(posts, 1):
            if c is not None and not got[i]:
                c.update({"verdict": "cut", "checks": [f"not what its format is: {a['test'][:120]}"]})

    angles = list(dict.fromkeys(c["angle"] for c in cards if kit["ideas"]["angles"][c["angle"]].get("test")))  # a question has none: whether it is one needs no judge
    with ThreadPoolExecutor(max(1, len(angles))) as ex:
        list(ex.map(judge, angles))


def checked(kit: dict, drafted: list[dict], avoid: list[str], seen: list[str], rewrites: tuple[str, ...] = ()) -> list[dict]:
    """Each draft's rule breaks, a repeat of anything posted, made or already passed among them. A punch-up never repeats
    the near miss it rewrites (`rewrites`, in order: its line), which was cut and never goes out (12-29: 24 of 48 punch-ups
    were cut as repeats of their own near miss)."""
    cards = []
    for i, c in enumerate(drafted):
        if c.get("verdict") == "failed":
            cards.append(c)
            continue
        why = problems(kit, c, [*avoid, *(s for s in seen if not rewrites or s != rewrites[i])])
        if not why:
            seen.append(c["observation"])
        cards.append({**c, "checks": why, "verdict": "cut" if why else "judging"})
    return cards


def ideas(kit: dict, avoid: list[str], ask, writers: list[str], lessons: list[str], seed: int = 0, lately=(), log=print,
          until: float = float("inf")) -> dict:
    """Pitch in each format the kit writes in, check, score on what performs, punch up the drafts just under the bar,
    score again. Every draft comes back with its checks, score and verdict (kept first, best first), and how well the
    taste model tells top posts from flops. No pitch or punch-up starts or waits for a writer after `until`."""
    real = typed(kit)
    model = None if real else taste(kit, ask)
    avoid = [*avoid, *(p["post"] for p in kit["ideas"]["niche"]), *(x["post"] for a in kit["ideas"]["angles"].values() for x in a.get("models", []))]
    fmts = formats(kit)

    def draft(k: int, w: str, a: str, before: list[str]) -> list[dict]:
        if kit["ideas"]["angles"][a].get("built") == "series":  # built and proven in code, never pitched (series.py)
            return [{**c, "id": f"code_{k}_{i}", "angle": a, "writer": "code"} for i, c in enumerate(SR.build(random.Random(seed + k), PER_CALL))]
        order = writers[writers.index(w):] + writers[:writers.index(w)]  # its own writer first, then whoever is free
        try:
            prompt = typed_prompt(kit, a, avoid, PER_FEED, before, seed + k) if real else write_prompt(kit, a, avoid, list(lately), PER_CALL, lessons_for(lessons, k), before)

            def posts(answer: str) -> list[dict]:
                got = drafts_in(answer)
                if real and kit["ideas"]["angles"][a].get("own"):
                    got = [{**c, "observation": to_you(c["observation"]) or c["observation"]} for c in got]
                if real and kit["ideas"]["angles"][a].get("question") and sum("?" in c["observation"] for c in got) * 2 < len(got):  # 12-31: 23 of IQuest's 36 asked nothing
                    raise ValueError("asked for questions, it wrote statements")
                return got

            w, got = first(ask, order, prompt, posts, log, until=until, own=OWN_WAIT_S)
            return [{**c, "id": f"{M.lab(w)}{writers.index(w)}_{k}_{i}", "angle": a, "writer": w} for i, c in enumerate(got)]
        except Exception as e:
            return [{"id": f"pitch {k}", "angle": a, "writer": w, "verdict": "failed", "why": [str(e)[:300]]}]

    # The formats pitch together in rounds, each round told everything the rounds before drafted in every format (12-29:
    # with Gemma down, Nemotron wrote a format's pitches from the same prompt and 27 drafts were cut as repeats of each
    # other; told only its own format's, it still wrote the other formats' lines, 25 of REDLOCK's 52 repeats).
    drafted: list[dict] = []
    for j in range(len(writers) if real else PITCHERS):
        before = [text(c) for c in drafted if "observation" in c]
        with ThreadPoolExecutor(max(1, len(fmts))) as ex:
            drafted += [c for batch in ex.map(lambda i: draft(i * max(PITCHERS, len(writers)) + j, writers[(i + j) % len(writers)], fmts[i], before), range(len(fmts)))
                        for c in batch]
    seen: list[str] = []
    cards = checked(kit, drafted, avoid, seen)
    rank = {"kept": 0, "unjudged": 1, "cut": 2, "failed": 3}
    in_order = lambda: sorted(cards, key=lambda c: (rank[c["verdict"]], -c.get("score", -99)))
    if real:  # drafts are cheap and a rewrite adds the polish that gives a staged post away, so none is punched up
        judging = [c for c in cards if c["verdict"] == "judging"]
        for c in judging:
            if c.get("built"):
                c.update({"verdict": "kept", "score": 0.0})
        pitched = [c for c in judging if not c.get("built")]
        told = listened(ask, kit, pitched, seed, log, until)
        tested(ask, kit, [c for c in pitched if c["verdict"] == "kept"], seed, log, until)
        dressed(ask, kit, cards, log, until)
        return {"ideas": in_order(), "calibration": told}
    scored(ask, model, [c for c in cards if c["verdict"] == "judging"])

    # a built puzzle is never rewritten: its answer is proven for the series as built
    misses = sorted([c for c in cards if c["verdict"] == "cut" and "score" in c and not c.get("built")], key=lambda c: -c["score"])[:PUNCH]
    if misses:
        def rewrites(answer: str) -> list[dict]:
            return [c for c in drafts_in(answer) if str(c.get("from", "")).isdigit() and 1 <= int(c["from"]) <= len(misses)]

        try:
            w, got = first(ask, writers, punch_prompt(kit, misses, avoid), rewrites, log, "punch-up", until)
            punched = [{**c, "id": f"punch_{i}", "angle": misses[int(c["from"]) - 1]["angle"], "writer": w,
                        "from": text(misses[int(c["from"]) - 1])}
                       for i, c in enumerate(got)]
            own = tuple(misses[int(c["from"]) - 1]["observation"] for c in got)
        except RuntimeError:
            punched, own = [], ()
        more = checked(kit, punched, avoid, seen, own)
        scored(ask, model, [c for c in more if c["verdict"] == "judging"])
        cards += more

    dressed(ask, kit, cards, log, until)
    return {"ideas": in_order(),
            "calibration": {"agree": model["agree"], "of": model["of"]} if model else None}


def dressed(ask, kit: dict, cards: list[dict], log=print, until: float = float("inf")) -> None:
    """Gives each kept post in a format with `designs` the shop's design whose wearer would say it, its picture going out
    beside it (12-28, the owner: "research how ecommerce merch stores use threads to get the traffic to their shop"), and
    cuts a post no design fits. The writers are never shown the designs: told to name one, they strained for a line about it
    and then named any (12-31: "Spite is the only reason the laundry got folded today" beside Murder Podcasts)."""
    part = [c for c in cards if c["verdict"] == "kept" and kit["ideas"]["angles"][c["angle"]].get("designs")]
    if not part:
        return
    by = {d["name"].casefold(): d for d in kit["designs"]}

    def parse(answer: str) -> list[dict]:
        got = {int(x["n"]): x["shirt"].strip().casefold() for x in drafts_in(answer, "shirt") if str(x.get("n", "")).isdigit()}
        if set(got) != set(range(1, len(part) + 1)) or not set(got.values()) <= {*by, "none"}:
            raise ValueError("the shirts did not match every post")
        return [got]

    try:
        _, (got,) = first(ask, LISTENERS, shirt_prompt([text(c) for c in part], kit["designs"]), parse, log, "shirts", until)
    except RuntimeError as e:
        got, why = {}, f"no shirt could be matched: {str(e)[:120]}"
    else:
        why = "not for one of the shop's designs"
    for i, c in enumerate(part, 1):
        if d := by.get(got.get(i, "")):
            c.update({"design": d["name"], "picture": d["picture"]})
        else:
            c.update({"verdict": "cut", "checks": [why]})


def shirt_prompt(posts: list[str], designs: list[dict]) -> str:
    return f"""Match each Threads post to a shirt. The post goes out beside a picture of the shirt, so the two must make sense together at first sight: both about the same thing (horror films, tarot, cryptids, podcasts, spite, bad sleep, black clothes, Halloween), or the shirt is the joke's punchline. A post about films or shows suits a shirt of somebody watching one, a post about Halloween or its decorations a skeleton, a post about podcasts somebody listening. A post that only shares a gloomy mood with a shirt, or a card it never mentions, gets "none".

The shirts:
{bullets([f"{d['name']}: {d['shows']}" for d in designs])}

The posts:
{chr(10).join(f"{i}. {one(p)}" for i, p in enumerate(posts, 1))}

Return only a JSON array, one object per post in order: {{"n": the post's number, "shirt": "the shirt's name, or none"}}"""


def record(kit: dict, angle: str) -> tuple[int, int]:
    """A format's measured posts that reached at least the account's median views, and its measured posts."""
    mid, ps = median(kit), measured(kit, angle)
    return sum(beat(p, mid) for p in ps), len(ps)


def proven(kit: dict, angle: str) -> bool:
    won, n = record(kit, angle)
    return (won + 1) / (n + 2) >= PROVEN


def formats(kit: dict) -> list[str]:
    """The formats GodsEye writes in, while their own posts keep reaching people."""
    return [a for a in kit["ideas"]["angles"] if proven(kit, a)]


def tics(card: dict) -> set[str]:
    return {k for k, r in TICS.items() if r.search(text(card))}


def distinct(card: dict, subject: set[str]) -> set[str]:
    """A post's distinctive words: five letters or more, no contraction, and not the account's own subject."""
    return {w for w in words(text(card)) if len(w) >= 5 and "'" not in w and w not in subject}


def subject(kit: dict) -> set[str]:
    """The words of the account's own subject (who reads it, what it wants, its angles), which every post may share."""
    a = kit["ideas"]["angles"]
    return words(" ".join([kit["audience"], *kit["criteria"], *a, *(x["what"] for x in a.values())]))


def names(card: dict, lower: set[str]) -> set[str]:
    """The names in a post: capitalised words never written in lower case anywhere in the batch (Feynman, Tuesday)."""
    return {w.lower() for w in re.findall(r"\b[A-Z][a-z][A-Za-z'-]*", text(card))} - lower


PRONOUNS = set("you your you're yours they them their we us our he she his her".split())


def overlap(a: dict, b: dict, about: set[str]) -> bool:
    """Half the words of the shorter post are in the other (12-23: "The brain knows the word. The tongue is just too
    lazy" beside "Your brain knows the Spanish word. Your tongue just hasn't met it yet")."""
    x, y = (words(text(c)) - about - PRONOUNS for c in (a, b))
    return bool(x and y) and len(x & y) / min(len(x), len(y)) >= 0.5


def opening(card: dict) -> tuple[str, ...]:
    """A post's first three words, or a question's first four ("What is the" opens half of them: held to three, 22 kept
    questions filled 2 of Dreadr's 12 slots, 12-31)."""
    return tuple(re.findall(r"[a-z']+", text(card).lower())[:4 if "?" in text(card) else 3])


def best(cards: list[dict], n: int, verdicts=("kept",), cap: int | None = None, about: set[str] | None = None,
         before: list[dict] = ()) -> list[dict]:
    """The n best-scored drafts with one of `verdicts`, taking the angles in turn so a batch never leans on one, at most
    `cap` from one angle, and each turn of phrase in TICS once beside what the batch has already (`before`). Given the
    account's subject words (`about`), a batch is also one post per name, each other distinctive word in at most ECHO
    posts, and no post sharing half its words with another (12-23: two posts each on Feynman's safes, Prusiner's prions
    and the tongue that lags the brain passed the editor)."""
    by: dict[str, list[dict]] = {}
    for c in sorted(cards, key=lambda c: -c.get("score", -99)):
        if c["verdict"] in verdicts and ("score" in c or c["verdict"] == "unjudged"):
            by.setdefault(c["angle"], []).append(c)
    out: list[dict] = []
    lower = {w for c in [*cards, *before] for w in re.findall(r"\b[a-z][a-z'-]+", text(c))} if about is not None else set()

    def worn(c: dict) -> bool:
        # a built puzzle is one by construction (series.py) and shares only its frame and letters with the others (12-30:
        # trial 23 kept four, and the frame's "comes" and the letters' overlap showed one)
        batch = [x for x in [*before, *out] if not x.get("built")]
        if c.get("writer") in TYPISTS and opening(c) in map(opening, batch):  # 12-31: a third of Empyr's kept lines opened "You are allowed to"
            return True
        if tics(c) & set().union(*map(tics, batch)) or c.get("design") and any(x.get("design") == c["design"] for x in batch):
            return True
        if about is None or c.get("built"):
            return False
        echoed = Counter(w for x in batch for w in distinct(x, about))
        taken = set().union(*(names(x, lower) for x in batch))
        return (any(echoed[w] >= ECHO for w in distinct(c, about)) or bool((names(c, lower) - about) & taken)
                or any(overlap(c, x, about) for x in batch))

    while len(out) < n and any(by.values()):
        for a in list(by):
            while by[a] and worn(by[a][0]):
                by[a].pop(0)
            if by[a] and len(out) < n:
                out.append(by[a].pop(0))
                if cap is not None and sum(x["angle"] == a for x in out) >= cap:
                    by[a] = []
    return out


def numbered(cards: list[dict], answers: bool = False, kit: dict | None = None) -> str:
    return "\n".join(f"{i}. {one(text(c))}{hidden(c) if answers else ''}{beside(c, kit)}" for i, c in enumerate(cards, 1))


def beside(card: dict, kit: dict | None) -> str:
    """The design a shop's post goes out beside, for the readers: on Threads they see it with the line."""
    d = next((d for d in (kit or {}).get("designs", []) if d["name"] == card.get("design")), None)
    return f"\n   (posted with a picture of the shirt: {d['shows']})" if d else ""


def hidden(card: dict) -> str:
    """A puzzle's answer, for the fact-checker; the readers see only the post."""
    return f"\n   (its answer, never posted: {card['answer']})" if card.get("answer") else ""


def facts_prompt(cards: list[dict], kit: dict | None = None) -> str:
    must = f"\nEvery post must also hold to this account's rules of fact:\n{bullets(kit['musts'])}\n" if kit and kit.get("musts") else ""
    return f"""You fact-check a Threads account before it posts. These are its next posts, numbered, best first:

{numbered(cards, answers=True)}
{must}
Read every claim word for word: who did what to whom, which way round, in which work, how many. For each post decide:
- "true": every claim of fact in it is right, or it is plainly a joke, a what-if, an opinion, or a worked example told
  about roles (you, a buyer, the lender, a founder) with round numbers: that is how deals work, not a news story, so judge
  only whether the rule it shows is right and never ask who it happened to (12-27 and 12-28: every Empyr rule was called
  unsure for naming no company); or it is a puzzle whose hidden answer follows from one clean rule that no other answer
  fits as well: work the puzzle out yourself before you judge it. A question to the reader that states no fact has nothing
  to check and is true (12-29: "Which Spanish word makes your brain stop at full speed?" was called unsure for naming no
  word). A mistake the post tells as a mistake (you say carpeta (folder) to mean carpet) claims only the meaning in its
  brackets: judge that, never the wrong meaning the mistake gives it (12-29: carpeta and grosería were called false for it).
- "false": a claim in it is wrong, or it states a guess about a real person's or company's motive as fact, or it is a
  puzzle whose hidden answer is wrong or shares its rule with another answer. Say what is right.
- "unsure": it states a specific fact (a person, company, deal, date, number, plot or event) you can't confirm, or tells a
  real event as true without naming who or where it was (12-25: "the twin applied for a passport in his brother's name").
Then, for a post you call true that names a real person, company, event, study, law, place or number, or claims how the
brain, the body or intelligence tests work (12-28: "high IQ scores often come from the person who takes the longest to
answer" named nothing and was never looked up), give the words to search Wikipedia for to prove it; leave it empty for a
joke, a what-if, an opinion, an everyday moment, a puzzle, a word's meaning or a worked example of a deal (12-28: Wikipedia
searches for deal terms found women's suffrage and database keys).
Return only a JSON array with one object per post, in order:
{{"n": the post's number, "check": "true" or "false" or "unsure", "why": "what is right, or what you can't confirm; empty when true", "look_up": "a Wikipedia search, or empty"}}"""


def bar(kit: dict | None) -> str:
    """The account's bar for the reader: the posts that reached the most people here and the ones that reached almost
    nobody (12-23: Nemotron read "Doubt compounds at 400% APR; the first what-if bankrupts the saint" as clear)."""
    top, low = (tops(kit)[:BAR], flops(kit)[:BAR]) if kit else ([], [])
    return ("\n\nPosts like these reached the most people:\n" + bullets(top) + "\n\nand posts like these reached almost nobody:\n"
            + bullets(low) + "\n\nHold its next posts to that bar.") if top and low else ""


def reader_prompt(cards: list[dict], kit: dict | None = None) -> str:
    """The stranger is one of the people the account's site sells to, never anyone at all (12-28: 14 of Dreadr's tarot-card
    posts were lost on a reader who had never seen a deck, and every Spanish expression was flat to one learning none)."""
    who = (f"one of the people this account is for, scrolling Threads: {kit['audience']} You have never seen this account, and you know only what someone like that knows."
           if kit else "a stranger scrolling Threads: a sharp 22-year-old in a first job. You have never seen this account.")
    return f"""You are {who} These are its next posts, numbered, best first:

{numbered(cards, kit=kit)}{bar(kit)}

First sort the posts by the point they make: posts that make the same claim or the same joke, even in other words or with one detail swapped (a limp for a spasm, Monday for Friday), share one point. A point is one claim about one thing, never a topic or a shape: this account posts in set formats, so posts in the same shape about different things (two different words mixed up, two different situations given the same card, two different objects' names, two different puzzles) are different points; two posts about the same situation that say different things are two points, and a true story or fact about a different person, event, place or thing is its own point. Then, for each post, say in plain words what it means and decide:
- "clear": you knew at once what it means, and it made you stop: a surprise, a laugh, a wince or dread.
- "lost": you had to guess or read it twice: it leans on something someone like you wouldn't know and the post doesn't explain (a term of art from finance, law, deals or science: EBITDA, add-back, peg, pro-rata; a coined term; a show, game, book, person or situation you weren't told about); a metaphor you have to decode; a sentence that does not read as English (two clauses run together, a word missing); or its parts don't add up once read (who does what, and why it follows).
- "flat": you got it and would scroll on: a slogan or poster line, something everyone already knows, a pun, a second half that is the first thing anyone would think of, or the point of a line this account already posted (below), in other words.
Return only a JSON array with one object per point, every post in exactly one point, points in the order of their first post:
{{"point": "the point in plain words", "posts": [{{"n": a post's number, "means": "what it means, in plain words", "check": "clear" or "lost" or "flat", "why": "one short sentence; empty when clear"}}]}}"""


def posted_in(kit: dict | None, angle: str) -> list[str]:
    return [p["text"] for p in (kit or {}).get("posted", []) if p.get("pattern") == angle][:POSTED]


def repeat_prompt(cards: list[dict], kit: dict | None) -> str:
    """The posts, all in formats this account already posted in, under those posts; "" for none (12-25: twelve of 57 shown
    posts said a kept line again in other words, and both strangers called them clear)."""
    if not cards:
        return ""
    by: dict[str, list[int]] = {}
    for n, c in enumerate(cards, 1):
        by.setdefault(c["angle"], []).append(n)
    each = "\n\n".join(f"Already posted on this angle:\n{bullets(posted_in(kit, a))}\nNew posts:\n"
                        + "\n".join(f"{n}. {one(text(cards[n - 1]))}" for n in ns) for a, ns in by.items())
    return f"""You keep a Threads account from saying the same thing twice. The account's new posts are numbered, under the lines it already posted on the same angle.

{each}

For each new post decide:
- "same": it makes the same claim or the same joke as one of the lines already posted, in other words, with other numbers or about another example of the same thing.
- "new": it says something none of them says, even about the same situation. A story or fact about a different person, event, place or thing is new, whatever its shape.
Return only a JSON array with one object per new post, in the posts' number order:
{{"n": the post's number, "check": "same" or "new", "as": "the line it repeats; empty when new"}}"""


def proof_prompt(cards: list[dict], found: list[str]) -> str:
    each = "\n\n".join(f"{i}. {one(text(c))}\nWikipedia:\n{f or '(nothing found)'}" for i, (c, f) in enumerate(zip(cards, found), 1))
    return f"""You check a Threads account's posts against Wikipedia before it posts. Under each post are the Wikipedia passages found for it.

{each}

For each post decide, reading every claim word for word (who, what, which way round, how many):
- A worked example told about you, a buyer, a lender or a company, with round numbers, only shows a rule: judge the rule or term it rests on (what the term means, how the clause or mechanism works) and never ask for its people, its numbers or its events, which no passage names (12-29: 38 of Empyr's posts were held back because Wikipedia never mentioned a $50k invoice or a $10M buyer, though it stated the clause each showed).
- "backed": the passages state every specific fact the post claims; for a worked example, the rule it shows.
- "wrong": the passages are about the same thing and contradict a claim. Say what they say.
- "not found": the passages don't state it, or are about something else.
Return only a JSON array with one object per post, in order:
{{"n": the post's number, "check": "backed" or "wrong" or "not found", "why": "what the passages say; empty when backed"}}"""


def fix_prompt(cards: list[dict], found: list[str], why: list[str]) -> str:
    each = "\n\n".join(f"{i}. {one(text(c))}\nThe checker: {w}\nWikipedia:\n{f}" for i, (c, f, w) in enumerate(zip(cards, found, why), 1))
    return f"""You correct a Threads account's posts so every fact in them is true. Under each post is what the checker found wrong and the Wikipedia passages found for it.

{each}

Rewrite each post so every specific fact it states is in its passages: correct or drop what they don't back. Keep its voice, its turn, its lines and its length, in plain words, no I or me, no dashes. If nothing worth posting is left, leave it empty.
Return only a JSON array with one object per post, in order:
{{"n": the post's number, "observation": "the corrected post, or empty"}}"""


def wiki(params: dict) -> dict:
    url = f"{WIKI}?{urllib.parse.urlencode({**params, 'format': 'json'})}"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=30) as r:
        return json.load(r)


def evidence(query: str, post: str) -> str:
    """The Wikipedia passages that share most words with a post, from the articles its search finds first."""
    def search(q: str) -> list[str]:
        return [h["title"] for h in wiki({"action": "query", "list": "search", "srsearch": q, "srlimit": ARTICLES})["query"]["search"]]

    # 12-23: a long search ("Paul Erdős homeless mathematician 1500 papers") finds nothing, where the name alone finds him;
    # 12-27: "Mozart Allegri Miserere transcription Sistine Chapel" finds nothing, where its first three words find the piece
    terms, titles = query.split(), []
    while terms and not (titles := search(" ".join(terms))):
        terms.pop()
    paras = []
    for t in titles:
        page = next(iter(wiki({"action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1, "titles": t})["query"]["pages"].values()))
        paras += [(t, p) for p in page.get("extract", "").split("\n") if len(p) > 80]
    want = words(post) | words(query)
    return "\n".join(f"[{t}] {p[:700]}" for t, p in sorted(paras, key=lambda tp: -len(words(tp[1]) & want))[:PASSAGES])


def reading(ask, writers: list[str], prompt: str, n: int, checks: tuple[str, ...], log, what: str, field: str = "check") -> tuple[str, dict[int, dict]]:
    """One reader's word on every post. An answer that leaves a post out is no answer: the next writer reads them all
    (fail closed)."""
    def parse(answer: str) -> dict[int, dict]:
        if field == "point":  # the stranger's points, each post read under the first post making it
            got = {}
            for g in drafts_in(answer, "point"):
                ps = sorted((p for p in g.get("posts", []) if isinstance(p, dict) and str(p.get("n", "")).isdigit()), key=lambda p: int(p["n"]))
                for k, p in enumerate(ps):
                    got[int(p["n"])] = {**p, "same_as": int(ps[0]["n"]) if k else 0}
        else:
            got = {int(c["n"]): c for c in drafts_in(answer, field) if str(c.get("n", "")).isdigit()}
        if set(got) != set(range(1, n + 1)) or any(c.get("check") not in checks for c in got.values()):
            raise ValueError(f"the {what} did not read every post")
        return got

    return first(ask, writers, prompt, parse, log, what)


def edit(ask, writers: list[str], cards: list[dict], log=print, look=evidence, before: list[dict] = (), kit: dict | None = None) -> list[dict]:
    """The finalists, best first, read by a fact-checker and by a stranger at once, and every named fact the
    fact-checker believes then proved on Wikipedia (12-23: models vouched for an invented unicycle ruling and a study
    told backwards). Cut: a false, unconfirmed or unproved claim; a post the stranger had to guess at or would scroll
    past; a later post making an earlier one's point, the posts the editor already passed (`before`) read first; a
    post saying again what this account already posted in its format.
    The stranger reads twice, on two models, held to the account's bar, and a post is clear only when both say so
    (12-23: one reader passed muddled metaphors). Every card read is marked `read`: kept or cut. Returns the posts
    Wikipedia didn't back, rewritten from its passages, for the next reading."""
    if not cards:
        return []
    b = len(before)
    everything = [*before, *cards]
    prompt = reader_prompt(everything, kit)
    # only posts in a format this account already posted in, read against those posts (12-28: handed "(nothing yet)",
    # the checker called 23 new REDLOCK posts repeats of themselves)
    kept_in = [i for i, c in enumerate(cards, 1) if posted_in(kit, c["angle"])]
    again = repeat_prompt([cards[i - 1] for i in kept_in], kit)
    with ThreadPoolExecutor(5) as ex:  # the second stranger starts halfway down the list, so the two read on different models
        # two fact-checkers on different models, a post true only when both say so (12-28: Gemma alone passed tasa as "tax")
        facts = ex.submit(reading, ask, writers, facts_prompt(cards, kit), len(cards), ("true", "false", "unsure"), log, "fact-checker")
        facts2 = ex.submit(reading, ask, writers[len(writers) // 2:] + writers[:len(writers) // 2], facts_prompt(cards, kit), len(cards), ("true", "false", "unsure"), log, "second fact-checker")
        reader = ex.submit(reading, ask, writers, prompt, b + len(cards), ("clear", "lost", "flat"), log, "reader", "point")
        second = ex.submit(reading, ask, writers[len(writers) // 2:] + writers[:len(writers) // 2], prompt, b + len(cards), ("clear", "lost", "flat"), log, "second reader", "point")
        repeats = ex.submit(reading, ask, writers, again, len(kept_in), ("same", "new"), log, "repeat checker") if again else None
        (fw, f), (fw2, f2), (rw, r), (rw2, r2) = facts.result(), facts2.result(), reader.result(), second.result()
        if fw2 == fw and len(writers) > 1:
            fw2, f2 = reading(ask, [w for w in writers if w != fw], facts_prompt(cards, kit), len(cards), ("true", "false", "unsure"), log, "second fact-checker")
        if rw2 == rw and len(writers) > 1:  # 12-27: Gemma turned away 95% of calls, and both strangers were Nemotron, lumping every fact into one point
            rw2, r2 = reading(ask, [w for w in writers if w != rw], prompt, b + len(cards), ("clear", "lost", "flat"), log, "second reader", "point")
        aw, said = repeats.result() if repeats else ("", {})
        said_again = {i: said[k] for k, i in enumerate(kept_in, 1)}
    r = {i: r[i + b] for i in range(1, len(cards) + 1)}
    fwho = {i: fw for i in f}
    for i in f:  # the second checker's doubt stands; its search proves a claim the first gave none for
        if f[i]["check"] == "true" and f2[i]["check"] != "true":
            f[i], fwho[i] = f2[i], fw2
        elif f[i]["check"] == "true" and not str(f[i].get("look_up") or "").strip():
            f[i] = {**f[i], "look_up": f2[i].get("look_up") or ""}
    for i, c in enumerate(cards, 1):  # a built series' answer is its rule's next term, proven in code (12-30: two
        if c.get("built"):            # fact-checkers called 5, 8, 13, 20, 29, then 40, false)
            f[i] = {"check": "true", "look_up": ""}
    r2 = {i: r2[i + b] for i in range(1, len(cards) + 1)}
    named = [i for i in range(1, len(cards) + 1) if f[i]["check"] == "true" and str(f[i].get("look_up") or "").strip()]
    proof, pw, found = {}, "", []
    if named:
        for i in named:
            try:
                found.append(look(str(f[i]["look_up"]), text(cards[i - 1])))
            except Exception as e:  # unproved is not shown
                log(f"wikipedia {f[i]['look_up']}: {e}")
                found.append("")
        pw, got = reading(ask, writers, proof_prompt([cards[i - 1] for i in named], found), len(named), ("backed", "wrong", "not found"), log, "proof")
        proof = {i: got[k] for k, i in enumerate(named, 1)}
    # a post shares an earlier one's point only when both strangers say so (12-27: one reader put Kant's daily walk under
    # Darwin and Lincoln's shared birth year, and every new fact in a format under its first)
    dup = {i: r[i]["same_as"] if r[i]["same_as"] and r2[i]["same_as"] else 0 for i in r}
    for i, c in enumerate(cards, 1):
        why = []
        if f[i]["check"] != "true":
            why.append((f"edit, {f[i]['check']}: {f[i].get('why') or 'a claim is untrue'}", fwho[i]))
        elif i in proof and proof[i]["check"] != "backed":
            why.append((f"edit, {proof[i]['check']} on Wikipedia: {proof[i].get('why') or f[i]['look_up']}", pw))
        if i in said_again and said_again[i]["check"] == "same":
            why.append((f"edit, says again: {str(said_again[i].get('as') or 'a line already posted')[:80]}", aw))
        if dup[i]:
            why.append((f"edit, same point as: {one(text(everything[dup[i] - 1]))[:80]}", rw))
        else:
            for x, xw in ((r[i], rw), (r2[i], rw2)):
                if x["check"] == "lost":
                    why.append((f"edit, lost on a stranger: {x.get('why') or x.get('means') or 'needs context the reader lacks'}", xw))
                    break
                if x["check"] == "flat" and not (kit and typed(kit)):  # readers call real posts flat (listened)
                    why.append((f"edit, flat: {x.get('why') or 'a stranger would scroll on'}", xw))
                    break
        c["read"] = "cut" if why else "kept"
        # what each reader said, on a kept post too (12-25: two untrue posts were shown and nothing told which check passed them)
        c["said"] = {"facts": f[i]["check"], **({"look_up": f[i]["look_up"], "proof": proof[i]["check"]} if i in proof else {}),
                     "readers": [r[i]["check"], r2[i]["check"]], **({"again": said_again[i]["check"]} if i in said_again else {})}
        if why:
            c["was"] = {"verdict": c["verdict"], **({"score": c.pop("score")} if "score" in c else {})}
            c.update({"verdict": "cut", "checks": [*c.get("checks", []), *(w for w, _ in why)], "editor": why[0][1]})
    # 12-23: a true story with one clause Wikipedia doesn't state (Perelman "moved back in with his mother") was lost
    # whole; the passages are in hand, so it is rewritten from them and read again
    wrong = [(k, i) for k, i in enumerate(named) if proof[i]["check"] != "backed" and found[k] and cards[i - 1]["read"] == "cut"
             and not dup[i] and r[i]["check"] == r2[i]["check"] == "clear" and not cards[i - 1].get("fixed")]
    if not wrong:
        return []

    def fixes(answer: str) -> dict[int, str]:
        return {int(x["n"]): str(x.get("observation") or "").strip() for x in drafts_in(answer) if str(x.get("n", "")).isdigit()}

    try:
        _, got = first(ask, writers, fix_prompt([cards[i - 1] for _, i in wrong], [found[k] for k, _ in wrong],
                                                [proof[i].get("why") or "not in the passages" for _, i in wrong]), fixes, log, "fixer")
    except RuntimeError:
        return []
    out = []
    for n, (_, i) in enumerate(wrong, 1):
        c = cards[i - 1]
        if got.get(n) and got[n] != text(c):
            out.append({**{k: v for k, v in c.items() if k not in ("read", "was", "checks", "editor", "list", "said")}, **c["was"], "id": f"{c['id']}_fixed",
                        "observation": got[n], "from": text(c), "fixed": True, "checks": []})
    return out


def vetted(ask, writers: list[str], cards: list[dict], n: int, batch, show, log=print, kit: dict | None = None, look=evidence,
           until: float = float("inf")) -> list[dict]:
    """The n posts `show` picks from the drafts the editor passed. Each reading takes `batch` of the drafts it has not
    read for the slots still empty, until n pass, READS readings are made or the clock passes `until`: a post nobody
    read is never shown. A post rewritten from Wikipedia joins the drafts once the code's checks pass it."""
    for k in range(READS):
        if time.monotonic() > until:
            log(f"editor: out of time after {k} readings")
            break
        t = time.monotonic()
        out = show([c for c in cards if c.get("read") == "kept"])
        todo = batch([c for c in cards if "read" not in c], n - len(out)) if len(out) < n else []
        if not todo:
            return out
        fixed = edit(ask, writers, todo, log, look, before=out, kit=kit)
        log(f"editor: reading {k + 1} of {len(todo)} drafts took {round(time.monotonic() - t)}s")
        if kit:
            fixed = [c for c in fixed if not problems(kit, c, [])]
        cards += fixed
    return show([c for c in cards if c.get("read") == "kept"])


def models() -> list[str]:
    return list(dict.fromkeys([*WRITERS, *TYPISTS, *LISTENERS, *READERS, *EDITORS]))


def writers_of(kit: dict) -> list[str]:
    return TYPISTS if typed(kit) else WRITERS


def editors_of(kit: dict) -> list[str]:
    return READERS if typed(kit) else EDITORS


def make_threads(client, job: dict, log=print) -> dict:
    p = job["payload"]
    kit = {**T.load_kit(str(p["project"])), "posted": list(p["posted"])}
    brief = p["brief"]
    if not formats(kit):
        return {"posts": [], "holds": [{"id": "angles", "why": ["no format whose posts still reach people"], "text": "", "writer": ""}], "drafts": 0}

    def run(ask) -> dict:
        start = time.monotonic()
        got = ideas(kit, [str(a) for a in brief["avoid"]], ask, writers_of(kit), [str(x) for x in p["lessons"]], seed=int(time.time()),
                    lately=[*brief.get("asks", []), *brief.get("notes", [])], log=log, until=start + DRAFT_BY)
        log(f"{p['project']}: {len(got['ideas'])} drafts in {round(time.monotonic() - start)}s")
        count, about = int(brief["count"]), subject(kit)
        posts = [{"id": c["id"], "text": text(c), "pattern": c["angle"], "writer": c["writer"], "score": c["score"], **{k: c[k] for k in ("picture", "html") if c.get(k)}}
                 for c in vetted(ask, editors_of(kit), got["ideas"], count, lambda todo, k: best(todo, 2 * k), lambda ok: best(ok, count, about=about), log, kit,
                                    until=start + EDIT_BY)]
        holds = [{"id": str(c.get("id")), "why": [*c.get("checks", []), *c.get("why", [])][:3] or [f"scored {c.get('score')} under the top posts' bar"],
                  "text": text(c) if c.get("observation") else "", "writer": c["writer"]}
                 for c in got["ideas"] if c["verdict"] in ("cut", "failed")][:20]
        return {"posts": posts, "holds": holds, "drafts": len(got["ideas"]), "calibration": got["calibration"]}

    return T.with_keys(client, job, models(), run, log)


def make_ideas(client, job: dict, log=print) -> dict:
    p = job["payload"]
    kit = {**T.load_kit(str(p["project"])), "posted": list(p["posted"])}

    def run(ask) -> dict:
        start = time.monotonic()
        got = ideas(kit, [str(a) for a in p.get("avoid", [])], ask, writers_of(kit), [str(x) for x in p["lessons"]], seed=int(time.time()), log=log,
                    until=start + DRAFT_BY)
        log(f"{p['project']}: {len(got['ideas'])} drafts in {round(time.monotonic() - start)}s")
        # the editor reads twice as many drafts as there are empty slots, so what it cuts is replaced by the next best. A trial
        # shows only what would be booked, kept posts (unjudged while a project has no record yet; 12-30: trial 22 showed 8
        # drafts the score had cut beside the kept ones, on a page that says what GodsEye would post by itself)
        marked, about = ("kept", "unjudged"), subject(kit)
        shown = [c["id"] for c in vetted(ask, editors_of(kit), got["ideas"], SHOWN, lambda todo, k: best(todo, 2 * k, marked),
                                         lambda ok: best(ok, SHOWN, marked, PER_ANGLE, about), log, kit, until=start + EDIT_BY)]
        writes = formats(kit)
        rec = [{"angle": a, "beat": record(kit, a)[0], "posted": record(kit, a)[1], "live": a in writes} for a in kit["ideas"]["angles"]]
        return {"writers": writers_of(kit), **got, "record": rec, "shown": shown, "kept": sum(c["verdict"] == "kept" for c in got["ideas"])}

    return T.with_keys(client, job, models(), run, log)
