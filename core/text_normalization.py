"""Shared Persian/Arabic text normalization helpers.

Keep this deliberately conservative: normalize common Arabic keyboard variants
and ZWNJ without changing punctuation or collapsing ordinary whitespace.
"""


def normalize_persian_text(value, *, lowercase=True, strip=True):
    """Normalize Arabic Yeh/Kaf and zero-width non-joiners in user text.

    ``lowercase=False`` preserves case for callers that apply ``casefold`` or
    need display-oriented text. ``None`` and other false-y values normalize to
    an empty string, matching the historical service implementations.
    """
    text = str(value or "")
    text = text.replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ")
    if strip:
        text = text.strip()
    return text.lower() if lowercase else text
