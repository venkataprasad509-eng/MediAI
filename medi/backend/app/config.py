from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List
import os
import json


class Settings(BaseSettings):
    # Supabase settings
    supabase_url: str = Field(..., alias="SUPABASE_URL")
    supabase_service_role_key: str = Field(..., alias="SUPABASE_SERVICE_ROLE_KEY")
    supabase_jwt_secret: str = Field(..., alias="SUPABASE_JWT_SECRET")
    
    # AI/ML settings
    groq_api_key: str = Field(..., alias="GROQ_API_KEY")
    
    # External APIs
    mapbox_api_key: str = Field("", alias="MAPBOX_API_KEY")
    
    # Server settings
    cors_origins: List[str] = Field(
        default=["http://localhost:5173"], 
        alias="CORS_ORIGINS"
    )
    environment: str = Field(default="development", alias="ENVIRONMENT")
    debug: bool = Field(default=True, alias="DEBUG")
    
    # Database connection settings (for direct asyncpg connections)
    db_pool_min_size: int = Field(default=5, alias="DB_POOL_MIN_SIZE")
    db_pool_max_size: int = Field(default=20, alias="DB_POOL_MAX_SIZE")
    
    # JWT settings
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    
    # File storage settings
    max_file_size_mb: int = Field(default=10, alias="MAX_FILE_SIZE_MB")
    
    # Rate limiting
    rate_limit_per_minute: int = Field(default=60, alias="RATE_LIMIT_PER_MINUTE")
    
    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"),
        env_file_encoding="utf-8"
    )
    
    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            v = v.strip()
            # Handle JSON array format: ["url1","url2"]
            if v.startswith("["):
                try:
                    return json.loads(v)
                except json.JSONDecodeError:
                    pass
            # Handle plain comma-separated: url1,url2
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v
    
    @field_validator("environment")
    @classmethod
    def validate_environment(cls, v):
        allowed = ["development", "staging", "production"]
        if v not in allowed:
            raise ValueError(f"Environment must be one of: {allowed}")
        return v
    
    @property
    def is_production(self) -> bool:
        return self.environment == "production"
    
    @property
    def is_development(self) -> bool:
        return self.environment == "development"


# Create settings instance
settings = Settings()