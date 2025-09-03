import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from src.config import config

class ServiceFormatter(logging.Formatter):
    """Adds service context to log records"""
    def format(self, record):
        record.service_name = config.service.name
        record.service_env = config.service.env
        record.service_version = config.service.version
        return super().format(record)

def setup_logger():
    """Configure the root logger and service-specific loggers."""
    # Define a standard formatter
    formatter = ServiceFormatter(
        fmt='%(asctime)s - %(name)s:%(filename)s:%(lineno)d - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Configure the root logger
    logging.basicConfig(level=config.logging.level.upper(), format='%(message)s', stream=sys.stdout)

    # Configure the service logger
    logger = logging.getLogger(config.service.name)
    logger.setLevel(config.logging.level.upper())
    logger.propagate = False  # Prevent duplicate logs to root

    # Add console handler to service logger
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # Silence overly verbose loggers
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)

    # Configure file handler if enabled
    if config.logging.file:
        log_path = Path(config.logging.file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = RotatingFileHandler(
            filename=log_path,
            maxBytes=config.logging.max_size_mb * 1024 * 1024,
            backupCount=config.logging.backup_count,
            encoding='utf-8'
        )
        file_handler.setLevel(config.logging.level.upper())
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger

# Initialize logger
logger = setup_logger()