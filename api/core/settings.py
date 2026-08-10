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
    # Localhost only — this is a single-user local service with no auth.
    # Override with NARRATO_HOST if it must ever serve another machine.
    host: str = "127.0.0.1"
    port: int = 8765
    default_voice: str = "default"
    # Off by default: substituting default_voice for an unknown name is silent,
    # so a typo yields a complete, plausible, wrong-voice render. Set
    # NARRATO_VOICE_FALLBACK=1 for OpenAI-compatible clients that send their own
    # voice names.
    voice_fallback: bool = False

    model_config = {"env_prefix": "NARRATO_", "env_file": ".env"}


settings = Settings()
