"""
Batch Enrichment Script for Azure AI Search Recipes
Processes 50k+ recipes efficiently by fetching from Azure, enriching with embeddings,
and uploading back in configurable batches.
"""

import os
import sys
import asyncio
from typing import Any, Dict, List, Optional
from dataclasses import dataclass
import time

# Configure for local sentence-transformers embeddings
os.environ.setdefault("EMBEDDING_PROVIDER", "sentence-transformers")
os.environ.setdefault("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")
os.environ.setdefault("EMBEDDING_DIMENSIONS", "384")
os.environ.setdefault("EMBEDDING_DEVICE", "cpu")  # Use 'cuda' for GPU

# Azure settings
os.environ.setdefault("AZURE_SEARCH_ENDPOINT", "https://test.search.windows.net")
os.environ.setdefault("AZURE_SEARCH_INDEX_NAME", "recipes-search-index")
os.environ.setdefault("ENABLE_EMBEDDING_ENRICHER", "true")
os.environ.setdefault("ENABLE_EQUIPMENT_ENRICHER", "true")
os.environ.setdefault("ENABLE_APP_INSIGHTS", "false")

from src.enrichers.equipment_enricher import EquipmentEnricher
from src.enrichers.ingredients_enricher import IngredientsEnricher
from src.azure_search_client import get_search_client
from src.logging_config import get_logger
from azure.search.documents.indexes import SearchIndexClient
from azure.core.credentials import AzureKeyCredential
from azure.identity import DefaultAzureCredential
from src.config import get_settings

logger = get_logger(__name__)

# Authoritative fallback: fields that exist in the Azure index for this project.
# This list matches the actual schema retrieved from Azure AI Search.
# If the live index schema cannot be retrieved, we use this set to avoid
# attempting to upload fields that will cause schema validation errors.
# 
# Note: The actual index uses 'recipeId' as the key field (not 'id').
# Fields like 'parsed_ingredients', 'ingredient_categories', and 'equipment'
# are NOT in the schema and will be automatically skipped during upload.
ALLOWED_AZURE_FIELDS = {
    "recipeId",
    "name",
    "friendlyName",
    "briefDescription",
    "description",
    "notes",
    "menuItemDescription",
    "instructions",
    "ingredients",
    "ingredientNames",
    "ingredientAttributes",
    "instructionSteps",
    "categoryNames",
    "therapeuticDimensionNames",
    "therapeuticCategoryNames",
    "embedding",
    "categoryIds",
    "therapeuticDimensionIds",
    "therapeuticCategoryIds",
    "nutritionalInfo",
    "companyId",
    "facilityId",
    "facilityGroupId",
    "regionId",
    "statusId",
    "statusName",
    "isCustom",
    "servingCount",
    "costPerServing",
    "languageId",
    "translationStatusId",
    "translationStatusName",
    "productionAreaId",
    "productionAreaName",
    "dateLastUpdated",
    "dateCreated",
    "needsEnrichment",
    
}


@dataclass
class BatchConfig:
    """Configuration for batch processing"""
    fetch_batch_size: int = 1000  # How many to fetch from Azure at once
    process_batch_size: int = 100  # How many to enrich in one batch
    upload_batch_size: int = 1000  # How many to upload to Azure at once
    max_retries: int = 3
    retry_delay: int = 5  # seconds


USAGE = """
═══════════════════════════════════════════════════════════════════════════════
  Batch Enrichment Script for Azure AI Search Recipes
═══════════════════════════════════════════════════════════════════════════════

Usage:
  python batch_enrich_azure_recipes.py [OPTIONS]

Description:
  Fetches recipes from Azure AI Search, enriches them with embeddings using
  sentence-transformers, and uploads the enriched data back to Azure.
  Designed for efficient processing of 50k+ recipes.

Options:
  --filter FILTER      OData filter expression
                       Example: "needsEnrichment eq true"
                       
  --top N              Process only first N recipes (default: all)
                       
  --batch-size N       Number of recipes to process at once (default: 100)
                       Increase for GPU, decrease if out of memory
                       
  --fetch-size N       Number of recipes to fetch per batch (default: 1000)
                       
  --upload-size N      Number of recipes to upload per batch (default: 1000)
                       
  --show-embedding-text Show the text used for embedding generation (first 3 recipes)
                       
  --help, -h           Show this help message

Required Environment Variables:
  AZURE_SEARCH_ENDPOINT          Your Azure Search endpoint URL
  AZURE_SEARCH_KEY               Your Azure Search API key
  AZURE_SEARCH_INDEX_NAME        Index name (e.g., recipes-search-index)

Optional Environment Variables:
  EMBEDDING_MODEL_NAME           Model name (default: all-MiniLM-L6-v2)
  EMBEDDING_DEVICE               Device: 'cpu' or 'cuda' (default: cpu)
  EMBEDDING_DIMENSIONS           Embedding size (default: 384)

Examples:
  # Process only recipes that need enrichment (recommended for updates)
  python batch_enrich_azure_recipes.py --filter "needsEnrichment eq true"
  
  # Test run with first 100 recipes
  python batch_enrich_azure_recipes.py --top 100
  
  # GPU-accelerated batch processing
  export EMBEDDING_DEVICE=cuda
  python batch_enrich_azure_recipes.py --batch-size 500
  
  # Custom batch sizes for large-scale processing
  python batch_enrich_azure_recipes.py \\
    --fetch-size 2000 \\
    --batch-size 200 \\
    --upload-size 1000

Performance Tips:
  - Use GPU (EMBEDDING_DEVICE=cuda) for 5-10x speedup
  - Increase --batch-size for GPU processing (500-1000)
  - Decrease --batch-size if running out of memory (50)
  - Use --filter to process only what's needed

═══════════════════════════════════════════════════════════════════════════════
"""


def parse_args() -> Dict[str, Any]:
    """Parse command line arguments"""
    args = {
        "filter": None,
        "top": None,
        "batch_size": 100,
        "fetch_size": 1000,
        "upload_size": 1000,
        "show_embedding_text": False,
    }
    
    i = 1
    while i < len(sys.argv):
        arg = sys.argv[i]
        if arg in ["--help", "-h"]:
            print(USAGE)
            sys.exit(0)
        elif arg == "--filter" and i + 1 < len(sys.argv):
            args["filter"] = sys.argv[i + 1]
            i += 2
        elif arg == "--top" and i + 1 < len(sys.argv):
            args["top"] = int(sys.argv[i + 1])
            i += 2
        elif arg == "--batch-size" and i + 1 < len(sys.argv):
            args["batch_size"] = int(sys.argv[i + 1])
            i += 2
        elif arg == "--fetch-size" and i + 1 < len(sys.argv):
            args["fetch_size"] = int(sys.argv[i + 1])
            i += 2
        elif arg == "--upload-size" and i + 1 < len(sys.argv):
            args["upload_size"] = int(sys.argv[i + 1])
            i += 2
        elif arg == "--show-embedding-text":
            args["show_embedding_text"] = True
            i += 1
        else:
            print(f"❌ Unknown argument: {arg}")
            print("\nUse --help for usage information")
            sys.exit(1)
    
    return args


def to_internal_doc(obj: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convert Azure document to internal enrichment format.
    
    Args:
        obj: Raw document from Azure AI Search
        
    Returns:
        Canonicalized document ready for enrichment
    """
    title = obj.get("friendlyName") or obj.get("name") or obj.get("title")
    description = (
        obj.get("description")
        or obj.get("briefDescription")
        or obj.get("menuItemDescription")
        or ""
    )
    
    ingredients = obj.get("ingredientNames") or obj.get("ingredients") or []
    if not isinstance(ingredients, list):
        ingredients = [str(ingredients)]
    
    instructions = obj.get("instructions") or ""
    cuisine = obj.get("cuisine") or obj.get("categoryNames")
    if isinstance(cuisine, list):
        cuisine = ", ".join(str(x) for x in cuisine)

    canonical = {
        "id": str(obj.get("recipeId") or obj.get("id") or obj.get("name") or "unknown"),
        "title": title or "",
        "description": description or "",
        "ingredients": ingredients,
        "instructions": instructions,
        "cuisine": cuisine or "",
        "dietary_tags": obj.get("therapeuticDimensionNames") or obj.get("dietary_tags") or [],
    }

    # Pass through nutrition fields
    for key in ["nutrition", "nutritionalInfo", "nutritionFacts", "calories", "protein", "fat", "carbs"]:
        if key in obj and key not in canonical:
            canonical[key] = obj[key]

    # Determine if enrichment is needed
    input_flag = obj.get("needsEnrichment")
    has_embedding = isinstance(obj.get("embedding"), list) and len(obj.get("embedding", [])) > 0
    
    if input_flag is not None:
        needsEnrichment = bool(input_flag)
    else:
        needsEnrichment = not has_embedding
    
    canonical["needsEnrichment"] = needsEnrichment
    return canonical


def merge_enrichment_back(original: Dict[str, Any], enriched_doc: Dict[str, Any]) -> None:
    """
    Merge enrichment fields back into original document (in-place).
    
    Args:
        original: Original Azure document
        enriched_doc: Document with enrichment fields
    """
    # Only include fields that exist in the Azure index schema
    # Note: parsed_ingredients, ingredient_categories, and equipment are NOT in the schema
    # so they will be skipped automatically by the validation check below
    enrichment_fields = [
        "embedding",  # This field exists in the schema
        # The following fields don't exist in the schema and will be skipped:
        # "parsed_ingredients",
        # "ingredient_categories", 
        # "equipment",
    ]
    
    # Get list of valid fields from index schema if available; fall back
    # to the authoritative allowed-fields list to avoid schema errors.
    valid_fields = globals().get("VALID_INDEX_FIELDS") or ALLOWED_AZURE_FIELDS
    
    for key in enrichment_fields:
        if key in enriched_doc:
            # Skip fields not in index schema
            if valid_fields is not None and key not in valid_fields:
                logger.debug(f"Skipping field '{key}' - not defined in index schema")
                continue
            
            # If embedding is present, decide whether to convert numeric values
            # to strings based on the target index schema. The global
            # `EMBEDDING_AS_STRINGS` flag will be set at runtime in `main()`.
            if key == "embedding" and isinstance(enriched_doc[key], list):
                if globals().get("EMBEDDING_AS_STRINGS", True):
                    # Convert numeric elements to strings for compatibility
                    converted = []
                    for v in enriched_doc[key]:
                        if isinstance(v, (int, float)):
                            converted.append(str(v))
                        else:
                            converted.append(v)
                    original[key] = converted
                else:
                    # Keep numeric types as-is (list of floats)
                    original[key] = enriched_doc[key]
            else:
                original[key] = enriched_doc[key]

    # Update flag: false only if we now have a valid embedding
    has_valid_embedding = (
        isinstance(original.get("embedding"), list) and 
        len(original.get("embedding", [])) > 0
    )
    original["needsEnrichment"] = not has_valid_embedding


def fetch_recipes_batch(
    search_client,
    filter_query: Optional[str],
    batch_size: int,
    skip: int
) -> List[Dict[str, Any]]:
    """
    Fetch a batch of recipes from Azure AI Search.

    Args:
        search_client: Azure Search client
        filter_query: OData filter expression
        batch_size: Number of recipes to fetch
        skip: Number of recipes to skip

    Returns:
        List of recipe documents
    """
    # Normalize common filter field names from snake_case to the index's
    # camelCase names to avoid invalid OData expressions (e.g. needsEnrichment -> needsEnrichment).
    if filter_query:
        # Simple replacement for common fields; extend as needed.
        filter_query = filter_query.replace("needs_enrichment", "needsEnrichment")
        # add more mappings here if needed

    try:
        results = search_client.search(
            search_text="*",
            filter=filter_query,
            top=batch_size,
            skip=skip,
            select="*"
        )
        batch = list(results)
        logger.info(f"Fetched {len(batch)} recipes (skip={skip})")
        return batch
    except Exception as e:
        logger.error(f"Failed to fetch batch at skip={skip}: {str(e)}")
        return []


async def enrich_batch(
    batch: List[Dict[str, Any]],
    ingredients_enricher: IngredientsEnricher,
    equipment_enricher: EquipmentEnricher,
    embedding_enricher: Optional[Any]
) -> List[Dict[str, Any]]:
    """
    Enrich a batch of recipes through the full pipeline.
    
    Args:
        batch: List of recipe documents
        ingredients_enricher: Ingredients enricher instance
        equipment_enricher: Equipment enricher instance
        embedding_enricher: Embedding enricher instance
        
    Returns:
        List of enriched recipe documents
    """
    # Convert to internal format
    internal_docs = [to_internal_doc(obj) for obj in batch]
    
    # Run enrichment pipeline: ingredients → equipment → (optional) embeddings
    internal_docs = await ingredients_enricher.enrich(internal_docs)
    internal_docs = await equipment_enricher.enrich(internal_docs)
    if embedding_enricher is not None:
        internal_docs = await embedding_enricher.enrich(internal_docs)
    
    # Merge enrichment back into original documents
    id_to_enriched = {d.get("id", ""): d for d in internal_docs}
    for obj in batch:
        key = str(obj.get("recipeId") or obj.get("id") or obj.get("name") or "")
        enriched_doc = id_to_enriched.get(key)
        if enriched_doc:
            merge_enrichment_back(obj, enriched_doc)
        else:
            # Fallback if enrichment failed
            has_embedding = isinstance(obj.get("embedding"), list) and len(obj.get("embedding", [])) > 0
            obj["needsEnrichment"] = not has_embedding
    
    return batch


def upload_batch_with_retry(
    search_client,
    batch: List[Dict[str, Any]],
    max_retries: int,
    retry_delay: int
) -> Dict[str, int]:
    """
    Upload batch to Azure with retry logic.
    
    Args:
        search_client: Azure Search client
        batch: List of documents to upload
        max_retries: Maximum number of retry attempts
        retry_delay: Delay between retries in seconds
        
    Returns:
        Dictionary with 'succeeded' and 'failed' counts
    """
    for attempt in range(max_retries):
        try:
            result = search_client.update_documents(batch)
            logger.info(f"Upload successful: {result['succeeded']} succeeded, {result['failed']} failed")
            return result
        except Exception as e:
            if attempt < max_retries - 1:
                logger.warning(f"Upload attempt {attempt + 1}/{max_retries} failed, retrying in {retry_delay}s: {str(e)}")
                time.sleep(retry_delay)
            else:
                logger.error(f"Upload failed after {max_retries} attempts: {str(e)}")
                return {"succeeded": 0, "failed": len(batch)}


async def process_in_batches(
    search_client,
    config: BatchConfig,
    filter_query: Optional[str],
    max_total: Optional[int]
):
    """
    Main batch processing loop.
    
    Args:
        search_client: Azure Search client
        config: Batch configuration
        filter_query: OData filter expression
        max_total: Maximum number of recipes to process
        
    Returns:
        Tuple of (total_processed, total_succeeded, total_failed)
    """
    # Initialize enrichers once (models loaded into memory).
    # The embedding enricher is optional and imported lazily to avoid
    # heavy startup time when running quick schema checks.
    logger.info("Initializing enrichers...")
    ingredients_enricher = IngredientsEnricher()
    equipment_enricher = EquipmentEnricher()

    embedding_enricher = None
    enable_embedding = os.environ.get("ENABLE_EMBEDDING_ENRICHER", "true").lower() in ("1", "true", "yes")
    if enable_embedding:
        try:
            # Import lazily to avoid importing sentence-transformers at module import
            from src.enrichers.embedding_enricher import SentenceTransformersEmbeddingEnricher
            embedding_enricher = SentenceTransformersEmbeddingEnricher()
            logger.info("Embedding enricher initialized successfully")
        except Exception as e:
            logger.warning(f"Failed to initialize embedding enricher: {str(e)}. Continuing without embeddings.")
            embedding_enricher = None
    else:
        logger.info("Embedding enricher disabled via environment variable")
    
    total_processed = 0
    total_succeeded = 0
    total_failed = 0
    skip = 0
    
    logger.info(
        f"Starting batch enrichment: "
        f"fetch={config.fetch_batch_size}, "
        f"process={config.process_batch_size}, "
        f"upload={config.upload_batch_size}"
    )
    
    while True:
        # Check if we've reached the limit
        if max_total and total_processed >= max_total:
            logger.info(f"Reached processing limit of {max_total}")
            break
        
        # Fetch batch from Azure
        fetch_start = time.time()
        recipes_batch = fetch_recipes_batch(search_client, filter_query, config.fetch_batch_size, skip)
        
        if not recipes_batch:
            logger.info(f"No more recipes to process at skip={skip}")
            break
        
        fetch_time = time.time() - fetch_start
        logger.info(f"Fetched {len(recipes_batch)} recipes in {fetch_time:.2f}s")
        
        # Process in smaller batches for memory efficiency
        for i in range(0, len(recipes_batch), config.process_batch_size):
            # Check limit again
            if max_total and total_processed >= max_total:
                break
                
            process_batch = recipes_batch[i:i + config.process_batch_size]
            
            # Enrich the batch
            enrich_start = time.time()
            try:
                enriched_batch = await enrich_batch(
                    process_batch,
                    ingredients_enricher,
                    equipment_enricher,
                    embedding_enricher
                )
            except Exception as e:
                logger.error(f"Enrichment failed for batch: {str(e)}")
                total_failed += len(process_batch)
                continue
            
            enrich_time = time.time() - enrich_start
            
            # Upload in configured upload batch size
            for j in range(0, len(enriched_batch), config.upload_batch_size):
                upload_batch = enriched_batch[j:j + config.upload_batch_size]
                
                upload_start = time.time()
                result = upload_batch_with_retry(
                    search_client,
                    upload_batch,
                    config.max_retries,
                    config.retry_delay
                )
                upload_time = time.time() - upload_start
                
                total_succeeded += result["succeeded"]
                total_failed += result["failed"]
                total_processed += len(upload_batch)
                
                # Progress logging
                recipes_per_sec = len(process_batch) / enrich_time if enrich_time > 0 else 0
                logger.info(
                    f"Progress: processed={total_processed}, succeeded={total_succeeded}, "
                    f"failed={total_failed}, speed={recipes_per_sec:.1f} recipes/s, "
                    f"enrich_time={enrich_time:.2f}s, upload_time={upload_time:.2f}s"
                )
                print(f"[*] Progress: {total_processed} recipes | OK: {total_succeeded} | FAIL: {total_failed} | Speed: {recipes_per_sec:.1f} recipes/s")
        
        skip += len(recipes_batch)
        
        # Check if we got fewer results than requested (end of data)
        if len(recipes_batch) < config.fetch_batch_size:
            logger.info("Reached end of results")
            break
    
    return total_processed, total_succeeded, total_failed


def get_valid_index_fields() -> set:
    """
    Get the list of valid fields from the Azure Search index.
    
    Returns:
        Set of valid field names in the index
    """
    try:
        settings = get_settings()
        endpoint = settings.azure_search_endpoint
        index_name = settings.azure_search_index_name
        
        # Get credential with fallback
        credential = None
        if settings.azure_search_key:
            credential = AzureKeyCredential(settings.azure_search_key)
        else:
            try:
                credential = DefaultAzureCredential()
            except Exception:
                pass
        
        if not credential:
            logger.warning("No credentials available for schema retrieval. Falling back to ALLOWED_AZURE_FIELDS.")
            return ALLOWED_AZURE_FIELDS
        
        # Use SearchIndexClient to get the index schema
        index_client = SearchIndexClient(endpoint=endpoint, credential=credential)
        index = index_client.get_index(index_name)
        valid_fields = {field.name for field in index.fields}
        logger.info(f"Retrieved index schema: {len(valid_fields)} valid fields")
        return valid_fields
    except Exception as e:
        logger.warning(f"Could not retrieve index schema: {str(e)}. Falling back to ALLOWED_AZURE_FIELDS.")
        return ALLOWED_AZURE_FIELDS


def validate_environment() -> bool:
    """
    Validate required environment variables are set.
    
    Returns:
        True if all required variables are set, False otherwise
    """
    required_vars = [
        "AZURE_SEARCH_ENDPOINT",
        "AZURE_SEARCH_KEY",
        "AZURE_SEARCH_INDEX_NAME"
    ]
    
    missing = []
    for var in required_vars:
        if not os.environ.get(var):
            missing.append(var)
    
    if missing:
        print(f"❌ Missing required environment variables:")
        for var in missing:
            print(f"   - {var}")
        print("\nPlease set these variables and try again.")
        return False
    
    return True


def main() -> None:
    """Main entry point"""
    # Parse arguments
    args = parse_args()
    
    # Validate environment
    if not validate_environment():
        sys.exit(1)
    
    # Create batch configuration
    config = BatchConfig(
        fetch_batch_size=args["fetch_size"],
        process_batch_size=args["batch_size"],
        upload_batch_size=args["upload_size"]
    )
    
    # Connect to Azure AI Search
    try:
        search_client = get_search_client()
        index_name = os.environ.get('AZURE_SEARCH_INDEX_NAME')
        logger.info(f"Connected to Azure AI Search index: {index_name}")

        # Get valid fields from index schema
        valid_fields = get_valid_index_fields()
        globals()["VALID_INDEX_FIELDS"] = valid_fields

        # Detect embedding field type in the index and set flag accordingly.
        embedding_as_strings = True  # Default to True (safe default)
        try:
            settings = get_settings()
            endpoint = settings.azure_search_endpoint
            index_name = settings.azure_search_index_name
            
            # Get credential
            credential = None
            if settings.azure_search_key:
                credential = AzureKeyCredential(settings.azure_search_key)
            else:
                try:
                    credential = DefaultAzureCredential()
                except Exception:
                    pass
            
            if credential:
                index_client = SearchIndexClient(endpoint=endpoint, credential=credential)
                index = index_client.get_index(index_name)
                
                # Find embedding field and check its type
                for field in index.fields:
                    if field.name == "embedding":
                        field_type = getattr(field, "type", None)
                        if field_type:
                            # If embedding is stored as Collection(Edm.String), we must stringify
                            # numeric embeddings before upload. Otherwise keep numeric floats.
                            embedding_as_strings = "Edm.String" in str(field_type)
                            logger.info(f"Embedding field type detected: {field_type}, will convert to strings: {embedding_as_strings}")
                        break
        except Exception as e:
            logger.warning(f"Could not detect embedding field type: {str(e)}. Defaulting to string conversion.")
            embedding_as_strings = True

        # Expose flag globally for merge_enrichment_back to use
        globals()["EMBEDDING_AS_STRINGS"] = embedding_as_strings

        if embedding_as_strings:
            logger.info("Embedding field is stored as strings in the index — numeric embeddings will be stringified before upload.")
        else:
            logger.info("Embedding field supports numeric vectors — numeric embeddings will be uploaded as floats.")

    except Exception as e:
        logger.error(f"Failed to connect to Azure AI Search: {str(e)}")
        print(f"[ERROR] Connection Error: {str(e)}")
        print("\nPlease check your Azure credentials and endpoint.")
        sys.exit(1)
    
    # Display configuration
    print("\n" + "=" * 80)
    print("[*] Batch Enrichment Starting")
    print("=" * 80)
    print(f"[*] Configuration:")
    print(f"   Index: {os.environ.get('AZURE_SEARCH_INDEX_NAME')}")
    print(f"   Filter: {args['filter'] or 'None (all recipes)'}")
    print(f"   Max recipes: {args['top'] or 'All'}")
    print(f"   Fetch batch: {config.fetch_batch_size}")
    print(f"   Process batch: {config.process_batch_size}")
    print(f"   Upload batch: {config.upload_batch_size}")
    print(f"\n[*] Model Configuration:")
    print(f"   Provider: {os.environ.get('EMBEDDING_PROVIDER')}")
    print(f"   Model: {os.environ.get('EMBEDDING_MODEL_NAME')}")
    print(f"   Device: {os.environ.get('EMBEDDING_DEVICE')}")
    print(f"   Dimensions: {os.environ.get('EMBEDDING_DIMENSIONS')}")
    print("=" * 80 + "\n")
    
    start_time = time.time()
    
    try:
        # Run batch processing
        total_processed, total_succeeded, total_failed = asyncio.run(
            process_in_batches(
                search_client,
                config,
                args["filter"],
                args["top"]
            )
        )
        
        elapsed_time = time.time() - start_time
        recipes_per_sec = total_processed / elapsed_time if elapsed_time > 0 else 0
        
        # Display results
        print("\n" + "=" * 80)
        print("[+] Enrichment Complete!")
        print("=" * 80)
        print(f"[*] Results:")
        print(f"   Total processed: {total_processed}")
        print(f"   Succeeded: {total_succeeded} ({100*total_succeeded/total_processed if total_processed > 0 else 0:.1f}%)")
        print(f"   Failed: {total_failed} ({100*total_failed/total_processed if total_processed > 0 else 0:.1f}%)")
        print(f"\n[*] Performance:")
        print(f"   Total time: {elapsed_time:.2f}s ({elapsed_time/60:.1f} minutes)")
        print(f"   Speed: {recipes_per_sec:.2f} recipes/second")
        print("=" * 80 + "\n")
        
        logger.info(
            f"Batch enrichment completed: {total_processed} processed, "
            f"{total_succeeded} succeeded, {total_failed} failed in {elapsed_time:.2f}s"
        )
        
    except KeyboardInterrupt:
        print("\n[!] Interrupted by user")
        logger.warning("Batch enrichment interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Fatal error during batch enrichment: {str(e)}", exc_info=True)
        print(f"\n[ERROR] Fatal Error: {str(e)}")
        print("\nCheck logs for details.")
        sys.exit(1)


if __name__ == "__main__":
    main()