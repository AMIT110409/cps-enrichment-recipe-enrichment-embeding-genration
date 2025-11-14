"""Factory for creating embedding enrichers based on configuration."""

from typing import Optional
from src.enrichers.base_embedding_enricher import BaseEmbeddingEnricher
from src.config import Settings, get_settings
from src.logging_config import get_logger

logger = get_logger(__name__)


class EmbeddingEnricherFactory:
    """Factory for creating embedding enrichers based on configuration.
    
    This factory encapsulates the logic for selecting and instantiating
    the appropriate embedding provider based on application settings.
    """
    
    @staticmethod
    def create_enricher(settings: Optional[Settings] = None) -> Optional[BaseEmbeddingEnricher]:
        """Create the appropriate embedding enricher based on configuration.
        
        Args:
            settings: Application settings (uses global settings if not provided)
            
        Returns:
            Configured embedding enricher instance, or None if disabled
            
        Raises:
            ValueError: If unknown provider is specified
            ImportError: If provider-specific dependencies are missing
        """
        if settings is None:
            settings = get_settings()
        
        # Check if embedding enrichment is enabled
        if not settings.enable_embedding_enricher:
            logger.info("Embedding enricher is disabled in configuration")
            return None
        
        provider = settings.embedding_provider.lower()
        
        logger.info(
            f"Creating embedding enricher with provider: {provider}",
            extra={"provider": provider}
        )
        
        try:
            if provider == "sentence-transformers":
                return EmbeddingEnricherFactory._create_sentence_transformers_enricher()
            
            elif provider == "azure-openai":
                return EmbeddingEnricherFactory._create_azure_openai_enricher()
            
            else:
                raise ValueError(
                    f"Unknown embedding provider: {provider}. "
                    f"Supported providers: 'sentence-transformers', 'azure-openai'"
                )
        
        except ImportError as e:
            logger.error(
                f"Failed to import dependencies for provider '{provider}': {str(e)}",
                extra={"provider": provider, "error": str(e)}
            )
            raise
        except Exception as e:
            logger.error(
                f"Failed to create embedding enricher for provider '{provider}': {str(e)}",
                extra={"provider": provider, "error": str(e)}
            )
            raise
    
    @staticmethod
    def _create_sentence_transformers_enricher() -> BaseEmbeddingEnricher:
        """Create a Sentence-Transformers embedding enricher.
        
        Returns:
            Configured SentenceTransformersEmbeddingEnricher instance
        """
        from src.enrichers.embedding_enricher import SentenceTransformersEmbeddingEnricher
        
        logger.debug("Creating Sentence-Transformers embedding enricher (local)")
        return SentenceTransformersEmbeddingEnricher()
    
    @staticmethod
    def _create_azure_openai_enricher() -> BaseEmbeddingEnricher:
        """Create an Azure OpenAI embedding enricher.
        
        Returns:
            Configured AzureOpenAIEmbeddingEnricher instance
        """
        from src.enrichers.azure_openai_embedding_enricher import AzureOpenAIEmbeddingEnricher
        
        logger.debug("Creating Azure OpenAI embedding enricher (cloud)")
        return AzureOpenAIEmbeddingEnricher()
    
    @staticmethod
    def get_supported_providers() -> list:
        """Get list of supported embedding providers.
        
        Returns:
            List of provider names
        """
        return ["sentence-transformers", "azure-openai"]
    
    @staticmethod
    def validate_provider(provider_name: str) -> bool:
        """Check if a provider name is supported.
        
        Args:
            provider_name: Name of the provider to validate
            
        Returns:
            True if provider is supported, False otherwise
        """
        return provider_name.lower() in EmbeddingEnricherFactory.get_supported_providers()

