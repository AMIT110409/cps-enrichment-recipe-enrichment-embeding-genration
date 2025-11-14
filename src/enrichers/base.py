"""Base class for all enrichers."""

from abc import ABC, abstractmethod
from typing import List, Dict, Any

from src.logging_config import get_logger
from src.metrics import track_enrichment_operation

logger = get_logger(__name__)


class BaseEnricher(ABC):
    """Abstract base class for all enrichment modules.
    
    All enrichers should inherit from this class and implement the enrich method.
    """

    def __init__(self, enabled: bool = True):
        """Initialize the enricher.
        
        Args:
            enabled: Whether this enricher is enabled
        """
        self.enabled = enabled
        self.enricher_name = self.__class__.__name__
        
        logger.info(
            f"Initializing {self.enricher_name}",
            extra={"enabled": self.enabled}
        )

    @abstractmethod
    async def enrich(self, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Enrich the provided documents.
        
        Args:
            documents: List of documents to enrich
            
        Returns:
            List of enriched documents
            
        Raises:
            Exception: If enrichment fails
        """
        pass

    async def process_batch(self, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process a batch of documents with this enricher.
        
        Args:
            documents: List of documents to enrich
            
        Returns:
            List of enriched documents
        """
        if not self.enabled:
            logger.info(f"{self.enricher_name} is disabled, skipping enrichment")
            return documents

        if not documents:
            logger.warning(f"{self.enricher_name} received empty document list")
            return documents

        logger.info(
            f"Processing batch with {self.enricher_name}",
            extra={"document_count": len(documents)}
        )

        try:
            enriched_docs = await self.enrich(documents)
            logger.info(
                f"{self.enricher_name} completed successfully",
                extra={"document_count": len(enriched_docs)}
            )
            return enriched_docs
        except Exception as e:
            logger.error(
                f"{self.enricher_name} failed: {str(e)}",
                extra={"error": str(e), "document_count": len(documents)}
            )
            raise

    def is_enabled(self) -> bool:
        """Check if this enricher is enabled.
        
        Returns:
            True if enabled, False otherwise
        """
        return self.enabled

    def get_name(self) -> str:
        """Get the enricher name.
        
        Returns:
            Enricher class name
        """
        return self.enricher_name

