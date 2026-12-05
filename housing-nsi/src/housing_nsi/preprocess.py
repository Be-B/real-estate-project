"""Step ② preprocessing (protocol §4 ②; BOK ¶12).

BOK removes reporter names, outlet information, tip-off notices, copyright lines and links from
the body so the models react to economic content, not boilerplate. Our body is the first 200
characters of the article, where the byline is most concentrated.
"""

from __future__ import annotations

import re

_BRACKET_BYLINE = re.compile(
    r"[\[\(【<]\s*[^\[\]\(\)【】<>]{0,40}?(?:기자|특파원|=)[^\[\]\(\)【】<>]{0,40}[\]\)】>]\s*"
)
_NAME_BYLINE = re.compile(r"[가-힣]{2,4}\s?(?:선임|수석)?\s?(?:기자|특파원)\s?=\s?")
_TRAILING_BYLINE = re.compile(r"\s*[가-힣]{2,4}\s?(?:기자|특파원)\s*$")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_URL = re.compile(r"(?:https?://|www\.)\S+")
_COPYRIGHT = re.compile(r"(?:무단\s?전재|재배포\s?금지|ⓒ|©|Copyright)[^.\n]*", re.IGNORECASE)
_CAPTION = re.compile(r"[\(\[](?:사진|그래픽|자료|출처|제공)\s?[=:]?[^)\]]{0,30}[\)\]]")
_TIP = re.compile(r"(?:기사\s?제보|제보\s?[:=])\s?\S*")
_BULLETS = re.compile(r"[▶◆■●▲△▷◇□※☞]")
_SPACE = re.compile(r"\s+")


def clean_text(text: str | None) -> str:
    """Remove bylines, e-mails, links, copyright/tip-off notices and caption markers."""
    if not text:
        return ""
    out = str(text)
    out = _BRACKET_BYLINE.sub("", out)
    out = _NAME_BYLINE.sub("", out)
    for pattern in (_EMAIL, _URL, _COPYRIGHT, _CAPTION, _TIP, _BULLETS):
        out = pattern.sub(" ", out)
    out = _TRAILING_BYLINE.sub("", out)
    return _SPACE.sub(" ", out).strip()


def model_text(title: str, excerpt: str) -> str:
    """The unit every classifier and the annotator sees: cleaned title + cleaned excerpt."""
    return f"{clean_text(title)} {clean_text(excerpt)}".strip()


def normalize_title(title: str) -> str:
    """Key for duplicate-title matching (spaces and punctuation ignored)."""
    return re.sub(r"[\W_]+", "", str(title)).casefold()
