from __future__ import annotations

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.pipeline.runner import run_pipeline
from app.pipeline.sources.json_file import JsonFileSource


def main() -> None:
    settings = get_settings()
    source = JsonFileSource(settings.sample_data_path)

    with SessionLocal() as session:
        result = run_pipeline(session, source)

        run = result.run
        print(f"Pipeline run #{run.id} [{run.status.value}] source={run.source}")
        print(f"  total={run.total_records} valid={run.valid_records} invalid={run.invalid_records}")
        if run.error_message:
            print(f"  error: {run.error_message}")
        if result.rejections:
            print(f"  rejections ({len(result.rejections)}):")
            for rejection in result.rejections:
                print(f"    row {rejection.row_index}: {rejection.field} - {rejection.reason}")


if __name__ == "__main__":
    main()
