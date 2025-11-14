import os
import sys
import json
import asyncio
from typing import List, Dict, Any

# Minimal env for local run (no external calls)
os.environ.setdefault("AZURE_SEARCH_ENDPOINT", "https://test.search.windows.net")
os.environ.setdefault("AZURE_SEARCH_INDEX_NAME", "test-index")
os.environ.setdefault("EMBEDDING_PROVIDER", "sentence-transformers")
os.environ.setdefault("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")
os.environ.setdefault("EMBEDDING_DIMENSIONS", "384")
os.environ.setdefault("EMBEDDING_DEVICE", "cpu")
os.environ.setdefault("ENABLE_EMBEDDING_ENRICHER", "true")
os.environ.setdefault("ENABLE_EQUIPMENT_ENRICHER", "true")
os.environ.setdefault("ENABLE_APP_INSIGHTS", "false")

from src.enrichers.equipment_enricher import EquipmentEnricher
from src.enrichers.embedding_enricher import SentenceTransformersEmbeddingEnricher

USAGE = """
Usage:
  python run_enrichment_on_file.py path/to/recipes.json [output.json]

Input format: JSON array of recipe objects. Recommended fields:
  - id (string)
  - title (string)
  - description (string)
  - ingredients (list of strings)
  - instructions (string)
  - cuisine (string)
  - dietary_tags (list of strings)
"""


def load_recipes(path: str) -> List[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
        if not isinstance(data, list):
            raise ValueError("Input JSON must be a list of recipe objects")
        return data


def save_recipes(path: str, docs: List[Dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(docs, f, indent=2, ensure_ascii=False)


def main() -> None:
    if len(sys.argv) < 2:
        print(USAGE)
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else "enriched.json"

    recipes = load_recipes(input_path)

    # Equipment first, then embeddings
    equipment_enricher = EquipmentEnricher()
    embedding_enricher = SentenceTransformersEmbeddingEnricher()

    enriched = asyncio.run(equipment_enricher.enrich(recipes))

    # Warn if instructions missing (equipment works best with instructions)
    missing = [d.get("id", "unknown") for d in enriched if not d.get("instructions")]
    if missing:
        print(f"Warning: documents missing instructions: {missing}")

    enriched = asyncio.run(embedding_enricher.enrich(enriched))

    save_recipes(output_path, enriched)
    print(f"Wrote {output_path} with {len(enriched)} documents")


if __name__ == "__main__":
    main()
