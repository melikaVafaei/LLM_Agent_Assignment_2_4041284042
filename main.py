#!/usr/bin/env python3
"""StoryCrew CLI — personalised children's stories with an Author / Editor / Storyteller crew.

    python main.py --input input.json --output output.json
"""
import argparse
import asyncio
import json
import re
import sys
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:          # python-dotenv is optional
    pass

from storycrew.config import MAX_REVISIONS, ROOT
from storycrew.llm import build_model_client
from storycrew.pipeline import run_pipeline

CONTRACT_KEYS = ("story_id", "title", "story", "moral", "age_range")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Multi-agent personalised children's story generator")
    p.add_argument("--input", required=True, help="path to the input JSON")
    p.add_argument("--output", required=True, help="path to the output JSON")
    p.add_argument("--log-dir", default=str(ROOT / "logs"), help="directory for interaction logs")
    p.add_argument("--max-revisions", type=int, default=MAX_REVISIONS, help="author revision cap (default 2)")
    p.add_argument("--debug", action="store_true", help="echo agent messages to stderr while running")
    return p.parse_args()


async def amain(args: argparse.Namespace) -> int:
    raw = json.loads(Path(args.input).read_text(encoding="utf-8-sig"))
    safe_id = re.sub(r"[^\w\-]+", "_", str(raw.get("story_id", "story")))
    log_dir = Path(args.log_dir)
    echo = (lambda m: print(m, file=sys.stderr)) if args.debug else None

    client = build_model_client()
    try:
        result = await run_pipeline(raw, client, log_path=log_dir / f"{safe_id}.md", echo=echo,
                                    max_revisions=args.max_revisions)
    finally:
        await client.close()

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({k: result.output[k] for k in CONTRACT_KEYS}, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    (log_dir / f"{safe_id}.meta.json").write_text(
        json.dumps(result.meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK -> {out}  (log: {log_dir / (safe_id + '.md')})")
    return 0


def main() -> None:
    args = parse_args()
    try:
        sys.exit(asyncio.run(amain(args)))
    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
