"""Configuration management for the enrichment service."""

from typing import Optional
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    # Azure AI Search Configuration
    azure_search_endpoint: str = Field(..., description="Azure AI Search service endpoint")
    azure_search_key: Optional[str] = Field(
        default=None, 
        description="Azure AI Search API key (optional if using Managed Identity)"
    )
    azure_search_index_name: str = Field(default="recipes-index", description="Index name")

    # Azure App Insights Configuration (Optional)
    applicationinsights_connection_string: Optional[str] = Field(
        default=None, description="Application Insights connection string (optional)"
    )
    enable_app_insights: bool = Field(
        default=True, 
        description="Enable Azure Application Insights telemetry (requires connection string)"
    )

    # Embedding Configuration
    embedding_provider: str = Field(
        default="sentence-transformers",
        description="Embedding provider: 'sentence-transformers' or 'azure-openai'"
    )
    
    # Sentence-Transformers Configuration (for local embeddings)
    embedding_model_name: str = Field(
        default="all-MiniLM-L6-v2",
        description="Sentence-transformers model name"
    )
    embedding_dimensions: int = Field(
        default=384,
        description="Embedding vector dimensions (384 for all-MiniLM-L6-v2, 1536 for Azure OpenAI)"
    )
    embedding_device: str = Field(
        default="cpu",
        description="Device for sentence-transformers model (cpu or cuda)"
    )
    
    # Azure OpenAI Configuration (for cloud embeddings)
    azure_openai_endpoint: Optional[str] = Field(
        default=None,
        description="Azure OpenAI endpoint (required if using azure-openai provider)"
    )
    azure_openai_api_key: Optional[str] = Field(
        default=None,
        description="Azure OpenAI API key (optional if using Managed Identity)"
    )
    azure_openai_embedding_deployment: str = Field(
        default="text-embedding-ada-002",
        description="Azure OpenAI embedding deployment name"
    )
    azure_openai_api_version: str = Field(
        default="2024-02-01",
        description="Azure OpenAI API version"
    )

    # Service Configuration
    log_level: str = Field(default="INFO", description="Logging level")
    batch_size: int = Field(default=50, description="Batch size for processing documents")
    max_retries: int = Field(default=3, description="Maximum retry attempts")
    enrichment_interval_seconds: int = Field(
        default=60,
        description="Interval between enrichment runs (seconds)"
    )

    # Feature Flags
    enable_embedding_enricher: bool = Field(default=True, description="Enable embedding enrichment")
    enable_ingredients_enricher: bool = Field(default=True, description="Enable ingredients enrichment")
    enable_equipment_enricher: bool = Field(default=True, description="Enable equipment extraction")
    enable_nutritional_enricher: bool = Field(default=False, description="Enable nutritional enrichment")

    # Environment
    environment: str = Field(default="development", description="Environment name")

    @model_validator(mode='after')
    def validate_configuration(self):
        """Validate configuration settings."""
        # Validate App Insights
        if self.enable_app_insights and not self.applicationinsights_connection_string:
            # Disable App Insights if no connection string provided
            self.enable_app_insights = False
        
        # Validate embedding provider
        if self.embedding_provider not in ["sentence-transformers", "azure-openai"]:
            raise ValueError(
                f"Invalid embedding_provider: {self.embedding_provider}. "
                f"Must be 'sentence-transformers' or 'azure-openai'"
            )
        
        # Validate Azure OpenAI configuration if that provider is selected
        if self.enable_embedding_enricher and self.embedding_provider == "azure-openai":
            if not self.azure_openai_endpoint:
                raise ValueError(
                    "AZURE_OPENAI_ENDPOINT is required when using azure-openai embedding provider"
                )
        
        return self


# Global settings instance
settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get or create the global settings instance."""
    global settings
    if settings is None:
        settings = Settings()
    return settings

