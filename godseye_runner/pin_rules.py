"""What a pin's title and description must keep, whoever writes them. People find pins by searching, so a pin is named
after what they type, not after the hook that stops a scroll (12-25: fourteen Stellr reels under their hooks were shown
3 times; twelve pins named after a search were shown 296)."""
from __future__ import annotations

import re

LINK = re.compile(r"https?://|www\.", re.I)
FEED = re.compile(r"\b(comment|tag (a|your|someone|them)|follow for|link in bio)\b|👇", re.I)

RULES = """- title: 20 to 90 characters. Start with the words someone would type to find exactly this, then what it shows. Plain words, no emoji, no hashtags.
- description: one or two plain sentences, 40 to 300 characters, that name the topic again in other words people search, then 3 to 5 hashtags.
- Say only what the picture itself shows. Never ask for comments, tags or follows. No links, credits, sources or tool names."""


def problem(pin: dict) -> str | None:
    title, text = str(pin.get("title") or "").strip(), str(pin.get("description") or "").strip()
    if not 20 <= len(title) <= 90 or "#" in title:
        return "title"
    if not 40 <= len(text) <= 450 or not 3 <= text.count("#") <= 5:
        return "description"
    return "link or feed talk" if any(r.search(f"{title}\n{text}") for r in (LINK, FEED)) else None
