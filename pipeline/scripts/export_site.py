"""Rebuild data/site/*.json from the raw snapshots."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from macropricer.export import build  # noqa: E402

if __name__ == "__main__":
    latest = build()
    print(f"site data built: {latest['snapshot_count']} snapshots, "
          f"{len(latest['meeting_files'])} meetings, next {latest['next_meeting']}")
