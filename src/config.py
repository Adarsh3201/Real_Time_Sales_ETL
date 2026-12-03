from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PipelineConfig:
    base_dir: Path
    raw_dir: Path
    processed_dir: Path
    database_path: Path
    log_dir: Path
    poll_interval: float = 5.0

    @classmethod
    def from_base_dir(cls, base_dir, poll_interval: float = 5.0) -> "PipelineConfig":
        base = Path(base_dir).resolve()
        return cls(
            base_dir=base,
            raw_dir=base / "data" / "raw",
            processed_dir=base / "data" / "processed",
            database_path=base / "database" / "sales.db",
            log_dir=base / "logs",
            poll_interval=poll_interval,
        )
