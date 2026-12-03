import argparse
import logging
import time
from pathlib import Path

try:
    from .config import PipelineConfig
    from .extract import extract_records
    from .load import SalesDatabase
    from .transform import transform_records
except ImportError:
    from config import PipelineConfig
    from extract import extract_records
    from load import SalesDatabase
    from transform import transform_records


_LOGGER = logging.getLogger("sales_etl.pipeline")
_LOGGER.setLevel(logging.INFO)
_LOGGER.propagate = False


def _ensure_logging(log_dir):
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "pipeline.log"

    has_file_handler = any(
        isinstance(handler, logging.FileHandler)
        and Path(handler.baseFilename) == log_path
        for handler in _LOGGER.handlers
    )
    if not has_file_handler:
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        _LOGGER.addHandler(handler)

    has_stream_handler = any(
        isinstance(handler, logging.StreamHandler)
        and not isinstance(handler, logging.FileHandler)
        for handler in _LOGGER.handlers
    )
    if not has_stream_handler:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        _LOGGER.addHandler(handler)


class Pipeline:
    def __init__(self, config):
        self.config = config
        self.db = SalesDatabase(config.database_path)
        _ensure_logging(config.log_dir)

    def run_once(self):
        run_id = self.db.start_run()
        try:
            processed_keys = self.db.get_processed_record_keys()
            known_transaction_ids = self.db.get_known_transaction_ids()
            extracted, _ = extract_records(self.config.raw_dir, processed_keys)
            result = transform_records(extracted, known_transaction_ids)
            load_counts = self.db.commit_batch(result["clean"], result["rejected"])

            stats = {
                "extracted_count": result["stats"]["extracted_count"],
                "inserted_count": load_counts["inserted_count"],
                "rejected_count": load_counts["rejected_count"],
                "duplicate_count": load_counts["duplicate_count"],
            }
            self.db.finish_run(run_id, stats, status="success")
            _LOGGER.info(
                "ETL run %s completed: extracted=%s inserted=%s rejected=%s duplicates=%s",
                run_id,
                stats["extracted_count"],
                stats["inserted_count"],
                stats["rejected_count"],
                stats["duplicate_count"],
            )
            return stats
        except Exception as exc:
            self.db.finish_run(run_id, status="failed", error_message=str(exc))
            _LOGGER.exception("ETL run %s failed", run_id)
            raise

    def run_forever(self, interval):
        _LOGGER.info("Starting ETL polling every %.2f seconds", interval)
        while True:
            try:
                self.run_once()
            except Exception:
                pass
            time.sleep(interval)


def main():
    parser = argparse.ArgumentParser(description="Run the sales ETL pipeline.")
    parser.add_argument("--base-dir", default=Path(__file__).resolve().parents[1])
    parser.add_argument("--interval", type=float, default=5.0)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()

    config = PipelineConfig.from_base_dir(args.base_dir, poll_interval=args.interval)
    pipeline = Pipeline(config)

    if args.once:
        pipeline.run_once()
    else:
        pipeline.run_forever(args.interval)


if __name__ == "__main__":
    main()
