"""Metrics and telemetry integration with Azure Application Insights."""

import time
from typing import Dict, Any, Optional
from contextlib import contextmanager
from functools import wraps

from opencensus.ext.azure import metrics_exporter
from opencensus.ext.azure.log_exporter import AzureLogHandler
from opencensus.stats import aggregation as aggregation_module
from opencensus.stats import measure as measure_module
from opencensus.stats import stats as stats_module
from opencensus.stats import view as view_module
from opencensus.tags import tag_map as tag_map_module

from src.config import get_settings
from src.logging_config import get_logger

logger = get_logger(__name__)


class MetricsClient:
    """Client for sending metrics to Azure Application Insights (optional)."""

    def __init__(self):
        """Initialize the metrics client."""
        self.settings = get_settings()
        self.enabled = (
            self.settings.enable_app_insights and 
            bool(self.settings.applicationinsights_connection_string)
        )
        
        if not self.enabled:
            logger.info(
                "Metrics client disabled - Azure Application Insights not configured",
                extra={
                    "enable_app_insights": self.settings.enable_app_insights,
                    "has_connection_string": bool(self.settings.applicationinsights_connection_string)
                }
            )
            return
        
        # Initialize stats
        self.stats = stats_module.stats
        self.view_manager = self.stats.view_manager
        self.stats_recorder = self.stats.stats_recorder
        
        # Initialize Azure exporter
        try:
            self.exporter = metrics_exporter.new_metrics_exporter(
                connection_string=self.settings.applicationinsights_connection_string
            )
            self.view_manager.register_exporter(self.exporter)
            
            # Define measures
            self.enrichment_duration = measure_module.MeasureFloat(
                "enrichment_duration",
                "Duration of enrichment operation in seconds",
                "seconds"
            )
            
            self.documents_processed = measure_module.MeasureInt(
                "documents_processed",
                "Number of documents processed",
                "count"
            )
            
            self.enrichment_errors = measure_module.MeasureInt(
                "enrichment_errors",
                "Number of enrichment errors",
                "count"
            )
            
            self.api_call_duration = measure_module.MeasureFloat(
                "api_call_duration",
                "Duration of external API calls",
                "seconds"
            )
            
            # Register views
            self._register_views()
            
            logger.info("Metrics client initialized successfully with Azure Application Insights")
        except Exception as e:
            logger.error(
                f"Failed to initialize metrics client: {str(e)}",
                extra={"error": str(e)}
            )
            self.enabled = False

    def _register_views(self):
        """Register metric views with aggregations."""
        # Enrichment duration view
        duration_view = view_module.View(
            "enrichment_duration_view",
            "Distribution of enrichment operation durations",
            ["enricher_type", "status"],
            self.enrichment_duration,
            aggregation_module.DistributionAggregation(
                [0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0]
            )
        )
        self.view_manager.register_view(duration_view)
        
        # Documents processed view
        docs_view = view_module.View(
            "documents_processed_view",
            "Count of documents processed",
            ["enricher_type", "status"],
            self.documents_processed,
            aggregation_module.CountAggregation()
        )
        self.view_manager.register_view(docs_view)
        
        # Errors view
        errors_view = view_module.View(
            "enrichment_errors_view",
            "Count of enrichment errors",
            ["enricher_type", "error_type"],
            self.enrichment_errors,
            aggregation_module.CountAggregation()
        )
        self.view_manager.register_view(errors_view)
        
        # API call duration view
        api_duration_view = view_module.View(
            "api_call_duration_view",
            "Distribution of external API call durations",
            ["api_name", "status"],
            self.api_call_duration,
            aggregation_module.DistributionAggregation(
                [0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0]
            )
        )
        self.view_manager.register_view(api_duration_view)

    def track_duration(self, name: str, duration: float, tags: Optional[Dict[str, str]] = None):
        """Track duration metric.
        
        Args:
            name: Metric name
            duration: Duration in seconds
            tags: Optional tags/dimensions
        """
        if not self.enabled:
            return
        
        mmap = self._create_tag_map(tags or {})
        self.stats_recorder.new_measurement_map().measure_float_put(
            self.enrichment_duration, duration
        ).record(mmap)

    def track_count(self, name: str, value: int = 1, tags: Optional[Dict[str, str]] = None):
        """Track count metric.
        
        Args:
            name: Metric name
            value: Count value
            tags: Optional tags/dimensions
        """
        if not self.enabled:
            return
        
        mmap = self._create_tag_map(tags or {})
        self.stats_recorder.new_measurement_map().measure_int_put(
            self.documents_processed, value
        ).record(mmap)

    def track_error(self, enricher_type: str, error_type: str):
        """Track an error occurrence.
        
        Args:
            enricher_type: Type of enricher where error occurred
            error_type: Type of error
        """
        if not self.enabled:
            return
        
        tags = {"enricher_type": enricher_type, "error_type": error_type}
        mmap = self._create_tag_map(tags)
        self.stats_recorder.new_measurement_map().measure_int_put(
            self.enrichment_errors, 1
        ).record(mmap)

    def track_api_call(self, api_name: str, duration: float, status: str):
        """Track external API call duration.
        
        Args:
            api_name: Name of the API
            duration: Call duration in seconds
            status: Status (success/failure)
        """
        if not self.enabled:
            return
        
        tags = {"api_name": api_name, "status": status}
        mmap = self._create_tag_map(tags)
        self.stats_recorder.new_measurement_map().measure_float_put(
            self.api_call_duration, duration
        ).record(mmap)

    def _create_tag_map(self, tags: Dict[str, str]) -> tag_map_module.TagMap:
        """Create a tag map from dictionary.
        
        Args:
            tags: Dictionary of tags
            
        Returns:
            TagMap instance
        """
        tag_map = tag_map_module.TagMap()
        for key, value in tags.items():
            tag_map.insert(key, value)
        return tag_map

    @contextmanager
    def track_operation(self, operation_name: str, tags: Optional[Dict[str, str]] = None):
        """Context manager to track operation duration.
        
        Args:
            operation_name: Name of the operation
            tags: Optional tags/dimensions
            
        Example:
            with metrics.track_operation("enrichment", {"type": "embeddings"}):
                # Do work
                pass
        """
        if not self.enabled:
            # Just yield without tracking if disabled
            yield
            return
        
        start_time = time.time()
        operation_tags = tags or {}
        operation_tags["operation"] = operation_name
        
        try:
            yield
            duration = time.time() - start_time
            operation_tags["status"] = "success"
            self.track_duration(operation_name, duration, operation_tags)
        except Exception as e:
            duration = time.time() - start_time
            operation_tags["status"] = "failure"
            self.track_duration(operation_name, duration, operation_tags)
            self.track_error(operation_name, type(e).__name__)
            raise


# Global metrics client instance
_metrics_client: Optional[MetricsClient] = None


def get_metrics_client() -> MetricsClient:
    """Get or create the global metrics client instance."""
    global _metrics_client
    if _metrics_client is None:
        _metrics_client = MetricsClient()
    return _metrics_client


def track_enrichment_operation(func):
    """Decorator to track enrichment operation metrics.
    
    Example:
        @track_enrichment_operation
        async def enrich(self, documents):
            # enrichment logic
            pass
    """
    @wraps(func)
    async def wrapper(self, *args, **kwargs):
        metrics = get_metrics_client()
        enricher_name = self.__class__.__name__
        
        start_time = time.time()
        try:
            result = await func(self, *args, **kwargs)
            duration = time.time() - start_time
            
            metrics.track_duration(
                "enrichment_operation",
                duration,
                {"enricher_type": enricher_name, "status": "success"}
            )
            
            return result
        except Exception as e:
            duration = time.time() - start_time
            
            metrics.track_duration(
                "enrichment_operation",
                duration,
                {"enricher_type": enricher_name, "status": "failure"}
            )
            metrics.track_error(enricher_name, type(e).__name__)
            
            logger.error(
                f"Enrichment operation failed",
                extra={
                    "enricher": enricher_name,
                    "error": str(e),
                    "duration": duration
                }
            )
            raise
    
    return wrapper

