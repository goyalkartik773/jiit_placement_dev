"""Query Normalization Module.

Normalizes whitespace, casing, contractions, and removes filler conversational noise
while strictly preserving database identifiers, session codes, and technical values.
"""

from __future__ import annotations

import re
import unicodedata


# Conversational prefixes to strip from student questions without changing intent
CONVERSATIONAL_PREFIXES = [
    re.compile(r"^(?:please\s+)?(?:can\s+you\s+)?(?:tell\s+me|show\s+me|give\s+me|list)\s+", re.IGNORECASE),
    re.compile(r"^(?:i\s+want\s+to\s+know|i\s+would\s+like\s+to\s+know|could\s+you\s+please\s+tell\s+me)\s+", re.IGNORECASE),
    re.compile(r"^(?:hey|hello|hi|chatbot|bot)[,\s]+", re.IGNORECASE),
]

CONTRACTIONS = {
    "what's": "what is",
    "where's": "where is",
    "how's": "how is",
    "there's": "there is",
    "can't": "can not",
    "won't": "will not",
    "don't": "do not",
    "didn't": "did not",
    "aren't": "are not",
    "isn't": "is not",
}

# Students type session codes with a hyphen, an en dash, an em dash (autocorrect),
# or a non-breaking hyphen. All of them mean the same separator.
DASH_CHARACTERS = "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe63\uff0d"


def normalize_dashes(text: str) -> str:
    """Replace every dash-like character with an ASCII hyphen-minus."""
    if not text:
        return ""
    table = {ord(ch): "-" for ch in DASH_CHARACTERS}
    return text.translate(table)


def normalize_query(query: str) -> str:
    """Normalize query text while preserving exact schema identifiers."""
    if not query:
        return ""

    # 1. Normalize unicode (NFKC folds full-width forms but NOT en/em dashes)
    text = unicodedata.normalize("NFKC", query)
    text = normalize_dashes(text).strip()

    # 2. Expand common contractions
    words = text.split()
    expanded_words = []
    for w in words:
        w_lower = w.lower()
        if w_lower in CONTRACTIONS:
            expanded_words.append(CONTRACTIONS[w_lower])
        else:
            expanded_words.append(w)
    text = " ".join(expanded_words)

    # 3. Collapse multiple spaces
    text = re.sub(r"\s+", " ", text).strip()

    # 4. Standardize punctuation at end (strip trailing ?, !, .)
    cleaned = text.rstrip("?!.;")

    # 5. Clean conversational noise if length allows
    stripped_text = cleaned
    for prefix in CONVERSATIONAL_PREFIXES:
        m = prefix.match(stripped_text)
        if m and len(stripped_text) - len(m.group(0)) > 8:
            stripped_text = stripped_text[len(m.group(0)):].strip()
            break

    # If stripped is too short, keep cleaned
    final_text = stripped_text if len(stripped_text) >= 4 else cleaned

    # Capitalize first letter cleanly
    if final_text:
        final_text = final_text[0].upper() + final_text[1:]

    return final_text
