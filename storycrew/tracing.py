"""Append-only markdown log of every agent interaction (task in, reply out, decisions)."""
from datetime import datetime
from pathlib import Path


class Trace:
    def __init__(self, path: Path | None, echo=None):
        self.path, self.echo = path, echo
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"# Interaction log — {datetime.now():%Y-%m-%d %H:%M:%S}\n\n", encoding="utf-8")

    def add(self, title: str, content: str = ""):
        if self.path:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(f"## {title}\n\n{content}\n\n---\n\n")
        if self.echo:
            self.echo(f"[{title}] {content[:200]}")
