from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # JWT
    JWT_ALG: str = "RS256"
    JWT_ISS: str = "https://auth.local"
    JWT_AUD: str = "animal-api"
    JWT_ACCESS_TTL_MIN: int = 15
    JWT_REFRESH_TTL_DAYS: int = 14
    JWT_REFRESH_PEPPER: str = "random-pepper-string"  # 리프레시 토큰 해시용 페퍼

    JWT_PRIVATE_KEY_FILE: Optional[str] = None
    JWT_PUBLIC_KEY_FILE: Optional[str] = None
    JWT_PRIVATE_KEY: Optional[str] = None
    JWT_PUBLIC_KEY: Optional[str] = None
    JWT_PRIVATE_KEY_KID: Optional[str] = None  # 키 회전 대비 kid

    class Config:
        env_file = None


settings = Settings()
