"""Base interface for embedding enrichers."""

from abc import abstractmethod
from typing import List, Dict, Any
from src.enrichers.base import BaseEnricher
from src.logging_config import get_logger

logger = get_logger(__name__)


class BaseEmbeddingEnricher(BaseEnricher):
    """Abstract base class specifically for embedding enrichers.
    
    This defines the contract that all embedding providers must implement.
    All embedding enrichers should inherit from this class and implement
    the abstract methods.
    """
    
    @abstractmethod
    def _prepare_text_for_embedding(self, document: Dict[str, Any]) -> str:
        """Prepare document text for embedding generation.
        
        This method should combine relevant document fields into a single
        text string suitable for embedding generation.
        
        Args:
            document: Recipe document
            
        Returns:
            Combined text string for embedding
        """
        pass
    
    @abstractmethod
    def _generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts.
        
        This is the provider-specific implementation that each enricher
        must implement (sentence-transformers, Azure OpenAI, etc.)
        
        Args:
            texts: List of texts to generate embeddings for
            
        Returns:
            List of embedding vectors (one per input text)
            
        Raises:
            Exception: If embedding generation fails
        """
        pass
    
    @abstractmethod
    def get_provider_name(self) -> str:
        """Get the name of this embedding provider.
        
        Returns:
            Provider name (e.g., 'sentence-transformers', 'azure-openai')
        """
        pass
    
    @abstractmethod
    def get_model_name(self) -> str:
        """Get the specific model name being used.
        
        Returns:
            Model identifier (e.g., 'all-MiniLM-L6-v2', 'text-embedding-ada-002')
        """
        pass
    
    def _add_embedding_metadata(
        self, 
        doc: Dict[str, Any], 
        embedding: List[float]
    ) -> None:
        """Add embedding metadata to document.
        
        This is common logic shared by all embedding enrichers.
        Subclasses can override to add provider-specific metadata.
        
        Args:
            doc: Document to add metadata to
            embedding: Generated embedding vector
        """
        doc["embedding"] = embedding
        doc["embedding_dimensions"] = len(embedding)
        doc["embedding_provider"] = self.get_provider_name()
        doc["embedding_model"] = self.get_model_name()
    
    async def enrich(self, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Enrich documents with embeddings.
        
        Only generates embeddings for documents with needsEnrichment=true.
        Documents with needsEnrichment=false are returned as-is.
        
        Args:
            documents: List of recipe documents
            
        Returns:
            Documents with embedding fields added (for those that needed enrichment)
        """
        if not documents:
            return documents
        
        try:
            # Filter documents that need embedding enrichment
            docs_needing_enrichment = [
                (idx, doc) for idx, doc in enumerate(documents) 
                if doc.get("needsEnrichment", True)  # Default to True if flag not set
            ]
            
            if not docs_needing_enrichment:
                logger.info(
                    "No documents need embedding enrichment (all have needsEnrichment=false)",
                    extra={"provider": self.get_provider_name()}
                )
                return documents
            
            logger.debug(
                f"Filtering documents for embedding enrichment",
                extra={
                    "total": len(documents),
                    "needsEnrichment": len(docs_needing_enrichment),
                    "provider": self.get_provider_name()
                }
            )
            
            # Prepare texts only for documents needing enrichment
            indices_to_enrich = [idx for idx, _ in docs_needing_enrichment]
            docs_to_enrich = [doc for _, doc in docs_needing_enrichment]
            texts = [self._prepare_text_for_embedding(doc) for doc in docs_to_enrich]
            
            logger.debug(
                f"Prepared {len(texts)} texts for embedding generation",
                extra={"provider": self.get_provider_name()}
            )
            
            # Generate embeddings in batch (provider-specific)
            embeddings = self._generate_embeddings(texts)
            
            # Add embeddings only to the documents that were enriched
            enriched_count = 0
            for doc, embedding in zip(docs_to_enrich, embeddings):
                self._add_embedding_metadata(doc, embedding)
                enriched_count += 1
                
                logger.debug(
                    f"Generated embedding for document",
                    extra={
                        "document_id": doc.get("id", "unknown"),
                        "embedding_length": len(embedding),
                        "provider": self.get_provider_name()
                    }
                )
            
            logger.info(
                f"Successfully enriched {enriched_count} documents with {self.get_provider_name()} embeddings",
                extra={
                    "count": enriched_count,
                    "skipped": len(documents) - enriched_count,
                    "provider": self.get_provider_name(),
                    "model": self.get_model_name()
                }
            )
            
            return documents
            
        except Exception as e:
            logger.error(
                f"Failed to enrich documents with {self.get_provider_name()} embeddings: {str(e)}",
                extra={
                    "error": str(e), 
                    "document_count": len(documents),
                    "provider": self.get_provider_name()
                }
            )
            # Return documents without embeddings rather than failing completely
            return documents

