"""Cấu hình đọc từ biến môi trường hoặc file .env (không đưa .env lên Git)."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://chamcong:chamcong@localhost:5432/chamcong"
    admin_api_key: str = ""  # để trống thì mọi API quản trị đều bị từ chối
    timezone: str = "Asia/Ho_Chi_Minh"
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    recognizer: str = "fake"  # "insightface" = mô hình thật, "fake" = bản giả để test
    fake_default_code: str = ""  # bản giả: mọi ảnh thật đều coi là nhân viên này
    face_threshold: float = Field(default=0.60, ge=0, le=1)
    max_image_mb: int = 5
    stats_window_days: int = 7


settings = Settings()
