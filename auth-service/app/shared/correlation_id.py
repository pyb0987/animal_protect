import uuid
from contextvars import ContextVar

correlation_id_var: ContextVar[str] = ContextVar("correlation_id", default=None)


def generate_correlation_id() -> str:
    """새로운 Correlation ID를 생성합니다."""
    return str(uuid.uuid4())
