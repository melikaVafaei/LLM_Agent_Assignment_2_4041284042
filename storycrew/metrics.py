"""Deterministic measurements of a story (the Editor is given these, and guards use them)."""
import re
from collections import Counter

from .persian import count_words, norm, tokenize
from .schemas import StoryRequest

_LATIN = re.compile(r"[A-Za-z][A-Za-z'’\-]*")


def latin_tokens(text: str, req: StoryRequest) -> list[str]:
    """Latin-script words in a Persian story. Tokens present in the request itself
    (e.g. a Latin child name or a brand-like interest) are allowed."""
    fields = [req.name, req.favorite_character, req.theme, req.moral, req.setting, req.notes,
              *map(str, req.interests), *map(str, req.include_must)]
    allowed = {t.lower() for f in fields for t in _LATIN.findall(str(f))}
    return sorted({t for t in _LATIN.findall(text or "") if t.lower() not in allowed})


# (max age, longest sentence ~words, average-sentence-length limit used by the guard)
AGE_LIMITS = [(5, 8, 7.0), (7, 12, 10.0), (9, 15, 12.5), (99, 18, 15.0)]

_STOP = {norm(w) for w in (
    "که را در به از با این آن و یا هم اما تا بود شد بودند شدند کرد کردند می نمی برای بر همه هر یک خیلی هیچ "
    "دیگر بعد پیش وقتی چون اگر هنوز فقط حالا همان همین او من تو ما شما آنها خود خودش کنار روی توی پس باز "
    "دوباره است نیست باید شود کنم کنی کنیم کنید کنند شده بود دارد داشت گفت گفتند").split()}


def age_limits(age: int) -> tuple[int, float]:
    for max_age, longest, avg in AGE_LIMITS:
        if age <= max_age:
            return longest, avg
    return 18, 15.0


def story_stats(story: str, req: StoryRequest) -> dict:
    sents = [s for s in re.split(r"[.!؟?…\n]+", story or "") if s.strip()]
    lens = [count_words(s) for s in sents] or [0]
    n = norm(story)

    found = []
    for it in req.interests:
        parts = str(it).split()
        key = norm(parts[0]) if parts else ""
        for suf in ("های", "ها"):
            if key.endswith(suf) and len(key) > len(suf) + 2:
                key = key[: -len(suf)]
                break
        if key and key in n:
            found.append(it)

    name_n = norm(req.name)
    counts = Counter(t for t in tokenize(story) if len(t) >= 3 and t not in _STOP and t != name_n)
    longest, avg_limit = age_limits(req.age)
    return {
        "words": count_words(story),
        "sentences": len(lens),
        "avg_len": round(sum(lens) / len(lens), 1),
        "max_len": max(lens),
        "avg_limit": avg_limit,
        "longest_allowed": longest,
        "name_count": n.count(name_n),
        "interests_found": found,
        "interests_missing": [i for i in req.interests if i not in found],
        "avoid_hits": [t for t in req.avoid if norm(t) and norm(t) in n],
        "repeats": [(w, c) for w, c in counts.most_common(6) if c >= 4],
        "latin": latin_tokens(story, req),
    }


def format_stats(st: dict, req: StoryRequest) -> str:
    rep = ", ".join(f"{w}×{c}" for w, c in st["repeats"]) or "none"
    return (
        "AUTOMATIC MEASUREMENTS (computed by code — trust them):\n"
        f"- words: {st['words']} (required {req.lo}-{req.hi})\n"
        f"- sentences: {st['sentences']}, average {st['avg_len']} words/sentence (limit ~{st['avg_limit']}), "
        f"longest {st['max_len']} (max ~{st['longest_allowed']})\n"
        f"- child's name appears {st['name_count']} times\n"
        f"- interests found: {st['interests_found'] or '-'}; missing: {st['interests_missing'] or '-'}\n"
        f"- frequently repeated content words (≥4×, character names are fine): {rep}\n"
        f"- Latin-script words (must be none): {st['latin'] or 'none'}\n"
        f"- forbidden terms found literally: {st['avoid_hits'] or 'none'}"
    )
