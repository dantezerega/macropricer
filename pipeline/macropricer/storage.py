"""Append-only JSON Lines storage under data/.

Layout:
  data/snapshots/YYYY/MM/YYYY-MM-DD.jsonl  one raw snapshot per line (UTC date)
  data/effr.jsonl                          one line per EFFR fixing date, never rewritten
  data/outcomes.jsonl                      one line per decided meeting
  data/rules/<event_ticker>.jsonl          settlement rules text, a new line only when it changes
  data/reference/fomc_meetings.json        current schedule (overwritten; history is in git)

Existing lines are never modified. Corrections, if ever needed, are new lines.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Iterable, Iterator

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA = REPO_ROOT / "data"


def _dump(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def append_jsonl(path: Path, records: Iterable[dict]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with path.open("a", encoding="utf-8", newline="\n") as f:
        for r in records:
            f.write(_dump(r) + "\n")
            n += 1
    return n


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    with path.open(encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except ValueError as e:
                    raise ValueError(f"{path}:{i}: bad JSON line") from e
    return out


def snapshot_path(captured_at: datetime, root: Path = DATA) -> Path:
    d = captured_at.date()
    return root / "snapshots" / f"{d:%Y}" / f"{d:%m}" / f"{d:%Y-%m-%d}.jsonl"


def iter_snapshots(root: Path = DATA) -> Iterator[dict]:
    """All snapshots in capture order."""
    files = sorted((root / "snapshots").glob("*/*/*.jsonl"))
    rows = [r for f in files for r in read_jsonl(f)]
    yield from sorted(rows, key=lambda r: r["captured_at"])


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, obj) -> bool:
    """Write pretty JSON; return True if the content changed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.write_text(text, encoding="utf-8", newline="\n")
    return True
