"""Persian text utilities: normalisation, tokenisation, typography repair."""
import re

ZWNJ = "\u200c"
_CHARS = str.maketrans({"ي": "ی", "ك": "ک", "ى": "ی"})
DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_LETTER = "\u0600-\u06FF"


def norm(s: str) -> str:
    """Canonical form for matching: unify Arabic/Persian letters, drop spaces and ZWNJ."""
    return re.sub(rf"[{ZWNJ}\s]+", "", (s or "").translate(_CHARS))


def count_words(text: str) -> int:
    return len(re.findall(r"\S+", text or ""))


def tokenize(text: str) -> list[str]:
    return [norm(t) for t in re.findall(rf"[{_LETTER}{ZWNJ}]+", text or "") if norm(t)]


def fix_typography(text: str) -> str:
    """Deterministic repair of the most common LLM typography errors in Persian."""
    t = (text or "").translate(_CHARS)
    t = re.sub(rf"\b(ن?می)[ \t]+(?=[{_LETTER}])", lambda m: m.group(1) + ZWNJ, t)      # می کرد -> می‌کرد
    t = re.sub(rf"(?<=[{_LETTER}])[ \t]+(ها|های|هایی)\b", ZWNJ + r"\1", t)             # آن ها -> آن‌ها
    t = re.sub(r"[ \t]+([،؛:؟!.])", r"\1", t)                                          # no space before marks
    t = re.sub(r"([،؛؟])(?=[^\s»)\]\"'])", r"\1 ", t)                                   # space after marks
    t = re.sub(rf"([.!])(?=[{_LETTER}])", r"\1 ", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()
