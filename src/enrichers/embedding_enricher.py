"""Embedding enricher using sentence-transformers (local models)."""

from typing import List, Dict, Any
import torch
from sentence_transformers import SentenceTransformer

from src.enrichers.base_embedding_enricher import BaseEmbeddingEnricher
from src.config import get_settings
from src.logging_config import get_logger
from src.metrics import track_enrichment_operation, get_metrics_client
import time

logger = get_logger(__name__)


class SentenceTransformersEmbeddingEnricher(BaseEmbeddingEnricher):
    """Enricher that generates embeddings for recipe text using sentence-transformers (local)."""

    def __init__(self):
        """Initialize the embedding enricher."""
        settings = get_settings()
        super().__init__(enabled=settings.enable_embedding_enricher)
        
        self.settings = settings
        self.metrics = get_metrics_client()
        
        # Initialize sentence-transformer model
        logger.info(
            f"Loading embedding model: {settings.embedding_model_name}",
            extra={
                "model": settings.embedding_model_name,
                "device": settings.embedding_device
            }
        )
        
        try:
            self.model = SentenceTransformer(
                settings.embedding_model_name,
                device=settings.embedding_device
            )
            
            # Verify embedding dimensions
            test_embedding = self.model.encode(["test"], show_progress_bar=False)
            actual_dims = test_embedding.shape[1]
            
            if actual_dims != settings.embedding_dimensions:
                logger.warning(
                    f"Embedding dimension mismatch: expected {settings.embedding_dimensions}, got {actual_dims}. "
                    f"Updating configuration to match model output.",
                    extra={
                        "expected": settings.embedding_dimensions,
                        "actual": actual_dims
                    }
                )
                # Update the dimension setting to match actual output
                settings.embedding_dimensions = actual_dims
            
            logger.info(
                "Embedding model loaded successfully",
                extra={
                    "model": settings.embedding_model_name,
                    "dimensions": actual_dims,
                    "device": settings.embedding_device
                }
            )
            
        except Exception as e:
            logger.error(
                f"Failed to load embedding model: {str(e)}",
                extra={"error": str(e), "model": settings.embedding_model_name}
            )
            raise
    
    def get_provider_name(self) -> str:
        """Get the name of this embedding provider.
        
        Returns:
            Provider name
        """
        return "sentence-transformers"
    
    def get_model_name(self) -> str:
        """Get the specific model name being used.
        
        Returns:
            Model identifier
        """
        return self.settings.embedding_model_name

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
        """Generate embeddings for multiple texts using sentence-transformers.
        
        Args:
            texts: List of texts to generate embeddings for
            
        Returns:
            List of embedding vectors
        """
        start_time = time.time()
        
        try:
            # Generate embeddings for all texts in batch
            embeddings = self.model.encode(
                texts,
                show_progress_bar=False,
                convert_to_numpy=True,
                batch_size=len(texts)
            )
            
            duration = time.time() - start_time
            self.metrics.track_api_call(
                f"sentence_transformers_{self.settings.embedding_model_name}", 
                duration, 
                "success"
            )
            
            logger.debug(
                f"Generated {len(embeddings)} embeddings",
                extra={
                    "count": len(embeddings),
                    "duration": duration,
                    "avg_per_doc": duration / len(texts) if texts else 0
                }
            )
            
            # Convert to list of lists for JSON serialization
            return [embedding.tolist() for embedding in embeddings]
            
        except Exception as e:
            duration = time.time() - start_time
            self.metrics.track_api_call(
                f"sentence_transformers_{self.settings.embedding_model_name}",
                duration,
                "failure"
            )
            logger.error(
                f"Failed to generate embeddings: {str(e)}",
                extra={"error": str(e), "text_count": len(texts)}
            )
            raise
