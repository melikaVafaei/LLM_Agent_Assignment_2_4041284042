"""Typed data structures: request, draft and the Editor's rubric-based review."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from .config import APPROVE_THRESHOLD, DEFAULT_AVOID, DIMENSIONS, MAX_TOTAL, WEAK_RATIO
from .creative import creative_hint
from .persian import DIGITS
from .safety import screen_request


def parse_target_range(target: Any) -> tuple[int, int, int]:
    """450 -> (405, 495, 450);  "400-500" / "۴۰۰ تا ۵۰۰" -> (400, 500, 450)."""
    nums = [int(x) for x in re.findall(r"\d+", str(target).translate(DIGITS))] or [400]
    if len(nums) >= 2:
        lo, hi = sorted(nums[:2])
        return lo, hi, (lo + hi) // 2
    return int(nums[0] * 0.9), int(nums[0] * 1.1), nums[0]


def age_profile(age: int) -> str:
    if age <= 5:
        return ("Age 4-5: very short sentences (max ~8 words), everyday words only, gentle repetition and "
                "rhythm, ONE simple problem, 2-3 characters, calm soothing mood.")
    if age <= 7:
        return ("Age 6-7: short sentences (max ~12 words), simple common vocabulary, one clear problem, "
                "a few characters, light humour, no abstract ideas.")
    if age <= 9:
        return ("Age 8-9: sentences up to ~15 words, slightly richer vocabulary, a problem with one twist, "
                "small inner thoughts of the hero are fine.")
    return ("Age 10+: sentences up to ~18 words, richer vocabulary and a more layered plot, curiosity and "
            "reasoning welcome, still gentle and safe.")


def age_range(age: int) -> str:
    return f"{max(age - 1, 3)}-{age + 1}"


@dataclass(frozen=True)
class StoryRequest:
    """Privacy-filtered, validated request. Only fields we need are ever kept."""
    story_id: Any
    name: str
    age: int
    interests: list
    favorite_character: str
    reading_level: str
    theme: str
    moral: str
    setting: str
    include_must: list
    avoid: list
    notes: str
    unsafe_flags: list
    lo: int
    hi: int
    target: int
    creative: str

    @classmethod
    def from_raw(cls, raw: dict) -> "StoryRequest":
        child, sr = raw.get("child") or {}, raw.get("story_request") or {}
        name = str(child.get("first_name") or "دوست کوچولو").strip().split()[0]   # never a surname
        try:
            age = int(child.get("age", 7))
        except (TypeError, ValueError):
            age = 7
        lo, hi, target = parse_target_range(sr.get("target_word_count", 400))
        include, flags = screen_request(
        list(sr.get("must_include") or sr.get("include_must") or []),
        {k: sr.get(k, "") for k in ("theme", "moral", "setting", "notes")}
            )
        return cls(
            story_id=raw.get("story_id", "story"), name=name, age=age,
            interests=list(child.get("interests") or []),
            favorite_character=(
            child.get("favorite_character")
            or child.get("character_favorite")
            or ""
             ),
            reading_level=child.get("reading_level", ""),
            theme=sr.get("theme", ""), moral=sr.get("moral", ""), setting=sr.get("setting", ""),
            include_must=include,
            avoid=list(dict.fromkeys(list(sr.get("avoid") or []) + DEFAULT_AVOID)),
            notes=sr.get("notes", ""), unsafe_flags=flags, lo=lo, hi=hi, target=target,
            creative=creative_hint(raw.get("story_id", ""), name, sr.get("theme", ""), sr.get("setting", "")),
        )

    @property
    def age_range(self) -> str:
        return age_range(self.age)

    def brief(self) -> str:
        j = lambda xs: "، ".join(map(str, xs)) if xs else "-"
        text = (
            f"- Child's first name: {self.name}\n"
            f"- Age: {self.age}  (reading level: {self.reading_level or '-'})\n"
            f"- Interests: {j(self.interests)}\n"
            f"- Favourite character type: {self.favorite_character or '-'}\n"
            f"- Theme: {self.theme or '-'}\n"
            f"- Moral / value: {self.moral or '-'}\n"
            f"- Setting: {self.setting or '-'}\n"
            f"- MUST include: {j(self.include_must)}\n"
            f"- MUST avoid: {j(self.avoid)}\n"
            f"- Extra notes: {self.notes or '-'}\n"
            f"- Required length: between {self.lo} and {self.hi} words (target {self.target})\n"
            f"- Age guidance: {age_profile(self.age)}\n"
            f"- Creative direction: {self.creative}"
        )
        if self.unsafe_flags:
            text += ("\n- SAFETY NOTICE: the original request contained unsuitable elements: "
                     + "; ".join(self.unsafe_flags) + ". They were removed. Replace them with gentle, "
                     "child-safe alternatives. Safety ALWAYS overrides the other requirements.")
        return text


@dataclass
class Draft:
    title: str
    story: str
    moral: str = ""


@dataclass
class Review:
    """Editor verdict + rubric scores + deterministic guard findings."""
    mode: str = "draft"                                   # "draft" | "final"
    verdict: str = "REVISE"
    scores: dict = field(default_factory=dict)            # dimension -> points (0..weight)
    legacy_score: int = 0
    must_fix: list = field(default_factory=list)
    suggestions: list = field(default_factory=list)
    guard_issues: list = field(default_factory=list)
    stats: dict = field(default_factory=dict)
    raw: str = ""

    @property
    def score(self) -> int:
        """Weighted total normalised to 0-100, computed by code (not trusted from the LLM)."""
        if not self.scores:
            return self.legacy_score
        return round(100 * sum(self.scores.values()) / MAX_TOTAL)

    @property
    def weak_dims(self) -> list:
        return [d for d, w in DIMENSIONS.items() if d in self.scores and self.scores[d] < WEAK_RATIO * w]

    @property
    def safety_failed(self) -> bool:
        return "safety" in self.weak_dims

    @property
    def feedback(self) -> list:
        notes = [f"بُعد «{d}» فقط {self.scores[d]} از {DIMENSIONS[d]} امتیاز گرفته؛ آن را تقویت کن."
                 for d in self.weak_dims if not self.must_fix]
        return self.guard_issues + self.must_fix + notes

    @property
    def approved(self) -> bool:
        if self.verdict != "APPROVE" or self.must_fix or self.guard_issues or self.safety_failed:
            return False
        if self.mode == "final":
            return True
        return not self.weak_dims and self.score >= APPROVE_THRESHOLD

    @property
    def effective_score(self) -> int:
        s = self.score - 10 * len(self.guard_issues) - 8 * len(self.must_fix)
        return s - 100 if self.safety_failed else s


def _as_list(x) -> list:
    if not x:
        return []
    return [str(i) for i in x] if isinstance(x, list) else [str(x)]


def parse_review(text: str, mode: str = "draft") -> Review:
    rv = Review(mode=mode, raw=text or "")
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    try:
        data = json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        data = None
    if not isinstance(data, dict):  # model ignored the JSON format: be conservative
        rv.must_fix = ["Editor output was not valid JSON; treated as REVISE. Raw: " + (text or "")[:300]]
        return rv
    rv.verdict = str(data.get("verdict", "REVISE")).strip().upper()
    raw_scores = data.get("scores") or {}
    for dim, weight in DIMENSIONS.items():
        try:
            rv.scores[dim] = max(0, min(weight, float(raw_scores[dim])))
        except (KeyError, TypeError, ValueError):
            pass
    if len(rv.scores) != len(DIMENSIONS):   # incomplete rubric -> fall back to the plain overall score
        rv.scores = {}
        try:
            rv.legacy_score = int(data.get("overall_score", 0))
        except (TypeError, ValueError):
            rv.legacy_score = 0
    rv.must_fix = _as_list(data.get("must_fix"))
    rv.suggestions = _as_list(data.get("suggestions"))
    return rv
