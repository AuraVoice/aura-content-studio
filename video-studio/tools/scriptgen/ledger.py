"""video-studio/scripts-ledger.jsonl: one row per explainer topic, updated as it moves (docs/scripts-ledger.md).

Rows are keyed by `id`, which for pipeline runs is the video slug. A row is never deleted. Writes go
through a temp file and a rename, so a crash cannot leave half a ledger.
"""
from __future__ import annotations

import json
import os
from datetime import date

from explainer.common import STUDIO

LEDGER = STUDIO / "scripts-ledger.jsonl"


def rows() -> list[dict]:
    if not LEDGER.exists():
        return []
    return [json.loads(line) for line in LEDGER.read_text(encoding="utf-8").splitlines() if line.strip()]


def get(row_id: str) -> dict | None:
    return next((r for r in rows() if r.get("id") == row_id), None)


def upsert(row_id: str, **fields) -> dict:
    """Merge fields into the row with this id, or append a new row. Returns the row as written."""
    all_rows, found = rows(), None
    for r in all_rows:
        if r.get("id") == row_id:
            r.update(fields)
            found = r
    if found is None:
        found = {"id": row_id, "date": date.today().isoformat(), **fields}
        all_rows.append(found)
    tmp = LEDGER.with_suffix(".jsonl.tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in all_rows), encoding="utf-8")
    os.replace(tmp, LEDGER)
    return found
