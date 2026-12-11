"""Run examples/input_*.json -> examples/output_*.json (+ logs/), self-check, and write examples/RESULTS.md.

    python run_examples.py              # all examples
    python run_examples.py 01 03        # selected examples
"""
import json
import subprocess
import sys
from pathlib import Path

root = Path(__file__).parent
sys.path.insert(0, str(root))
from tools.check_output import check          # noqa: E402

wanted = sys.argv[1:]
rows = []
for inp in sorted((root / "examples").glob("input_*.json")):
    tag = inp.stem.replace("input_", "")
    if wanted and tag not in wanted:
        continue
    out = inp.with_name(f"output_{tag}.json")
    print(f"\n=== {inp.name}")
    run = subprocess.run([sys.executable, "main.py", "--input", str(inp), "--output", str(out)], cwd=root)
    if run.returncode != 0:
        rows.append((tag, "RUN ERROR", {}, {})); continue
    problems, st = check(inp, out)
    meta_path = root / "logs" / f"{json.loads(inp.read_text(encoding='utf-8-sig'))['story_id']}.meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    status = "PASS" if not problems else "FAIL: " + "; ".join(problems)
    print(f"  {status}")
    rows.append((tag, status, st, meta))

lines = ["# Example run results", "",
         "| case | status | words (range) | avg sentence | name× | revisions | storyteller | tokens | seconds |",
         "|---|---|---|---|---|---|---|---|---|"]
for tag, status, st, meta in rows:
    tok = meta.get("tokens", {})
    lines.append(f"| {tag} | {status[:60]} | {st.get('words', '-')} ({st.get('range', '-')}) | "
                 f"{st.get('avg_len', '-')} | {st.get('name_count', '-')} | {meta.get('revisions', '-')} | "
                 f"{meta.get('used_storyteller', '-')} | {tok.get('prompt', '-')}/{tok.get('completion', '-')} | "
                 f"{meta.get('seconds', '-')} |")
(root / "examples" / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
table = "\n".join(lines[2:])
readme = root / "README.md"
text = readme.read_text(encoding="utf-8")
if "<!-- RESULTS:START -->" in text:
    head, rest = text.split("<!-- RESULTS:START -->", 1)
    tail = rest.split("<!-- RESULTS:END -->", 1)[1]
    readme.write_text(head + "<!-- RESULTS:START -->\n" + table + "\n<!-- RESULTS:END -->" + tail, encoding="utf-8")
print("\n=== SUMMARY  (details: examples/RESULTS.md)")
for tag, status, *_ in rows:
    print(f"  {tag}: {status[:90]}")
