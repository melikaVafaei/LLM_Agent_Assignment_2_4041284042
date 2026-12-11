"""Offline tests with a replay client (no API key, no network).
Run with `pytest -q` or `python tests/test_pipeline.py`."""
import asyncio
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from autogen_ext.models.replay import ReplayChatCompletionClient

from storycrew.persian import count_words, fix_typography
from storycrew.pipeline import run_pipeline
from storycrew.safety import find_unsafe
from storycrew.schemas import StoryRequest, parse_review, parse_target_range

RAW = {
    "story_id": "mock_01",
    "child": {"first_name": "آراد کریمی", "age": 7, "interests": ["فضا"], "last_name": "SECRET",
              "address": "SECRET", "character_favorite": "ربات مهربان", "reading_level": "ابتدایی"},
    "story_request": {"theme": "دوستی", "moral": "کمک خواستن خوب است", "setting": "ایستگاه فضایی",
                      "target_word_count": "20-40", "include_must": ["دایناسور کوچک"], "avoid": ["مرگ"]},
}


def draft(text, title="آراد و دایناسور", moral="کمک خواستن نشانه ضعف نیست"):
    return f"<title>{title}</title><story>{text}</story><moral>{moral}</moral>"


PLAN = "<plan>characters: آراد، چرخک. beats: 5.</plan>"
SHORT = draft("آراد در ایستگاه فضایی بود.")
LONG_SENT = draft("آراد در ایستگاه فضایی با ربات مهربان و یک دایناسور کوچک دوست شد و بعد همه با هم رفتند و "
                  "یک جعبه سنگین را پیدا کردند و آن را باز کردند و خوشحال شدند و بازی کردند.")
GOOD_TXT = ("آراد در ایستگاه فضایی بود. ربات مهربان و دایناسور کوچک کنارش بودند. جعبه‌ای سنگین راه را بسته "
            "بود. آراد کمک خواست. با هم جعبه را کنار زدند. همه خوشحال شدند.")
GOOD = draft(GOOD_TXT)
NARR_TXT = GOOD_TXT.replace("آراد کمک خواست.", "آراد گفت: «کمکم می‌کنید؟»")
NARR = f"<title>آراد و دایناسور</title><story>{NARR_TXT}</story>"

STRONG = {"personalization": 18, "requirements": 14, "coherence": 14, "age_fit": 14, "safety": 10,
          "creativity": 8, "language": 5}                       # 83/90 -> 92
WEAK = {**STRONG, "personalization": 8, "requirements": 7}      # blocks approval


def editor(verdict="APPROVE", scores=STRONG, must_fix=(), suggestions=()):
    return json.dumps({"verdict": verdict, "scores": scores, "must_fix": list(must_fix),
                       "suggestions": list(suggestions)}, ensure_ascii=False)


OK = editor(suggestions=["واژه «بزرگ» تکرار شده؛ از «درشت» استفاده کن."])
NO = editor("REVISE", WEAK, must_fix=["دایناسور کوچک در بند دوم نیست؛ اضافه کن."])


def run(replies, max_rev=2):
    client = ReplayChatCompletionClient(replies)
    with tempfile.TemporaryDirectory() as d:
        log = Path(d) / "log.md"
        res = asyncio.run(run_pipeline(RAW, client, log_path=log, max_revisions=max_rev))
        return res, log.read_text(encoding="utf-8")


# ----------------------------------------------------------------- units ----
def test_target_range_and_digits():
    assert parse_target_range(450) == (405, 495, 450)
    assert parse_target_range("۴۰۰ تا ۵۰۰")[:2] == (400, 500)
    assert count_words(GOOD_TXT) >= 20


def test_safety_is_word_based():
    assert find_unsafe("جنگل رنگارنگ") == [] and "جنگ" in find_unsafe("یک جنگ بزرگ")


def test_request_privacy_and_safety_screening():
    r = StoryRequest.from_raw({"child": {"first_name": "دانیال رضایی", "age": 6},
                               "story_request": {"include_must": ["صحنه کشتن", "دایناسور مهربان"],
                                                 "setting": "جنگل"}})
    assert r.name == "دانیال" and r.include_must == ["دایناسور مهربان"] and len(r.unsafe_flags) == 1
    assert "SAFETY NOTICE" in r.brief() and "رضایی" not in r.brief()


def test_creative_hint_is_deterministic_and_varies():
    mk = lambda i, n: StoryRequest.from_raw({"story_id": i, "child": {"first_name": n, "age": 7},
                                             "story_request": {"theme": "t"}}).creative
    assert mk("a", "x") == mk("a", "x") and len({mk(str(i), "x") for i in range(12)}) > 3


def test_typography_repair():
    assert fix_typography("او می کرد و نمی خواست ،آن ها") == "او می‌کرد و نمی‌خواست، آن‌ها"


def test_review_scoring_is_computed_by_code():
    rv = parse_review(editor(scores=STRONG))
    assert rv.score == 92 and rv.approved
    rv = parse_review(editor(scores=WEAK))
    assert not rv.approved and set(rv.weak_dims) == {"personalization", "requirements"}
    assert any("personalization" in f or "شخصی" in f or "بُعد" in f for f in rv.feedback)
    assert not parse_review(editor(scores={**STRONG, "safety": 5})).approved
    assert not parse_review("not json").approved


# -------------------------------------------------------------- pipeline ----
def test_length_guard_forces_revision_and_polish_reaches_storyteller():
    res, log = run([PLAN, SHORT, OK, GOOD, OK, NARR, OK])
    assert "needs revision" in log and "APPROVED by Editor" in log
    assert res.output["story"] == NARR_TXT and "POLISH NOTES" in log and "درشت" in log
    assert res.output["age_range"] == "6-8" and list(res.output) == [
        "story_id", "title", "story", "moral", "age_range"]
    assert res.meta["revisions"] == 1 and res.meta["used_storyteller"] and res.meta["planned"]
    assert "SECRET" not in log and "کریمی" not in log


def test_sentence_length_guard():
    res, log = run([PLAN, LONG_SENT, OK, GOOD, OK, NARR, OK])
    assert "میانگین طول جمله" in log and res.output["story"] == NARR_TXT


def test_weak_rubric_dimensions_block_approval_and_cap_is_respected():
    res, log = run([PLAN, GOOD, NO, GOOD, NO, GOOD, NO, NARR, OK])
    assert log.count("needs revision") == 2 and "No approval" in log
    assert res.output["story"] == NARR_TXT


def test_storyteller_rejected_twice_falls_back_to_approved_draft():
    res, log = run([PLAN, GOOD, OK, NARR, NO, NARR, NO])
    assert res.output["story"] == GOOD_TXT and "Using the Editor-approved draft" in log


def test_planning_failure_is_not_fatal():
    res, log = run([GOOD, OK, NARR, OK])     # first call (plan) gets the draft text: no <plan> tag
    assert res.output["story"] in (NARR_TXT, GOOD_TXT)


def test_api_failures_degrade_gracefully():
    res, log = run([PLAN, GOOD])
    assert res.output["story"] == GOOD_TXT and "Editor unavailable" in log
    res, log = run([PLAN, GOOD, OK])
    assert res.output["story"] == GOOD_TXT and "Storyteller stage failed" in log


def test_latin_script_guard():
    from storycrew.metrics import latin_tokens
    req = StoryRequest.from_raw({"child": {"first_name": "Sam", "age": 7, "interests": ["LEGO"]},
                                 "story_request": {}})
    assert latin_tokens("سام و Sam با LEGO بازی کردند", req) == []          # allowed: from the request
    assert latin_tokens("او یک robot دید", req) == ["robot"]
    LATIN = draft(GOOD_TXT.replace("ربات", "robot"))
    res, log = run([PLAN, LATIN, OK, GOOD, OK, NARR, OK])
    assert "حروف یا واژه‌های لاتین" in log and res.output["story"] == NARR_TXT


class _Flaky:
    """Fake agent: fails with a 429 first, then answers."""
    name = "Fake"

    def __init__(self, errors):
        self.errors, self.calls = list(errors), 0

    async def on_reset(self, token):
        pass

    async def run(self, task):
        self.calls += 1
        if self.errors:
            raise self.errors.pop(0)
        from types import SimpleNamespace as NS
        return NS(messages=[NS(content="ok")])


class _Http429(Exception):
    status_code = 429


def test_transient_errors_are_retried_but_real_errors_are_not():
    import os
    from storycrew.pipeline import _ask
    from storycrew.tracing import Trace
    os.environ["RETRY_BASE_DELAY"] = "0"
    a = _Flaky([_Http429("rate limit"), _Http429("rate limit")])
    assert asyncio.run(_ask(a, "t", Trace(None), "x")) == "ok" and a.calls == 3
    b = _Flaky([ValueError("bad request")])
    try:
        asyncio.run(_ask(b, "t", Trace(None), "x"))
        raise AssertionError("should have raised")
    except ValueError:
        assert b.calls == 1


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok  ", t.__name__)
    print(f"ALL {len(tests)} TESTS PASSED")
