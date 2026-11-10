from __future__ import annotations

import html
import re


def html_zu_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style|head).*?</\1>", " ", raw)
    raw = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</li>", "\n", raw)
    raw = re.sub(r"<[^>]+>", " ", raw)
    raw = html.unescape(raw)
    raw = re.sub(r"[ \t ]+", " ", raw)
    return re.sub(r"\n\s*\n+", "\n\n", raw).strip()


def kuerzen(text: str, laenge: int) -> str:
    text = text or ""
    return text if len(text) <= laenge else text[: laenge - 1].rstrip() + "…"


_MD = [
    (re.compile(r"\*\*(.+?)\*\*"), r"\1"),
    (re.compile(r"(?<!\w)\*(.+?)\*(?!\w)"), r"\1"),
    (re.compile(r"`([^`]+)`"), r"\1"),
    (re.compile(r"^#{1,6}\s*", re.M), ""),
    (re.compile(r"^\s*[-*•]\s+", re.M), ""),
    (re.compile(r"\[([^\]]+)\]\((https?://[^)]+)\)"), r"\1"),
]


def fuer_sprache(text: str) -> str:
    """Entfernt Markdown-Reste, damit Siri und die Brille nichts Komisches vorlesen."""
    for pattern, ersatz in _MD:
        text = pattern.sub(ersatz, text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()
