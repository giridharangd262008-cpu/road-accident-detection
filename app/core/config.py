"""
Configuration module for Road Accident Detection System.
Loads settings from environment variables and config.yaml
"""
import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings
from functools import lru_cache
import yaml


class Settings(BaseSettings):
    """Application settings loaded from .env and config.yaml"""
    
    # Database Configuration
    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_USER: str = "root"
    DB_PASSWORD: str = ""
    DB_NAME: str = "accident_detection"
    
    # Model Configuration
    MODEL_PATH: str = "models/accident_yolov8.pt"
    FALLBACK_MODEL_PATH: str = "models/yolov8n.pt"
    CONFIDENCE_THRESHOLD: float = 0.65
    IOU_THRESHOLD: float = 0.45
    IMG_SIZE: int = 640
    DEVICE: str = "cpu"
    
    # Processing Configuration
    FRAME_SAMPLING_RATE: int = 5
    ACCIDENT_COOLDOWN: int = 30
    MAX_FRAMES_PER_VIDEO: int = 1000
    
    # Application Configuration
    DEBUG: bool = False
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    MEDIA_DIR: str = "app/media"
    MAX_FILE_SIZE: int = 524288000  # 500MB
    
    # Logging Configuration
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "app/logs/app.log"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached settings instance.
    Loads from .env first, then overrides with config.yaml if available.
    """
    settings = Settings()
    
    # Override with config.yaml if it exists
    config_path = Path("config.yaml")
    if config_path.exists():
        with open(config_path, "r") as f:
            config = yaml.safe_load(f)
            
            # Update settings from config.yaml
            if config:
                # Database settings
                if "database" in config:
                    db_config = config["database"]
                    settings.DB_HOST = db_config.get("host", settings.DB_HOST)
                    settings.DB_PORT = db_config.get("port", settings.DB_PORT)
                    settings.DB_USER = db_config.get("user", settings.DB_USER)
                    settings.DB_PASSWORD = db_config.get("password", settings.DB_PASSWORD)
                    settings.DB_NAME = db_config.get("name", settings.DB_NAME)
                
                # Model settings
                if "model" in config:
                    model_config = config["model"]
                    settings.MODEL_PATH = model_config.get("primary_path", settings.MODEL_PATH)
                    settings.FALLBACK_MODEL_PATH = model_config.get(
                        "fallback_path", settings.FALLBACK_MODEL_PATH
                    )
                    settings.CONFIDENCE_THRESHOLD = model_config.get(
                        "confidence_threshold", settings.CONFIDENCE_THRESHOLD
                    )
                    settings.IOU_THRESHOLD = model_config.get("iou_threshold", settings.IOU_THRESHOLD)
                    settings.IMG_SIZE = model_config.get("img_size", settings.IMG_SIZE)
                    settings.DEVICE = model_config.get("device", settings.DEVICE)
                
                # Processing settings
                if "processing" in config:
                    proc_config = config["processing"]
                    settings.FRAME_SAMPLING_RATE = proc_config.get(
                        "frame_sampling_rate", settings.FRAME_SAMPLING_RATE
                    )
                    settings.ACCIDENT_COOLDOWN = proc_config.get(
                        "accident_cooldown", settings.ACCIDENT_COOLDOWN
                    )
                    settings.MAX_FRAMES_PER_VIDEO = proc_config.get(
                        "max_frames_per_video", settings.MAX_FRAMES_PER_VIDEO
                    )
                
                # App settings
                if "app" in config:
                    app_config = config["app"]
                    settings.DEBUG = app_config.get("debug", settings.DEBUG)
                    settings.HOST = app_config.get("host", settings.HOST)
                    settings.PORT = app_config.get("port", settings.PORT)
                    settings.MEDIA_DIR = app_config.get("media_dir", settings.MEDIA_DIR)
                    settings.MAX_FILE_SIZE = app_config.get("max_file_size", settings.MAX_FILE_SIZE)
    
    return settings


def get_database_url() -> str:
    """Generate SQLAlchemy database URL from settings"""
    settings = get_settings()
    return (
        f"mysql+pymysql://{settings.DB_USER}:{settings.DB_PASSWORD}"
        f"@{settings.DB_HOST}:{settings.DB_PORT}/{settings.DB_NAME}"
        f"?charset=utf8mb4"
    )


# Create necessary directories on import
def create_directories():
    """Create necessary directories if they don't exist"""
    settings = get_settings()
    directories = [
        settings.MEDIA_DIR,
        f"{settings.MEDIA_DIR}/uploads",
        f"{settings.MEDIA_DIR}/processed",
        "app/logs",
        "models",
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)


# Initialize directories
create_directories()
