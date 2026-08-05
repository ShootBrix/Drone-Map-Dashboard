from __future__ import annotations

import csv
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from app.pipeline.sources.json_file import SourceReadError


class CsvFileSource:
    """Reads rows from a CSV file, yielding raw string dicts.

    Demonstrates that the DroneRecordSource seam is real - a second source
    implementation with no changes needed anywhere else in the pipeline.
    """

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)

    @property
    def name(self) -> str:
        return f"csv_file:{self._path}"

    def read(self) -> Iterator[dict[str, Any]]:
        if not self._path.is_file():
            raise SourceReadError(f"CSV source file not found: {self._path}")

        try:
            with self._path.open(newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                yield from reader
        except OSError as exc:
            raise SourceReadError(f"Failed to read CSV source file {self._path}: {exc}") from exc
        except csv.Error as exc:
            raise SourceReadError(f"Malformed CSV in source file {self._path}: {exc}") from exc
