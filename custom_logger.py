# custom_logger.py
"""
Custom logger configuration for the Fabric SQL Query Assistant
Provides consistent logging across all modules with file and console handlers
"""
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional


class CustomLogger:
    """Custom logger class with file and console handlers"""
    
    _loggers = {}
    
    @staticmethod
    def get_logger(
        name: str,
        log_level: str = "INFO",
        log_to_file: bool = True,
        log_dir: str = "logs"
    ) -> logging.Logger:
        """
        Get or create a logger instance
        
        Args:
            name: Logger name (usually __name__ of the module)
            log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            log_to_file: Whether to log to file
            log_dir: Directory for log files
            
        Returns:
            Configured logger instance
        """
        # Return existing logger if already created
        if name in CustomLogger._loggers:
            return CustomLogger._loggers[name]
        
        # Create new logger
        logger = logging.getLogger(name)
        logger.setLevel(getattr(logging, log_level.upper()))
        
        # Prevent duplicate handlers
        if logger.handlers:
            return logger
        
        # Create formatters
        detailed_formatter = logging.Formatter(
            fmt='%(asctime)s | %(name)s | %(levelname)s | %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        simple_formatter = logging.Formatter(
            fmt='%(levelname)s | %(name)s | %(message)s'
        )
        
        # Console handler (stdout)
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(simple_formatter)
        logger.addHandler(console_handler)
        
        # File handler (if enabled)
        if log_to_file:
            try:
                # Create logs directory if it doesn't exist
                log_path = Path(log_dir)
                log_path.mkdir(parents=True, exist_ok=True)
                
                # Create log file with timestamp
                log_filename = f"{name.replace('.', '_')}_{datetime.now().strftime('%Y%m%d')}.log"
                log_file = log_path / log_filename
                
                file_handler = logging.FileHandler(log_file, mode='a', encoding='utf-8')
                file_handler.setLevel(logging.DEBUG)
                file_handler.setFormatter(detailed_formatter)
                logger.addHandler(file_handler)
                
            except Exception as e:
                logger.warning(f"Could not create file handler: {e}")
        
        # Store logger
        CustomLogger._loggers[name] = logger
        
        return logger


# Convenience function for quick logger creation
def get_logger(name: str, log_level: str = "INFO") -> logging.Logger:
    """
    Quick function to get a logger instance
    
    Usage:
        from custom_logger import get_logger
        logger = get_logger(__name__)
        logger.info("This is an info message")
    """
    return CustomLogger.get_logger(name, log_level)


# Pre-configured loggers for common modules
def get_api_logger() -> logging.Logger:
    """Get logger for API server"""
    return CustomLogger.get_logger("api_server", log_level="DEBUG")


def get_streamlit_logger() -> logging.Logger:
    """Get logger for Streamlit app"""
    return CustomLogger.get_logger("streamlit_app", log_level="INFO")


def get_tool_logger() -> logging.Logger:
    """Get logger for Fabric SQL Tool"""
    return CustomLogger.get_logger("fabric_sql_tool", log_level="DEBUG")
