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

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


settings = Settings()
