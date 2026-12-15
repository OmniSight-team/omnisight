from omnisight_common import CommonSettings


class Settings(CommonSettings):
    app_name: str = "omnisight-reporter"

    postgres_user: str
    postgres_password: str
    postgres_db: str
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    # How often the worker looks for a queued report when there is none (OMNI-1302).
    poll_interval_s: float = 2.0

    # OMNI-1303: the text vectors of the report's query, from the encoders search uses. Inside the stack:
    # http://ai-workers:8000 (AI_WORKERS_BASE_URL).
    ai_workers_base_url: str = "http://localhost:8002"
    ai_workers_timeout_s: float = 30.0
    # A camera frame's citation id shows its wall-clock time in this zone (D-74), the cameras' zone (pfm's rules).
    report_timezone: str = "Asia/Jerusalem"

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


settings = Settings()
