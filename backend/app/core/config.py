from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite+aiosqlite:///./railway.db"
    JWT_SECRET: str = "local-development-only-change-me"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_MINUTES: int = 30
    REFRESH_TOKEN_DAYS: int = 7
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    ADMIN_EMAIL: str = "admin@railway.demo"
    ADMIN_PASSWORD: str = "Admin@123456"
    N8N_CHAT_WEBHOOK_URL: str = "http://localhost:5678/webhook/d012d818-4c3b-4c24-b606-1749a69fdd03/chat"
    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()

