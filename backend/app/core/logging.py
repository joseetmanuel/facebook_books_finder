"""Configuración de structlog con JSON estructurado para Cloud Logging."""
import logging
import structlog


def configure_logging(environment: str = "dev") -> None:
    log_level = logging.DEBUG if environment == "dev" else logging.INFO

    # add_logger_name requiere stdlib.Logger; con PrintLoggerFactory no funciona.
    # En su lugar pasamos el nombre como contexto al llamar get_logger("nombre").
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer() if environment != "dev"
            else structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str | None = None):
    return structlog.get_logger(name)
