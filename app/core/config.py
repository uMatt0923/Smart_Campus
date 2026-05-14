from dataclasses import dataclass
import os
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    base_dir: Path = Path(__file__).resolve().parents[2]

    @property
    def app_name(self) -> str:
        return os.getenv("SMART_CAMPUS_APP_NAME", "智慧校园管理系统")

    @property
    def secret_key(self) -> str:
        return os.getenv("SMART_CAMPUS_SECRET_KEY", "smart-campus-dev-secret")

    @property
    def data_dir(self) -> Path:
        return Path(os.getenv("SMART_CAMPUS_DATA_DIR", str(self.base_dir / "data")))

    @property
    def db_path(self) -> Path:
        return Path(os.getenv("SMART_CAMPUS_DB_PATH", str(self.data_dir / "smart_campus.db")))

    @property
    def log_dir(self) -> Path:
        return Path(os.getenv("SMART_CAMPUS_LOG_DIR", str(self.data_dir / "logs")))

    @property
    def host(self) -> str:
        return os.getenv("SMART_CAMPUS_HOST", "127.0.0.1")

    @property
    def port(self) -> int:
        return int(os.getenv("SMART_CAMPUS_PORT", "8000"))

    @property
    def reload(self) -> bool:
        return os.getenv("SMART_CAMPUS_RELOAD", "1").lower() in {"1", "true", "yes", "on"}


settings = Settings()
