from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable


@dataclass(frozen=True)
class ExtractionMetadata:
    run_id: str
    source: str
    observation_time: int | None
    ingestion_time: str
    path: Path
    record_count: int


def save_raw_response(
    payload: dict[str, Any],
    output_dir: Path,
    run_id: str,
    source: str,
) -> ExtractionMetadata:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{source}_{run_id}.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return ExtractionMetadata(
        run_id=run_id,
        source=source,
        observation_time=payload.get("time"),
        ingestion_time=datetime.now(timezone.utc).isoformat(),
        path=path,
        record_count=len(payload.get("states") or []),
    )


def extract_states(fetch: Callable[[], dict[str, Any]], output_dir: Path, source: str) -> ExtractionMetadata:
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return save_raw_response(fetch(), output_dir, run_id, source)
