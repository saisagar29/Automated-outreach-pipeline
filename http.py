from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def load_dotenv(path: str | Path = ".env") -> None:
    env_path = Path(path)
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


@dataclass(frozen=True, slots=True)
class Settings:
    ocean_api_token: str
    prospeo_api_key: str
    brevo_api_key: str
    sender_email: str
    sender_name: str
    reply_to: str
    ocean_api_base: str = "https://api.ocean.io"
    prospeo_api_base: str = "https://api.prospeo.io"
    brevo_api_base: str = "https://api.brevo.com"

    @classmethod
    def from_env(cls, require_live_keys: bool = True) -> "Settings":
        load_dotenv()

        settings = cls(
            ocean_api_token=os.getenv("OCEAN_API_TOKEN", ""),
            prospeo_api_key=os.getenv("PROSPEO_API_KEY", ""),
            brevo_api_key=os.getenv("BREVO_API_KEY", ""),
            sender_email=os.getenv("BREVO_SENDER_EMAIL", ""),
            sender_name=os.getenv("BREVO_SENDER_NAME", "Outbound Team"),
            reply_to=os.getenv("BREVO_REPLY_TO", os.getenv("BREVO_SENDER_EMAIL", "")),
            ocean_api_base=os.getenv("OCEAN_API_BASE", "https://api.ocean.io").rstrip("/"),
            prospeo_api_base=os.getenv("PROSPEO_API_BASE", "https://api.prospeo.io").rstrip("/"),
            brevo_api_base=os.getenv("BREVO_API_BASE", "https://api.brevo.com").rstrip("/"),
        )

        if require_live_keys:
            missing = [
                name
                for name, value in {
                    "OCEAN_API_TOKEN": settings.ocean_api_token,
                    "PROSPEO_API_KEY": settings.prospeo_api_key,
                    "BREVO_API_KEY": settings.brevo_api_key,
                    "BREVO_SENDER_EMAIL": settings.sender_email,
                }.items()
                if not value
            ]
            if missing:
                raise RuntimeError(
                    "Missing required environment values: "
                    + ", ".join(missing)
                    + ". Copy .env.example to .env and fill them in."
                )

        return settings

