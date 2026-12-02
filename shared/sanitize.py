"""Text sanitising shared by api/, agent/ and core/.

Frozen: change only with the whole team's agreement, and keep tests/test_security.py green.
"""
import re

# ASCII control chars, C1 controls, zero-width and bidirectional override characters.
# The last two groups are a common way to hide instructions inside pasted product text.
_CONTROL = re.compile(
    "[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f​-‏‪-‮⁦-⁩﻿]"
)
_SPACES = re.compile(r"[ \t]+")


def clean_text(value: str, max_len: int) -> str:
    """Remove control/invisible characters, collapse spaces, cap the length."""
    if not isinstance(value, str):
        return ""
    value = _CONTROL.sub(" ", value)
    value = _SPACES.sub(" ", value).strip()
    return value[:max_len]


def csv_safe(cell: object) -> str:
    """Neutralise spreadsheet formula injection for any value written to a CSV export."""
    text = "" if cell is None else str(cell)
    if text[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def fts_query(text: str, max_tokens: int = 32) -> str:
    """Turn free text into a safe SQLite FTS5 MATCH expression.

    Only alphanumeric tokens survive, each one quoted, so user text can never inject
    FTS operators (NEAR, *, column filters) or break the query syntax.
    """
    tokens = re.findall(r"[a-z0-9]{2,}", text.lower())
    unique = list(dict.fromkeys(tokens))[:max_tokens]
    return " OR ".join(f'"{t}"' for t in unique)
