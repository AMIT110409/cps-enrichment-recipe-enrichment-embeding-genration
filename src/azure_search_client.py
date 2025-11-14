"""Azure AI Search client for managing recipe index operations."""

from typing import List, Dict, Any, Optional, Union
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.core.credentials import AzureKeyCredential
from azure.identity import DefaultAzureCredential
from azure.core.exceptions import AzureError
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from src.config import get_settings
from src.logging_config import get_logger
from src.metrics import get_metrics_client
import time

logger = get_logger(__name__)


class AzureSearchClientWrapper:
    """Wrapper for Azure AI Search operations with retry logic and metrics."""

    def __init__(self):
        """Initialize the Azure Search client."""
        self.settings = get_settings()
        self.metrics = get_metrics_client()
        
        # Get credential with automatic fallback
        credential = self._get_credential_with_fallback()
        
        self.client = SearchClient(
            endpoint=self.settings.azure_search_endpoint,
            index_name=self.settings.azure_search_index_name,
            credential=credential
        )
        
        logger.info(
            "Azure Search client initialized",
            extra={
                "endpoint": self.settings.azure_search_endpoint,
                "index_name": self.settings.azure_search_index_name,
                "credential_type": type(credential).__name__
            }
        )

    def _get_credential_with_fallback(self) -> Union[AzureKeyCredential, DefaultAzureCredential]:
        """Get credential with automatic fallback from Managed Identity to API Key.
        
        Priority order:
        1. Try DefaultAzureCredential (includes Managed Identity, Azure CLI, VS Code, etc.)
        2. Fall back to API Key if available
        3. Raise error if neither works
        
        Returns:
            Credential object for Azure authentication
        """
        # Try DefaultAzureCredential first
        # This automatically tries (in order):
        # 1. Environment variables (AZURE_CLIENT_ID, AZURE_CLIENT_SECRET, AZURE_TENANT_ID)
        # 2. Managed Identity (System or User-assigned)
        # 3. Visual Studio Code
        # 4. Azure CLI
        # 5. Azure PowerShell
        
        try:
            logger.info("Attempting to use DefaultAzureCredential (Managed Identity, Azure CLI, etc.)")
            
            credential = DefaultAzureCredential(
                exclude_interactive_browser_credential=True,  # Don't prompt for browser
                exclude_shared_token_cache_credential=True,   # Don't use shared token cache
                logging_enable=False  # Reduce noise in logs
            )
            
            # Test the credential by trying to get a token
            # This will fail fast if credential doesn't work
            try:
                # Try to get a token for Azure Search
                token = credential.get_token("https://search.azure.com/.default")
                logger.info(
                    "Successfully authenticated using DefaultAzureCredential",
                    extra={"auth_method": "Managed Identity or Azure CLI"}
                )
                return credential
            except Exception as auth_error:
                logger.warning(
                    f"DefaultAzureCredential authentication failed: {str(auth_error)}. "
                    f"Falling back to API Key authentication."
                )
                
        except Exception as e:
            logger.warning(
                f"Failed to initialize DefaultAzureCredential: {str(e)}. "
                f"Will try API Key authentication."
            )
        
        # Fall back to API Key
        if self.settings.azure_search_key:
            logger.info("Using API Key authentication as fallback")
            return AzureKeyCredential(self.settings.azure_search_key)
        
        # Neither method available
        raise ValueError(
            "Authentication failed: Neither Managed Identity nor API Key is available. "
            "Please provide AZURE_SEARCH_KEY or configure Managed Identity."
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type(AzureError)
    )
    def search(
        self,
        search_text: str = "*",
        filter: Optional[str] = None,
        top: Optional[int] = None,
        skip: Optional[int] = None,
        select: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Search for documents in the index.
        
        Args:
            search_text: Search text (default: "*" for all)
            filter: OData filter expression
            top: Number of documents to return
            skip: Number of documents to skip (pagination)
            select: List of fields to select (default: all)
            
        Returns:
            List of matching documents
        """
        start_time = time.time()
        
        try:
            # Execute search query
            results = self.client.search(
                search_text=search_text,
                filter=filter,
                top=top,
                skip=skip,
                select=select or ["*"]
            )
            
            documents = [dict(doc) for doc in results]
            duration = time.time() - start_time
            
            self.metrics.track_api_call("azure_search_query", duration, "success")
            
            logger.debug(
                f"Search query returned {len(documents)} documents",
                extra={
                    "count": len(documents),
                    "duration": duration,
                    "filter": filter,
                    "skip": skip,
                    "top": top
                }
            )
            
            return documents
            
        except AzureError as e:
            duration = time.time() - start_time
            self.metrics.track_api_call("azure_search_query", duration, "failure")
            logger.error(
                f"Search query failed: {str(e)}",
                extra={"error": str(e), "duration": duration}
            )
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type(AzureError)
    )
    def get_documents_needing_enrichment(
        self,
        batch_size: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Retrieve documents that need enrichment.
        
        Args:
            batch_size: Number of documents to retrieve (defaults to config setting)
            
        Returns:
            List of documents with needsEnrichment=true
        """
        start_time = time.time()
        batch_size = batch_size or self.settings.batch_size
        
        try:
            # Query for documents needing enrichment
            results = self.client.search(
                search_text="*",
                filter="needsEnrichment eq true",
                top=batch_size,
                select=["*"]  # Select all fields
            )
            
            documents = [dict(doc) for doc in results]
            duration = time.time() - start_time
            
            self.metrics.track_api_call("azure_search_query", duration, "success")
            
            logger.info(
                f"Retrieved {len(documents)} documents needing enrichment",
                extra={"count": len(documents), "duration": duration}
            )
            
            return documents
            
        except AzureError as e:
            duration = time.time() - start_time
            self.metrics.track_api_call("azure_search_query", duration, "failure")
            logger.error(
                f"Failed to retrieve documents from Azure Search: {str(e)}",
                extra={"error": str(e), "duration": duration}
            )
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type(AzureError)
    )
    def update_documents(self, documents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Update or merge documents in the search index.
        
        Args:
            documents: List of documents to update
            
        Returns:
            Dictionary with success/failure counts
        """
        start_time = time.time()
        
        try:
            # Use merge_or_upload to update existing documents
            result = self.client.merge_or_upload_documents(documents=documents)
            
            duration = time.time() - start_time
            
            # Count successes and failures
            succeeded = sum(1 for r in result if r.succeeded)
            failed = len(result) - succeeded
            
            self.metrics.track_api_call("azure_search_update", duration, "success")
            self.metrics.track_count(
                "documents_updated",
                succeeded,
                {"status": "success"}
            )
            
            if failed > 0:
                self.metrics.track_count(
                    "documents_updated",
                    failed,
                    {"status": "failed"}
                )
            
            logger.info(
                f"Updated {succeeded} documents, {failed} failed",
                extra={
                    "succeeded": succeeded,
                    "failed": failed,
                    "duration": duration
                }
            )
            
            return {
                "succeeded": succeeded,
                "failed": failed,
                "duration": duration
            }
            
        except AzureError as e:
            duration = time.time() - start_time
            self.metrics.track_api_call("azure_search_update", duration, "failure")
            logger.error(
                f"Failed to update documents in Azure Search: {str(e)}",
                extra={"error": str(e), "duration": duration, "document_count": len(documents)}
            )
            raise

    def close(self):
        """Close the search client connection."""
        self.client.close()
        logger.info("Azure Search client closed")

    def get_field_type(self, field_name: str) -> Optional[str]:
        """Return the field type for a given field in the configured index.

        Returns the raw type string (e.g., 'Collection(Edm.String)' or 'Edm.String')
        or None if the field is not found.
        """
        try:
            index_client = SearchIndexClient(
                endpoint=self.settings.azure_search_endpoint,
                credential=self._get_credential_with_fallback()
            )
            idx = index_client.get_index(self.settings.azure_search_index_name)
            for f in idx.fields:
                if getattr(f, "name", None) == field_name:
                    return getattr(f, "type", None)
        except Exception as e:
            logger.warning(f"Unable to retrieve index field type for {field_name}: {e}")
        return None


# Global client instance
_search_client: Optional[AzureSearchClientWrapper] = None


def get_search_client() -> AzureSearchClientWrapper:
    """Get or create the global search client instance."""
    global _search_client
    if _search_client is None:
        _search_client = AzureSearchClientWrapper()
    return _search_client

