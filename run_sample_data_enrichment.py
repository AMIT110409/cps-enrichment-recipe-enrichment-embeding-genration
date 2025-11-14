import os
import asyncio
import json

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

# Sample data copied from tests/conftest.py fixtures
recipes = [
    {
        "id": "recipe123",
        "title": "Chocolate Chip Cookies",
        "description": "Delicious homemade chocolate chip cookies",
        "ingredients": [
            "2 cups all-purpose flour",
            "1 cup butter, softened",
            "3/4 cup granulated sugar",
            "3/4 cup packed brown sugar",
            "2 large eggs",
            "2 tsp vanilla extract",
            "1 tsp baking soda",
            "1 tsp salt",
            "2 cups chocolate chips",
        ],
        "instructions": "Mix ingredients and bake at 375°F for 10-12 minutes.",
        "cuisine": "American",
        "dietary_tags": ["vegetarian"],
        "needsEnrichment": True,
    },
    {
        "id": "recipe456",
        "title": "Pasta Carbonara",
        "description": "Classic Italian pasta dish",
        "ingredients": [
            "400g spaghetti",
            "200g pancetta",
            "4 large eggs",
            "100g parmesan cheese",
            "Salt and black pepper",
        ],
        "instructions": "Cook pasta, fry pancetta, mix with egg mixture.",
        "cuisine": "Italian",
        "dietary_tags": [],
        "needsEnrichment": True,
    },
]


def main() -> None:
    equipment_enricher = EquipmentEnricher()
    embedding_enricher = SentenceTransformersEmbeddingEnricher()

    # Equipment enrichment first
    enriched = asyncio.run(equipment_enricher.enrich(recipes))

    # Optional: warn if any doc lacks instructions
    missing = [d.get("id", "unknown") for d in enriched if not d.get("instructions")]
    if missing:
        print(f"Warning: documents missing instructions: {missing}")

    # Then embeddings
    enriched = asyncio.run(embedding_enricher.enrich(enriched))

    print(json.dumps(enriched, indent=2))


if __name__ == "__main__":
    main()
    
    
