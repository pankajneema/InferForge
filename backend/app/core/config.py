import os

from dotenv import load_dotenv


load_dotenv()


class Settings:
    supabase_url: str = os.getenv("SUPABASE_URL", "")
    supabase_service_key: str = os.getenv("SUPABASE_SERVICE_KEY", "")
    supabase_jwt_secret: str = os.getenv("SUPABASE_JWT_SECRET", "")
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379")
    frontend_url: str = os.getenv("FRONTEND_URL", "http://localhost:5173")
    api_host: str = os.getenv("API_HOST", "0.0.0.0")
    api_port: int = int(os.getenv("API_PORT", "8000"))


settings = Settings()


def get_allowed_origins() -> list[str]:
    raw = os.getenv("FRONTEND_URL", settings.frontend_url)
    return [origin.strip() for origin in raw.split(",") if origin.strip()]
