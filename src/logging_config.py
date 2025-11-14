"""Logging configuration with structured logging support."""

import logging
import sys
from typing import Any, Dict, Optional
from pythonjsonlogger import jsonlogger

from src.config import get_settings


class CustomJsonFormatter(jsonlogger.JsonFormatter):
    """Custom JSON formatter with additional context."""

    def add_fields(
        self,
        log_record: Dict[str, Any],
        record: logging.LogRecord,
        message_dict: Dict[str, Any]
    ) -> None:
        """Add custom fields to log records."""
        super().add_fields(log_record, record, message_dict)
        
        # Add standard fields
        log_record["level"] = record.levelname
        log_record["logger"] = record.name
        log_record["service"] = "recipe-enrichment-service"
        
        # Add environment info
        settings = get_settings()
        log_record["environment"] = settings.environment


def setup_logging() -> logging.Logger:
    """Configure and return the root logger with JSON formatting and optional App Insights."""
    settings = get_settings()
    
    # Create root logger
    logger = logging.getLogger("recipe_enrichment")
    logger.setLevel(getattr(logging, settings.log_level.upper()))
    
    # Remove existing handlers
    logger.handlers.clear()
    
    # Create console handler with JSON formatter
    console_handler = logging.StreamHandler(sys.stdout)
    formatter = CustomJsonFormatter(
        fmt="%(asctime)s %(level)s %(logger)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # Add Azure Application Insights handler if configured
    if settings.enable_app_insights and settings.applicationinsights_connection_string:
        try:
            from opencensus.ext.azure.log_exporter import AzureLogHandler
            
            azure_handler = AzureLogHandler(
                connection_string=settings.applicationinsights_connection_string
            )
            azure_handler.setLevel(logging.INFO)  # Only send INFO and above to App Insights
            logger.addHandler(azure_handler)
            
            logger.info(
                "Azure Application Insights logging enabled",
                extra={"handler": "AzureLogHandler"}
            )
        except Exception as e:
            logger.warning(
                f"Failed to initialize Azure Application Insights logging: {str(e)}",
                extra={"error": str(e)}
            )
    else:
        logger.info(
            "Azure Application Insights logging disabled",
            extra={
                "enabled": settings.enable_app_insights,
                "configured": bool(settings.applicationinsights_connection_string)
            }
        )
    
    # Prevent propagation to root logger
    logger.propagate = False
    
    return logger


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance for a specific module.
    
    Args:
        name: The name of the logger (usually __name__)
        
    Returns:
        Configured logger instance
    """
    return logging.getLogger(f"recipe_enrichment.{name}")

