#!/usr/bin/env python3
"""
Utility functions for the automated YouTube channel application.
"""

import os
import logging
import coloredlogs
from pathlib import Path
from datetime import datetime, timedelta


def setup_logging(log_level="INFO", log_file="logs/automation.log"):
    """Setup logging configuration with both file and console output."""
    # Create logs directory if it doesn't exist
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Configure logging format
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    date_format = '%Y-%m-%d %H:%M:%S'
    
    # Setup file logging
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format=log_format,
        datefmt=date_format,
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    
    # Setup colored console logging
    coloredlogs.install(
        level=log_level.upper(),
        fmt=log_format,
        datefmt=date_format
    )
    
    # Reduce noise from external libraries
    logging.getLogger('googleapiclient.discovery_cache').setLevel(logging.ERROR)
    logging.getLogger('google.auth.transport.requests').setLevel(logging.WARNING)
    logging.getLogger('urllib3.connectionpool').setLevel(logging.WARNING)
    logging.getLogger('yt_dlp').setLevel(logging.WARNING)
    
    logger = logging.getLogger(__name__)
    logger.info(f"Logging initialized - Level: {log_level}, File: {log_file}")


def cleanup_old_files(config):
    """Clean up old files based on configuration."""
    logger = logging.getLogger(__name__)
    
    try:
        app_config = config.get('app', {})
        
        # Clean up old video files if not keeping originals
        if not app_config.get('keep_original_files', True):
            videos_dir = Path("data/videos")
            if videos_dir.exists():
                # Remove files older than 7 days
                cutoff_date = datetime.now() - timedelta(days=7)
                
                for video_file in videos_dir.glob("*"):
                    if video_file.is_file():
                        file_time = datetime.fromtimestamp(video_file.stat().st_mtime)
                        if file_time < cutoff_date:
                            try:
                                video_file.unlink()
                                logger.info(f"Cleaned up old file: {video_file}")
                            except OSError as e:
                                logger.warning(f"Failed to remove {video_file}: {e}")
        
        # Clean up old log files
        logs_dir = Path("logs")
        if logs_dir.exists():
            cutoff_date = datetime.now() - timedelta(days=30)
            
            for log_file in logs_dir.glob("*.log.*"):  # Rotated log files
                if log_file.is_file():
                    file_time = datetime.fromtimestamp(log_file.stat().st_mtime)
                    if file_time < cutoff_date:
                        try:
                            log_file.unlink()
                            logger.info(f"Cleaned up old log file: {log_file}")
                        except OSError as e:
                            logger.warning(f"Failed to remove {log_file}: {e}")
        
        # Clean up temporary files
        temp_patterns = [
            "data/videos/*.part",
            "data/videos/*.ytdl",
            "data/videos/*.temp",
            "*.tmp"
        ]
        
        for pattern in temp_patterns:
            for temp_file in Path(".").glob(pattern):
                try:
                    temp_file.unlink()
                    logger.info(f"Cleaned up temp file: {temp_file}")
                except OSError as e:
                    logger.warning(f"Failed to remove {temp_file}: {e}")
                    
    except Exception as e:
        logger.error(f"Error during cleanup: {e}")


def format_duration(seconds):
    """Format duration in seconds to human readable format."""
    if seconds is None:
        return "Unknown"
    
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    seconds = seconds % 60
    
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    else:
        return f"{minutes:02d}:{seconds:02d}"


def format_file_size(bytes_size):
    """Format file size in bytes to human readable format."""
    if bytes_size is None:
        return "Unknown"
    
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_size < 1024.0:
            return f"{bytes_size:.1f} {unit}"
        bytes_size /= 1024.0
    return f"{bytes_size:.1f} TB"


def validate_config(config):
    """Validate configuration file for required fields."""
    logger = logging.getLogger(__name__)
    errors = []
    
    # Check TikTok configuration
    if 'tiktok' not in config:
        errors.append("Missing 'tiktok' section in config")
    else:
        tiktok_config = config['tiktok']
        if 'channels' not in tiktok_config or not tiktok_config['channels']:
            errors.append("No TikTok channels specified in config")
        
        for channel in tiktok_config.get('channels', []):
            if not channel.startswith('https://www.tiktok.com/'):
                errors.append(f"Invalid TikTok channel URL: {channel}")
    
    # Check YouTube configuration
    if 'youtube' not in config:
        errors.append("Missing 'youtube' section in config")
    
    # Check database configuration
    if 'database' not in config:
        errors.append("Missing 'database' section in config")
    
    # Check app configuration
    if 'app' not in config:
        errors.append("Missing 'app' section in config")
    
    if errors:
        for error in errors:
            logger.error(f"Config validation error: {error}")
        return False
    
    logger.info("Configuration validation passed")
    return True


def get_video_info_summary(video_info):
    """Get a summary string of video information."""
    title = video_info.get('title', 'Unknown')
    uploader = video_info.get('uploader', 'Unknown')
    duration = format_duration(video_info.get('duration'))
    view_count = video_info.get('view_count', 0)
    
    return f"'{title}' by {uploader} ({duration}, {view_count:,} views)"


def ensure_directories():
    """Ensure all required directories exist."""
    directories = [
        "data",
        "data/videos",
        "logs",
        "config"
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)


def get_disk_usage(path="."):
    """Get disk usage information for a given path."""
    try:
        import shutil
        total, used, free = shutil.disk_usage(path)
        return {
            'total': total,
            'used': used,
            'free': free,
            'total_gb': total / (1024**3),
            'used_gb': used / (1024**3),
            'free_gb': free / (1024**3),
            'usage_percent': (used / total) * 100
        }
    except Exception:
        return None


def check_system_requirements():
    """Check if system meets requirements for the application."""
    logger = logging.getLogger(__name__)
    
    # Check disk space
    disk_info = get_disk_usage()
    if disk_info and disk_info['free_gb'] < 1.0:  # Less than 1GB free
        logger.warning(f"Low disk space: {disk_info['free_gb']:.1f}GB free")
    
    # Check if required files exist
    required_files = [
        "config/config.yaml",
        "config/youtube_credentials.json"
    ]
    
    missing_files = []
    for file_path in required_files:
        if not Path(file_path).exists():
            missing_files.append(file_path)
    
    if missing_files:
        logger.error(f"Missing required files: {', '.join(missing_files)}")
        return False
    
    return True