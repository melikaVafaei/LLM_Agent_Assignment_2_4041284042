"""Self-check a generated output against its input: contract + measurable quality criteria.

    python tools/check_output.py examples/input_01.json examples/output_01.json
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from storycrew.metrics import story_stats                  # noqa: E402
from storycrew.schemas import StoryRequest                 # noqa: E402

KEYS = ["story_id", "title", "story", "moral", "age_range"]


def check(inp_path, out_path) -> tuple[list[str], dict]:
    raw = json.loads(Path(inp_path).read_text(encoding="utf-8-sig"))
    out = json.loads(Path(out_path).read_text(encoding="utf-8"))
    req = StoryRequest.from_raw(raw)
    st = story_stats(out.get("story", ""), req)
    problems = []
    if list(out.keys()) != KEYS:
        problems.append(f"keys must be exactly {KEYS}, got {list(out.keys())}")
    if out.get("story_id") != raw.get("story_id"):
        problems.append("story_id differs from the input")
    for k in ("title", "story", "moral"):
        if not str(out.get(k, "")).strip():
            problems.append(f"{k} is empty")
    if out.get("age_range") != req.age_range:
        problems.append(f"age_range {out.get('age_range')} != {req.age_range}")
    if not req.lo <= st["words"] <= req.hi:
        problems.append(f"length {st['words']} outside {req.lo}-{req.hi}")
    if st["name_count"] == 0:
        problems.append("child's name missing")
    if req.interests and len(st["interests_missing"]) == len(req.interests):
        problems.append("no interest appears in the story")
    if st["avg_len"] > st["avg_limit"]:
        problems.append(f"sentences too long for the age: avg {st['avg_len']} > {st['avg_limit']}")
    if st["latin"]:
        problems.append(f"Latin-script words in the story: {st['latin']}")
    if st["avoid_hits"]:
        problems.append(f"forbidden terms present: {st['avoid_hits']}")
    return problems, {**st, "range": f"{req.lo}-{req.hi}"}


if __name__ == "__main__":
    probs, st = check(sys.argv[1], sys.argv[2])
    print(f"  words={st['words']} (need {st['range']})  avg_sentence={st['avg_len']}  "
          f"name×{st['name_count']}  interests={st['interests_found']}  repeats={st['repeats']}")
    print("  PASS" if not probs else "  FAIL: " + "; ".join(probs))
    sys.exit(1 if probs else 0)
