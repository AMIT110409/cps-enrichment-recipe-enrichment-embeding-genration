import os
import sys
import json
import asyncio
from typing import Any, Dict, List

# Configure for local sentence-transformers embeddings (no Azure OpenAI needed)
os.environ.setdefault("EMBEDDING_PROVIDER", "sentence-transformers")
os.environ.setdefault("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")
os.environ.setdefault("EMBEDDING_DIMENSIONS", "384")  # typical for all-MiniLM-L6-v2
os.environ.setdefault("EMBEDDING_DEVICE", "cpu")

# Minimal non-Azure settings
os.environ.setdefault("AZURE_SEARCH_ENDPOINT", "https://test.search.windows.net")
os.environ.setdefault("AZURE_SEARCH_INDEX_NAME", "recipes-search-index")
os.environ.setdefault("ENABLE_EMBEDDING_ENRICHER", "true")
os.environ.setdefault("ENABLE_EQUIPMENT_ENRICHER", "true")
os.environ.setdefault("ENABLE_APP_INSIGHTS", "false")

from src.enrichers.equipment_enricher import EquipmentEnricher
from src.enrichers.ingredients_enricher import IngredientsEnricher
from src.enrichers.embedding_enricher import SentenceTransformersEmbeddingEnricher
from src.azure_search_client import get_search_client
from src.logging_config import get_logger

logger = get_logger(__name__)

USAGE = """
Usage:
  python run_enrichment_on_results_json_azure.py path/to/input.json [output.json]

Generates embeddings locally using sentence-transformers and updates Azure AI Search index.

Required env vars:
  AZURE_SEARCH_ENDPOINT, AZURE_SEARCH_KEY, AZURE_SEARCH_INDEX_NAME

Optional:
  EMBEDDING_MODEL_NAME (default: all-MiniLM-L6-v2)
  EMBEDDING_DEVICE (default: cpu, use 'cuda' for GPU)
"""


def load_input(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def extract_results(data: Any) -> List[Dict[str, Any]]:
    if isinstance(data, dict) and isinstance(data.get("results"), list):
        return data["results"]
    if isinstance(data, list):
        return data
    raise ValueError("Input JSON must be an object with 'results' array or a plain array of objects")


def to_internal_doc(obj: Dict[str, Any]) -> Dict[str, Any]:
    """Canonicalize external object to internal enrichment format.
    Sets needsEnrichment based on: presence of embedding and explicit flags.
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

    # Nutrition pass-through
    for key in ["nutrition", "nutritionalInfo", "nutritionFacts", "calories", "protein", "fat", "carbs"]:
        if key in obj and key not in canonical:
            canonical[key] = obj[key]

    # Determine needsEnrichment based on embedding presence and explicit flags
    input_flag = obj.get("needsEnrichment")
    has_embedding_already = isinstance(obj.get("embedding"), list)
    
    if input_flag is not None:
        # Explicit flag takes precedence
        needsEnrichment = bool(input_flag)
    else:
        # No explicit flag: needs enrichment if no embedding exists
        needsEnrichment = not has_embedding_already
    
    canonical["needsEnrichment"] = needsEnrichment

    return canonical


def merge_enrichment_back(original: Dict[str, Any], enriched_doc: Dict[str, Any]) -> None:
    """In-place: add enrichment fields to the original object and update flag.
    
    Sets needsEnrichment to false only if embedding now exists, otherwise true.
    """
    for key in [
        "parsed_ingredients",
        "ingredient_categories",
        "equipment",
        "equipment_count",
        "equipment_categories",
        "embedding",
        "embedding_dimensions",
        "embedding_provider",
        "embedding_model",
    ]:
        if key in enriched_doc:
            original[key] = enriched_doc[key]

    # Update flag: needsEnrichment is false only if we now have embedding
    original["needsEnrichment"] = not isinstance(original.get("embedding"), list)


def main() -> None:
    if len(sys.argv) < 2:
        print(USAGE)
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else "enriched_results_azure.json"

    raw = load_input(input_path)
    results = extract_results(raw)

    # Canonicalize first (+ initial needsEnrichment flag)
    internal_docs = [to_internal_doc(obj) for obj in results]

    # Enrichers
    ingredients_enricher = IngredientsEnricher()
    equipment_enricher = EquipmentEnricher()
    embedding_enricher = SentenceTransformersEmbeddingEnricher()

    # Ingredients → Equipment → Embeddings (only for docs with needsEnrichment=true)
    logger.info(f"Starting enrichment pipeline for {len(internal_docs)} documents")
    internal_docs = asyncio.run(ingredients_enricher.enrich(internal_docs))
    logger.info("Completed ingredients enrichment")
    
    internal_docs = asyncio.run(equipment_enricher.enrich(internal_docs))
    logger.info("Completed equipment enrichment")
    
    internal_docs = asyncio.run(embedding_enricher.enrich(internal_docs))
    logger.info("Completed embedding enrichment")

    # Merge back
    id_to_enriched = {d.get("id", ""): d for d in internal_docs}
    for obj in results:
        key = str(obj.get("recipeId") or obj.get("id") or obj.get("name") or "")
        enriched_doc = id_to_enriched.get(key)
        if enriched_doc:
            merge_enrichment_back(obj, enriched_doc)
        else:
            # If we didn't enrich it, just set needsEnrichment based on embedding presence
            obj["needsEnrichment"] = not isinstance(obj.get("embedding"), list)

    if isinstance(raw, dict) and isinstance(raw.get("results"), list):
        raw["results"] = results
        output_obj: Any = raw
    else:
        output_obj = results

    # Write enriched results to JSON file
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output_obj, f, indent=2, ensure_ascii=False)
    print(f"✓ Wrote local JSON: {output_path}")

    # Update enriched documents back to Azure AI Search (optional - skip if index not found)
    try:
        search_client = get_search_client()
        logger.info(f"Attempting to upload {len(results)} enriched documents to Azure AI Search...")
        
        update_result = search_client.update_documents(results)
        
        print(f"✓ Updated Azure AI Search: {update_result['succeeded']} succeeded, {update_result['failed']} failed")
        logger.info(
            f"Azure Search update complete",
            extra={"succeeded": update_result['succeeded'], "failed": update_result['failed']}
        )
        
    except Exception as e:
        error_msg = str(e)
        if "not found" in error_msg.lower() or "ResourceNotFoundError" in error_msg:
            logger.warning(f"Azure Search index not found - skipping index update. JSON output saved.")
            print(f"⚠ Azure Search index not found (skipping update). Use 'recipes-search-index' or your actual index name.")
        else:
            logger.error(f"Failed to update Azure Search: {str(e)}")
            print(f"✗ Error updating Azure Search: {str(e)}")
            # Don't exit on error - JSON was already written successfully

    print(
        f"\n✓ Complete: {len(results)} recipes enriched (ingredients → equipment → sentence-transformers embeddings)"
    )


if __name__ == "__main__":
    main()
