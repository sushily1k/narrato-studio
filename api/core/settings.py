from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    voices_dir: Path = Path("voices")
    output_dir: Path = Path("output")
    storage_backend: str = "local"
    queue_backend: str = "memory"
    database_url: str = ""
    stripe_key: str = ""
    cuda_visible_devices: str = "0"
    host: str = "0.0.0.0"
    port: int = 8765
    default_voice: str = "default"

    model_config = {"env_prefix": "NARRATO_", "env_file": ".env"}


settings = Settings()
