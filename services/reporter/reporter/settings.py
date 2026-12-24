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

    # OMNI-1304: the vision-language model that writes the narrative (D-74). `openai` is our vLLM server on Modal,
    # reached at VLM_URL with VLM_API_KEY (the Modal proxy auth token), both in `.env`; `fake` writes fixed
    # sentences that say so (tests, and the pages before Modal works). The revision and the GPU are what
    # `modal_app.py` deploys, stored with each report; a test keeps the revision equal to the deployed pin.
    vlm_backend: str = "openai"
    vlm_url: str = ""
    vlm_model: str = "Qwen/Qwen2.5-VL-7B-Instruct"
    vlm_api_key: str = ""
    vlm_model_revision: str = "cc594898137f460bfe9f0759e9844b3ce807cfb5"
    # The GPU is one of Modal's fallback list (D-74, amended 18 Dec); which one a container got is in its log.
    vlm_gpu: str = "L4, A10G or L40S (Modal)"
    # A cold start loads about 16 GB of weights: wait long rather than fail a report that would have been written.
    vlm_timeout_s: float = 1500.0
    # D-74 set 1,024; a site report's answer (a camera in every line) came near it and one was cut off (K-53).
    vlm_max_tokens: int = 2048

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


settings = Settings()
