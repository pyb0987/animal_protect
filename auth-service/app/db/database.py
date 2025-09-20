import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL")

# 개발에서만 echo 켜고 싶으면 조건 추가 가능
engine = create_engine(
    DATABASE_URL,
    echo=False,
    future=True,
    connect_args={},
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    future=True,
)
