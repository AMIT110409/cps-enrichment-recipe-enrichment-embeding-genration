"""Azure OpenAI embedding enricher for cloud-based embeddings."""

from typing import List, Dict, Any, Union
import time
from openai import AzureOpenAI
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from azure.core.credentials import AzureKeyCredential

from src.enrichers.base_embedding_enricher import BaseEmbeddingEnricher
from src.config import get_settings
from src.logging_config import get_logger
from src.metrics import track_enrichment_operation, get_metrics_client

logger = get_logger(__name__)


class AzureOpenAIEmbeddingEnricher(BaseEmbeddingEnricher):
    """Enricher that generates embeddings using Azure OpenAI."""

    def __init__(self):
        """Initialize the Azure OpenAI embedding enricher."""
        settings = get_settings()
        super().__init__(enabled=settings.enable_embedding_enricher)
        
        self.settings = settings
        self.metrics = get_metrics_client()
        
        # Initialize Azure OpenAI client with authentication fallback
        self.client = self._initialize_client()
        
        logger.info(
            "AzureOpenAIEmbeddingEnricher initialized",
            extra={
                "endpoint": settings.azure_openai_endpoint,
                "deployment": settings.azure_openai_embedding_deployment,
                "dimensions": settings.embedding_dimensions
            }
        )

    def _initialize_client(self) -> AzureOpenAI:
        """Initialize Azure OpenAI client with authentication fallback.
        
        Returns:
            Configured AzureOpenAI client
        """
        # Try Managed Identity first, fall back to API key
        if self.settings.azure_openai_api_key:
            logger.info("Using API Key authentication for Azure OpenAI")
            return AzureOpenAI(
                api_key=self.settings.azure_openai_api_key,
                api_version=self.settings.azure_openai_api_version,
                azure_endpoint=self.settings.azure_openai_endpoint
            )
        else:
            # Use Managed Identity
            logger.info("Using Managed Identity authentication for Azure OpenAI")
            token_provider = get_bearer_token_provider(
                DefaultAzureCredential(),
                "https://cognitiveservices.azure.com/.default"
            )
            return AzureOpenAI(
                api_version=self.settings.azure_openai_api_version,
                azure_endpoint=self.settings.azure_openai_endpoint,
                azure_ad_token_provider=token_provider
            )
    
    def get_provider_name(self) -> str:
        """Get the name of this embedding provider.
        
        Returns:
            Provider name
        """
        return "azure-openai"
    
    def get_model_name(self) -> str:
        """Get the specific model name being used.
        
        Returns:
            Model identifier
        """
        return f"azure-openai-{self.settings.azure_openai_embedding_deployment}"

    def _prepare_text_for_embedding(self, document: Dict[str, Any]) -> str:
        """Prepare document text for embedding generation.
        
        Args:
            document: Recipe document
            
        Returns:
            Combined text string for embedding
        """
        # Combine relevant fields for embedding
        parts = []
        
        if "title" in document:
            parts.append(f"Title: {document['title']}")
        
        if "description" in document:
            parts.append(f"Description: {document['description']}")
        
        if "ingredients" in document:
            ingredients = document.get("ingredients", [])
            if isinstance(ingredients, list):
                parts.append(f"Ingredients: {', '.join(str(i) for i in ingredients)}")
            else:
                parts.append(f"Ingredients: {ingredients}")
        
        if "instructions" in document:
            parts.append(f"Instructions: {document['instructions']}")
        
        if "cuisine" in document:
            parts.append(f"Cuisine: {document['cuisine']}")
        
        if "dietary_tags" in document:
            tags = document.get("dietary_tags", [])
            if isinstance(tags, list):
                parts.append(f"Dietary Tags: {', '.join(tags)}")
        
        return " | ".join(parts)

    def _generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts using Azure OpenAI.
        
        Args:
            texts: List of texts to generate embeddings for
            
        Returns:
            List of embedding vectors
        """
        start_time = time.time()
        
        try:
            # Generate embeddings for all texts in batch
            response = self.client.embeddings.create(
                input=texts,
                model=self.settings.azure_openai_embedding_deployment
            )
            
            duration = time.time() - start_time
            self.metrics.track_api_call(
                f"azure_openai_embeddings_{self.settings.azure_openai_embedding_deployment}", 
                duration, 
                "success"
            )
            
            # Extract embeddings from response
            embeddings = [item.embedding for item in response.data]
            
            logger.debug(
                f"Generated {len(embeddings)} embeddings using Azure OpenAI",
                extra={
                    "count": len(embeddings),
                    "duration": duration,
                    "avg_per_doc": duration / len(texts) if texts else 0,
                    "model": self.settings.azure_openai_embedding_deployment
                }
            )
            
            return embeddings
            
        except Exception as e:
            duration = time.time() - start_time
            self.metrics.track_api_call(
                f"azure_openai_embeddings_{self.settings.azure_openai_embedding_deployment}",
                duration,
                "failure"
            )
            logger.error(
                f"Failed to generate embeddings with Azure OpenAI: {str(e)}",
                extra={"error": str(e), "text_count": len(texts)}
            )
            raise

