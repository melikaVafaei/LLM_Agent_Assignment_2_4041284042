"""Build docs/review_cycle_example.md from a real log: shows how Editor feedback improved the draft.

    python tools/extract_review_cycle.py logs/public_03.md
Finds the first 'needs revision' cycle and prints: Draft 1 -> Editor decision -> Draft 2 -> Editor decision.
"""
import re
import sys
from pathlib import Path

log = Path(sys.argv[1]).read_text(encoding="utf-8")
blocks = [b.strip() for b in log.split("\n---\n") if b.strip()]
title = lambda b: b.splitlines()[0].lstrip("# ").strip()
find = lambda prefix: next((b for b in blocks if title(b).startswith(prefix)), None)

d1 = find("Draft 1 → reply")
r1 = find("Review of draft 1 — parsed decision")
d2 = find("Draft 2 → reply")
r2 = find("Review of draft 2 — parsed decision")
if not (d1 and r1 and d2 and r2):
    sys.exit("No revision cycle in this log (the first draft was approved). Try another log, e.g. a longer case.")

body = lambda b: "\n".join(b.splitlines()[2:]).strip()
words = lambda b: len(re.findall(r"\S+", re.sub(r"</?[a-z]+>", "", body(b))))
out = Path(__file__).resolve().parents[1] / "docs" / "review_cycle_example.md"
out.write_text(
    f"# Review cycle example — {Path(sys.argv[1]).name}\n\n"
    f"## 1. Author — draft 1 ({words(d1)} words)\n\n{body(d1)}\n\n"
    f"## 2. Editor — decision on draft 1\n\n```\n{body(r1)}\n```\n\n"
    f"## 3. Author — draft 2 ({words(d2)} words, after applying the feedback)\n\n{body(d2)}\n\n"
    f"## 4. Editor — decision on draft 2\n\n```\n{body(r2)}\n```\n", encoding="utf-8")
print("written:", out)
