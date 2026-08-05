from __future__ import annotations

from collections.abc import Iterator
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class DroneRecordSource(Protocol):
    """A readable source of raw drone telemetry records.

    Implementations only yield raw dicts - no validation or normalization
    happens here, so the pipeline stays decoupled from where records come from.
    """

    @property
    def name(self) -> str:
        """Human-readable identifier stored on PipelineRun.source."""
        ...

    def read(self) -> Iterator[dict[str, Any]]:
        """Yield raw records in file/stream order."""
        ...
