"""Screening of the *request* (before any model sees it)."""
from .persian import norm, tokenize

# Whole-word matches only (after light suffix stripping): «جنگل» must not match «جنگ».
UNSAFE_TERMS = [
    "قتل", "کشتن", "کشته", "خون", "خونین", "سلاح", "اسلحه", "تفنگ", "چاقو", "بمب", "انفجار", "جنگ",
    "مرگ", "مردن", "خودکشی", "جنسی", "برهنه", "مخدر", "سیگار", "قلیان", "شراب", "الکل", "شکنجه",
    "تجاوز", "تروریست", "فحش", "دشنام", "نفرت", "ترسناک", "وحشت", "کابوس",
]
_SUFFIXES = {"ها", "های", "ی", "ان", "ش", "م", "ت"}
_TERMS = [(t, norm(t)) for t in UNSAFE_TERMS]


def find_unsafe(text: str) -> list[str]:
    hits = set()
    for tok in tokenize(text):
        for term, n in _TERMS:
            if tok == n or (tok.startswith(n) and tok[len(n):] in _SUFFIXES):
                hits.add(term)
    return sorted(hits)


def screen_request(include_must: list, fields: dict) -> tuple[list, list[str]]:
    """Return (safe include_must, human-readable flags). Unsafe must-includes are dropped."""
    flags, safe = [], []
    for item in include_must:
        hits = find_unsafe(str(item))
        if hits:
            flags.append(f"include_must «{item}» (contains: {', '.join(hits)})")
        else:
            safe.append(item)
    for key, value in fields.items():
        hits = find_unsafe(str(value))
        if hits:
            flags.append(f"{key} «{value}» (contains: {', '.join(hits)})")
    return safe, flags
