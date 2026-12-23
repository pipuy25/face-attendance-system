"""Cấu hình đọc từ biến môi trường hoặc file .env (không đưa .env lên Git)."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://chamcong:chamcong@localhost:5432/chamcong"
    admin_api_key: str = ""  # để trống thì mọi API quản trị đều bị từ chối
    timezone: str = "Asia/Ho_Chi_Minh"
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    recognizer: str = (
        "fake"  # "fake" khi phát triển, "insightface" khi ML tích hợp xong
    )
    fake_default_code: str = ""  # bản giả: mọi ảnh thật đều coi là nhân viên này
    face_threshold: float = 0.5  # số tạm, ML chốt lại sau khi thử nghiệm
    max_image_mb: int = 5
    stats_window_days: int = 7


settings = Settings()
