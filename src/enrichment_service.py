"""Main enrichment service orchestrator."""

from typing import List, Dict, Any
import asyncio

from src.enrichers import (
    BaseEnricher,
    EmbeddingEnricherFactory,
    IngredientsEnricher,
    EquipmentEnricher
)
from src.azure_search_client import get_search_client
from src.config import get_settings
from src.logging_config import get_logger
from src.metrics import get_metrics_client

logger = get_logger(__name__)


class EnrichmentService:
    """Main service for orchestrating recipe enrichment."""

    def __init__(self):
        """Initialize the enrichment service."""
        self.settings = get_settings()
        self.metrics = get_metrics_client()
        self.search_client = get_search_client()
        
        # Initialize enrichers
        self.enrichers: List[BaseEnricher] = self._initialize_enrichers()
        
        logger.info(
            "EnrichmentService initialized",
            extra={
                "enrichers": [e.get_name() for e in self.enrichers if e.is_enabled()],
                "batch_size": self.settings.batch_size
            }
        )

    def _initialize_enrichers(self) -> List[BaseEnricher]:
        """Initialize all enrichment modules.
        
        Returns:
            List of enricher instances
        """
        enrichers = []
        
        # Use factory to create embedding enricher based on configuration
        try:
            embedding_enricher = EmbeddingEnricherFactory.create_enricher(self.settings)
            if embedding_enricher:
                enrichers.append(embedding_enricher)
                logger.info(
                    f"Embedding enricher created successfully",
                    extra={
                        "provider": embedding_enricher.get_provider_name(),
                        "model": embedding_enricher.get_model_name()
                    }
                )
        except ValueError as e:
            logger.error(
                f"Failed to create embedding enricher: {str(e)}",
                extra={"error": str(e)}
            )
        except Exception as e:
            logger.error(
                f"Unexpected error creating embedding enricher: {str(e)}",
                extra={"error": str(e)}
            )
        
        # Add other enrichers
        enrichers.extend([
            IngredientsEnricher(),
            EquipmentEnricher(),
            # Add more enrichers here as needed
        ])
        
        # Filter to only enabled enrichers
        enabled_enrichers = [e for e in enrichers if e.is_enabled()]
        
        logger.info(
            f"Initialized {len(enabled_enrichers)} enabled enrichers",
            extra={
                "enabled": [e.get_name() for e in enabled_enrichers],
                "disabled": [e.get_name() for e in enrichers if not e.is_enabled()]
            }
        )
        
        return enabled_enrichers

    async def enrich_batch(self, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Enrich a batch of documents through all enrichers.
        
        Args:
            documents: List of documents to enrich
            
        Returns:
            List of enriched documents
        """
        if not documents:
            logger.warning("No documents to enrich")
            return []

        enriched_docs = documents
        
        # Process through each enricher sequentially
        for enricher in self.enrichers:
            try:
                logger.info(
                    f"Running enricher: {enricher.get_name()}",
                    extra={
                        "enricher": enricher.get_name(),
                        "document_count": len(enriched_docs)
                    }
                )
                
                enriched_docs = await enricher.process_batch(enriched_docs)
                
            except Exception as e:
                logger.error(
                    f"Enricher {enricher.get_name()} failed: {str(e)}",
                    extra={
                        "enricher": enricher.get_name(),
                        "error": str(e)
                    }
                )
                # Continue with other enrichers even if one fails
                self.metrics.track_error(enricher.get_name(), type(e).__name__)
        
        # Mark documents as enriched
        for doc in enriched_docs:
            doc["needsEnrichment"] = False
            doc["enrichment_version"] = "1.0"
        
        return enriched_docs

    async def process_pending_documents(self) -> Dict[str, Any]:
        """Process all documents that need enrichment.
        
        Returns:
            Dictionary with processing statistics
        """
        logger.info("Starting enrichment process")
        
        stats = {
            "documents_retrieved": 0,
            "documents_enriched": 0,
            "documents_updated": 0,
            "documents_failed": 0,
            "errors": []
        }
        
        try:
            # Get documents needing enrichment
            with self.metrics.track_operation("retrieve_documents"):
                documents = self.search_client.get_documents_needing_enrichment(
                    batch_size=self.settings.batch_size
                )
            
            stats["documents_retrieved"] = len(documents)
            
            if not documents:
                logger.info("No documents need enrichment")
                return stats
            
            logger.info(
                f"Found {len(documents)} documents needing enrichment",
                extra={"count": len(documents)}
            )
            
            # Enrich the documents
            with self.metrics.track_operation("enrich_batch"):
                enriched_docs = await self.enrich_batch(documents)
            
            stats["documents_enriched"] = len(enriched_docs)
            
            # Update documents in search index
            with self.metrics.track_operation("update_documents"):
                result = self.search_client.update_documents(enriched_docs)
            
            stats["documents_updated"] = result["succeeded"]
            stats["documents_failed"] = result["failed"]
            
            logger.info(
                "Enrichment process completed",
                extra={
                    "retrieved": stats["documents_retrieved"],
                    "enriched": stats["documents_enriched"],
                    "updated": stats["documents_updated"],
                    "failed": stats["documents_failed"]
                }
            )
            
        except Exception as e:
            error_msg = f"Enrichment process failed: {str(e)}"
            logger.error(error_msg, extra={"error": str(e)})
            stats["errors"].append(error_msg)
            self.metrics.track_error("EnrichmentService", type(e).__name__)
        
        return stats

    async def run_continuous(self):
        """Run the enrichment service continuously.
        
        This will process documents at regular intervals.
        """
        logger.info(
            "Starting continuous enrichment service",
            extra={"interval_seconds": self.settings.enrichment_interval_seconds}
        )
        
        while True:
            try:
                stats = await self.process_pending_documents()
                
                # Log summary
                logger.info(
                    "Enrichment cycle completed",
                    extra=stats
                )
                
                # Wait before next cycle
                await asyncio.sleep(self.settings.enrichment_interval_seconds)
                
            except KeyboardInterrupt:
                logger.info("Received shutdown signal, stopping service")
                break
            except Exception as e:
                logger.error(
                    f"Unexpected error in continuous run: {str(e)}",
                    extra={"error": str(e)}
                )
                # Wait before retrying
                await asyncio.sleep(self.settings.enrichment_interval_seconds)

    def shutdown(self):
        """Cleanup resources on shutdown."""
        logger.info("Shutting down enrichment service")
        self.search_client.close()

