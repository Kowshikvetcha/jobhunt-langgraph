"""HTML -> plain text for job descriptions (ported from jh/sources.py: html_to_text)."""

from __future__ import annotations

import re
from html import unescape

# The entities that make up nearly all of Greenhouse's double-escaped HTML.
# str.replace runs in C; html.unescape calls a Python function per entity,
# which profiled at ~4 million calls per discover run.
_COMMON_ENTITIES = (("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#39;", "'"))


def _fast_unescape(text: str) -> str:
    """Same result as html.unescape(text), much faster on entity-heavy input.

    The replaced characters (< > " ') cannot start a new entity, and "&amp;" is
    left to unescape(), so nothing is decoded twice ("&amp;lt;" -> "&lt;").
    """
    for entity, char in _COMMON_ENTITIES:
        text = text.replace(entity, char)
    return unescape(text) if "&" in text else text


def html_to_text(html: str) -> str:
    # Greenhouse returns entity-escaped HTML ("&lt;p&gt;..."): unescape first so the
    # tags become real tags, strip them, then unescape again for the text entities.
    h = _fast_unescape(html or "")
    h = re.sub(r"<br\s*/?>", "\n", h)
    h = re.sub(r"</(p|li|ul|ol|div|h\d|tr)>", "\n", h)
    text = unescape(re.sub(r"<[^>]+>", " ", h))
    text = re.sub(r"[ \t\xa0]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()
