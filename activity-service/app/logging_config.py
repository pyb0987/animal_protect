import logging
import os
import sys

from app.shared.correlation_id import correlation_id_var


class CorrelationIdFilter(logging.Filter):
    def filter(self, record):
        record.correlation_id = correlation_id_var.get()
        return True


def setup_logging():
    logging_config = {
        "version": 1,
        "disable_existing_loggers": False,
        "filters": {
            "correlation_id": {
                "()": CorrelationIdFilter,
            },
        },
        "formatters": {
            "json": {
                "class": "pythonjsonlogger.jsonlogger.JsonFormatter",
                "format": "%(asctime)s %(levelname)s %(name)s %(correlation_id)s %(message)s",
            },
            "uvicorn_default": {
                "()": "uvicorn.logging.DefaultFormatter",
                "fmt": "%(levelprefix)s %(message)s",
                "use_colors": None,
            },
        },
        "handlers": {
            "console_json": {
                "class": "logging.StreamHandler",
                "formatter": "json",
                "stream": sys.stdout,
                "filters": ["correlation_id"],
            },
            "console_uvicorn": {
                "class": "logging.StreamHandler",
                "formatter": "uvicorn_default",
                "stream": sys.stdout,
            },
            "file_json": {
                "class": "logging.handlers.RotatingFileHandler",
                "formatter": "json",
                "maxBytes": 1024 * 1024 * 10,  # 10 MB
                "backupCount": 10,
                "filename": "/var/log/activity-service/app.log",
            },
        },
        "loggers": {
            "": {
                "handlers": ["console_json", "file_json"],
                "level": os.getenv("LOG_LEVEL", "INFO").upper(),
            },
            "uvicorn.error": {
                "handlers": ["console_uvicorn"],
                "level": "INFO",
                "propagate": False,
            },
            "uvicorn.access": {
                "handlers": ["console_uvicorn"],
                "level": "INFO",
                "propagate": False,
            },
        },
    }
    logging.config.dictConfig(logging_config)
