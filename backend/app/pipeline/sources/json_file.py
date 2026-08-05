from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any


class SourceReadError(Exception):
    """Raised when a source cannot be read, so the runner can mark the
    pipeline run as failed with a useful error_message."""


class JsonFileSource:
    """Reads a JSON array of objects from a file on disk."""

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)

    @property
    def name(self) -> str:
        return f"json_file:{self._path}"

    def read(self) -> Iterator[dict[str, Any]]:
        if not self._path.is_file():
            raise SourceReadError(f"JSON source file not found: {self._path}")

        try:
            raw_text = self._path.read_text(encoding="utf-8")
        except OSError as exc:
            raise SourceReadError(f"Failed to read JSON source file {self._path}: {exc}") from exc

        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise SourceReadError(f"Malformed JSON in source file {self._path}: {exc}") from exc

        if not isinstance(data, list):
            raise SourceReadError(
                f"JSON source file {self._path} must contain a top-level array, got {type(data).__name__}"
            )

        for index, item in enumerate(data):
            if not isinstance(item, dict):
                raise SourceReadError(
                    f"JSON source file {self._path} element at index {index} is not an object"
                )
            yield item
