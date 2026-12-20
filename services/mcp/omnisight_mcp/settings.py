from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """The MCP service's settings (OMNI-1502, D-73). It holds no secret: every call carries the agent's key."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # The query service's API, inside the Compose network.
    query_base_url: str = "http://localhost:8000"
    # A first search loads the text encoder (about 20 s on the laptop), so this is not short.
    query_timeout_s: float = Field(60.0, gt=0)
    # Where an agent reaches the thumbnails (nginx's `/thumbs/`): the query API gives paths, an agent needs URLs.
    omnisight_public_url: str = "https://localhost"


settings = Settings()
