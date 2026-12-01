from dataclasses import dataclass
import os

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class Settings:
    data_mode: str = os.getenv("FLIGHTPULSE_DATA_MODE", "historical")
    request_timeout_seconds: float = float(
        os.getenv("FLIGHTPULSE_REQUEST_TIMEOUT_SECONDS", "10")
    )
    max_retries: int = int(os.getenv("FLIGHTPULSE_MAX_RETRIES", "3"))
    cors_origins: tuple[str, ...] = tuple(
        origin.strip()
        for origin in os.getenv(
            "FLIGHTPULSE_CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    )


settings = Settings()
if settings.data_mode not in {"demo", "historical", "live"}:
    raise ValueError("FLIGHTPULSE_DATA_MODE must be demo, historical, or live")
