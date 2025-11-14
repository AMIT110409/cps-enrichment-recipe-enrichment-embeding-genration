import os
import sys
import json
import asyncio
from typing import Any, Dict, List

# Minimal env needed (local, no external calls)
os.environ.setdefault("AZURE_SEARCH_ENDPOINT", "https://test.search.windows.net")
os.environ.setdefault("AZURE_SEARCH_INDEX_NAME", "test-index")
os.environ.setdefault("EMBEDDING_PROVIDER", "sentence-transformers")
os.environ.setdefault("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")
os.environ.setdefault("EMBEDDING_DIMENSIONS", "384")
os.environ.setdefault("EMBEDDING_DEVICE", "cpu")
os.environ.setdefault("ENABLE_EMBEDDING_ENRICHER", "true")
os.environ.setdefault("ENABLE_EQUIPMENT_ENRICHER", "true")
os.environ.setdefault("ENABLE_APP_INSIGHTS", "false")

from src.enrichers.embedding_enricher import SentenceTransformersEmbeddingEnricher
from src.enrichers.equipment_enricher import EquipmentEnricher
from src.enrichers.ingredients_enricher import IngredientsEnricher

USAGE = """
Usage:
  python run_enrichment_on_results_json.py path/to/input.json [output.json]

Input format options:
  - Top-level object with key "results": an array of recipe-like objects (as provided)
  - Or a plain JSON array of recipe-like objects

This script will:
  1) Canonicalize input fields for enrichment
  2) Run Ingredients enrichment (parsing + categories)
  3) Run Equipment enrichment
  4) Run Embedding enrichment (batch, only for recipes with needsEnrichment=true)
  5) Merge enrichment back into the original objects
  6) Update needsEnrichment flag: true if no embedding, false if embedding exists
  7) Write output JSON (defaults to enriched_results.json)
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
    Carries through an initial needsEnrichment flag and any nutrition blocks.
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
    for key in [
        "nutrition", "nutritionalInfo", "nutritionFacts", "calories", "protein", "fat", "carbs"
    ]:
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
        # Ingredients enrichment outputs
        "parsed_ingredients",
        "ingredient_categories",
        # Equipment enrichment outputs
        "equipment",
        "equipment_count",
        "equipment_categories",
        # Embedding enrichment outputs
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
    output_path = sys.argv[2] if len(sys.argv) > 2 else "enriched_results.json"

    raw = load_input(input_path)
    results = extract_results(raw)

    # 1) Canonicalize to internal docs + initial needsEnrichment flag
    internal_docs = [to_internal_doc(obj) for obj in results]

    # Instantiate enrichers
    ingredients_enricher = IngredientsEnricher()
    equipment_enricher = EquipmentEnricher()
    embedding_enricher = SentenceTransformersEmbeddingEnricher()

    # 2) Ingredients enrichment
    internal_docs = asyncio.run(ingredients_enricher.enrich(internal_docs))

    # 3) Equipment enrichment
    internal_docs = asyncio.run(equipment_enricher.enrich(internal_docs))

    # 4) Embedding enrichment (only enrich docs with needsEnrichment=true)
    internal_docs = asyncio.run(embedding_enricher.enrich(internal_docs))

    # 5) Merge enrichment back into originals and set needsEnrichment flag
    id_to_enriched: Dict[str, Dict[str, Any]] = {d.get("id", ""): d for d in internal_docs}
    for obj in results:
        key = str(obj.get("recipeId") or obj.get("id") or obj.get("name") or "")
        enriched_doc = id_to_enriched.get(key)
        if enriched_doc:
            merge_enrichment_back(obj, enriched_doc)
        else:
            # If we didn't enrich it, just set needsEnrichment based on embedding presence
            obj["needsEnrichment"] = not isinstance(obj.get("embedding"), list)

    # 6) Write output
    if isinstance(raw, dict) and isinstance(raw.get("results"), list):
        raw["results"] = results
        output_obj: Any = raw
    else:
        output_obj = results

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output_obj, f, indent=2, ensure_ascii=False)

    print(
        f"Wrote {output_path} with {len(results)} items enriched (ingredients → equipment → embeddings); needsEnrichment flag updated"
    )


if __name__ == "__main__":
    main()
