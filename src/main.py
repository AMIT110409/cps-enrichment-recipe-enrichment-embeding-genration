"""Main entry point for the recipe enrichment service."""

import asyncio
import signal
import sys
from typing import Optional

from src.config import get_settings
from src.logging_config import setup_logging, get_logger
from src.metrics import get_metrics_client
from src.enrichment_service import EnrichmentService


# Global service instance for signal handling
service: Optional[EnrichmentService] = None


def signal_handler(signum, frame):
    """Handle shutdown signals gracefully."""
    logger = get_logger(__name__)
    logger.info(f"Received signal {signum}, initiating shutdown")
    
    if service:
        service.shutdown()
    
    sys.exit(0)


async def main():
    """Main application entry point."""
    global service
    
    # Setup logging first
    setup_logging()
    logger = get_logger(__name__)
    
    logger.info("Starting Recipe Enrichment Service")
    
    try:
        # Load configuration
        settings = get_settings()
        logger.info(
            "Configuration loaded",
            extra={
                "environment": settings.environment,
                "index_name": settings.azure_search_index_name,
                "batch_size": settings.batch_size
            }
        )
        
        # Initialize metrics
        metrics = get_metrics_client()
        logger.info("Metrics client initialized")
        
        # Initialize service
        service = EnrichmentService()
        
        # Register signal handlers
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        # Run the service continuously
        await service.run_continuous()
        
    except Exception as e:
        logger.error(
            f"Fatal error in main: {str(e)}",
            extra={"error": str(e)}
        )
        sys.exit(1)


def run():
    """Run the service using asyncio."""
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nShutdown complete")


if __name__ == "__main__":
    run()

