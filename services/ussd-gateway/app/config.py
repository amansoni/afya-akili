"""
Configuration and settings for USSD Gateway
"""

from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    """Application settings from environment variables"""
    
    # Service Configuration
    REDIS_URL: str = "redis://:password@redis:6379/0"
    RABBITMQ_URL: str = "amqp://guest:guest@rabbitmq:5672/"
    COUCHDB_URL: str = "http://admin:password@couchdb:5984"
    
    # MNO API Configuration
    MNO_API_KEY: str = "test-key"
    MNO_API_SECRET: str = "test-secret"
    
    # Security
    ARGON2_SALT: str = "afya_akili_salt_v1"
    
    # Logging
    LOG_LEVEL: str = "INFO"
    
    # Session Management
    SESSION_TTL_MINUTES: int = 15
    MAX_SESSION_ATTEMPTS: int = 3
    
    # Feature Flags
    ENABLE_SMS_OTP: bool = True
    ENABLE_PANIC_WIPE: bool = True
    ENABLE_SHARED_PHONE_PROTECTION: bool = True
    
    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
