FROM python:3.11-slim

WORKDIR /app

# 캐시 최적화를 위해 requirements 먼저 복사
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 린트 및 포맷 검사
COPY pyproject.toml .
RUN ruff check . && black --check .

# 패키지 복사
COPY app ./app


ENV PYTHONPATH=/app

COPY alembic.ini .
COPY alembic ./alembic
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
