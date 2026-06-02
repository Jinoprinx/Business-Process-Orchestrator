"""Centralized structured logging utility for the business process orchestrator."""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any


class JSONFormatter(logging.Formatter):
    """Formats log records as single-line JSON objects for production visibility."""
    
    def format(self, record: logging.LogRecord) -> str:
        message = record.getMessage()
        
        log_data = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat() + "Z",
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": message,
        }
        
        if hasattr(record, "extra") and isinstance(record.extra, dict):  # type: ignore
            log_data.update(record.extra)  # type: ignore
            
        for key, val in record.__dict__.items():
            if key not in {"args", "asctime", "created", "exc_info", "exc_text", "filename", 
                           "funcName", "levelname", "levelno", "lineno", "module", 
                           "msecs", "msg", "name", "pathname", "process", "processName", 
                           "relativeCreated", "stack_info", "thread", "threadName"}:
                log_data[key] = val
                
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
            
        return json.dumps(log_data)


class ConsoleFormatter(logging.Formatter):
    """Human-readable formatter with clean logs for developer consoles."""
    
    def format(self, record: logging.LogRecord) -> str:
        timestamp = datetime.fromtimestamp(record.created, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        level = record.levelname.ljust(8)
        message = record.getMessage()
        
        extra_info = ""
        for key, val in record.__dict__.items():
            if key not in {"args", "asctime", "created", "exc_info", "exc_text", "filename", 
                           "funcName", "levelname", "levelno", "lineno", "module", 
                           "msecs", "msg", "name", "pathname", "process", "processName", 
                           "relativeCreated", "stack_info", "thread", "threadName"}:
                extra_info += f" {key}={val}"
                
        log_line = f"{timestamp} [{level}] {message}{extra_info}"
        
        if record.exc_info:
            log_line += f"\n{self.formatException(record.exc_info)}"
            
        return log_line


def setup_logging(log_level: str = "INFO", json_output: bool = False) -> None:
    """Initialize root logging configuration."""
    root_logger = logging.getLogger()
    
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
        
    root_logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))
    
    console_handler = logging.StreamHandler(sys.stdout)
    
    if json_output:
        console_handler.setFormatter(JSONFormatter())
    else:
        console_handler.setFormatter(ConsoleFormatter())
        
    root_logger.addHandler(console_handler)


class CustomLoggerAdapter(logging.LoggerAdapter):
    """Structured logger adapter that formats keyword arguments into LogRecord extra dictionary."""
    
    def __init__(self, logger: logging.Logger, extra: dict[str, Any]):
        super().__init__(logger, extra)
        
    def process(self, msg: Any, kwargs: Any) -> tuple[Any, Any]:
        log_keys = {"exc_info", "stack_info", "stacklevel", "extra"}
        extra_context = {}
        standard_kwargs = {}
        
        for k, v in kwargs.items():
            if k in log_keys:
                standard_kwargs[k] = v
            else:
                extra_context[k] = v
                
        call_extra = standard_kwargs.pop("extra", {})
        merged_extra = {**self.extra, **call_extra, **extra_context}
        
        standard_kwargs["extra"] = merged_extra
        return msg, standard_kwargs


def get_logger(name: str) -> CustomLoggerAdapter:
    """Retrieve a custom structured logger instance."""
    return CustomLoggerAdapter(logging.getLogger(name), {})
