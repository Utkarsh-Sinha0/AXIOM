"""
AXIOM Urban V2.0 - Application Configuration

Uses pydantic-settings for type-safe environment variable loading.
"""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "AXIOM Urban V4.0"
    app_version: str = "4.0.0"
    debug: bool = False
    cors_origins: str = ""

    # Logging
    log_level: str = "INFO"
    log_format: str = "console"

    # Database (PostgreSQL 17 + PostGIS 3.5)
    database_url: str = "postgresql+asyncpg://axiom:axiom_secret@localhost:5432/axiom"

    # Redis 8
    redis_url: str = "redis://localhost:6379/0"

    # Gemini AI
    gemini_api_key: str = ""
    gemini_api_keys: str = ""
    gemini_model: str = "gemini-3"

    # Mapbox (MapGL) API
    mapbox_access_token: str = ""
    # Public Mapbox token for client-side usage (pk.*)
    mapbox_public_token: str = ""
    mapbox_directions_base_url: str = "https://api.mapbox.com/directions/v5/mapbox"

    # External data enrichment
    external_data_enabled: bool = True
    external_data_timeout_sec: int = 10

    # SUMO pipeline
    sumo_enabled: bool = True
    sumo_default_duration_sec: int = 3600
    sumo_default_vehicle_count: int = 1200
    enable_geojson_exact_sumo: bool = True
    enable_claim_level_citations: bool = True
    enable_consolidated_pdf: bool = True
    engine_strict_mode: bool = True

    # Startup behavior (tests often disable these)
    db_init_on_startup: bool = True
    rag_warmup_on_startup: bool = True

    # Report output caps
    report_risk_point_cap: int = 80

    # RAG Configuration
    rag_enabled: bool = True
    rag_embedding_model: str = "all-MiniLM-L6-v2"

    # Physics Engine (gRPC)
    physics_grpc_url: str = "localhost:50051"

    # Agent Configuration
    agent_timeout_sec: int = 300
    max_concurrent_jobs: int = 2

    # Server Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Report Storage (will be overridden on Windows)
    reports_dir: str = "/var/lib/axiom/reports"
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Use Windows-friendly default if on Windows
        import os
        import platform
        if platform.system() == "Windows" and self.reports_dir == "/var/lib/axiom/reports":
            self.reports_dir = os.path.join(os.getcwd(), "reports")

    # Rate Limiting
    rate_limit_enabled: bool = True
    rate_limit_requests: int = 10
    rate_limit_window_sec: int = 60
    rate_limit_allowlist: str = ""

    @property
    def sync_database_url(self) -> str:
        """Get synchronous database URL for Alembic."""
        return self.database_url.replace("+asyncpg", "")

    @property
    def gemini_api_key_list(self) -> list[str]:
        """Get a de-duplicated list of Gemini API keys."""
        keys: list[str] = []
        if self.gemini_api_keys:
            keys.extend([k.strip() for k in self.gemini_api_keys.split(",") if k.strip()])
        if self.gemini_api_key:
            primary = self.gemini_api_key.strip()
            if primary and primary not in keys:
                keys.insert(0, primary)
        return keys

    @property
    def has_gemini_keys(self) -> bool:
        """Return True if at least one Gemini API key is configured."""
        return bool(self.gemini_api_key_list)

    @property
    def rate_limit_allowlist_entries(self) -> list[str]:
        """Get parsed rate limit allowlist entries."""
        if not self.rate_limit_allowlist:
            return []
        return [entry.strip() for entry in self.rate_limit_allowlist.split(",") if entry.strip()]


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
