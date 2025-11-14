"""
Script to show the text that will be used for embedding generation.
This helps you understand what text is being sent to the embedding model.
"""

import os
import sys
import json
from typing import Dict, Any, List

# Set default environment variables
os.environ.setdefault("EMBEDDING_PROVIDER", "sentence-transformers")
os.environ.setdefault("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")

from src.enrichers.embedding_enricher import SentenceTransformersEmbeddingEnricher
from src.azure_search_client import get_search_client
from batch_enrich_azure_recipes import to_internal_doc, fetch_recipes_batch

def show_embedding_text_for_recipes(recipe_ids: List[str] = None, limit: int = 5):
    """
    Show the embedding text for recipes.
    
    Args:
        recipe_ids: List of specific recipe IDs to show (optional)
        limit: Number of recipes to show if recipe_ids not provided
    """
    try:
        # Initialize embedding enricher
        enricher = SentenceTransformersEmbeddingEnricher()
        
        # Get recipes from Azure
        search_client = get_search_client()
        
        if recipe_ids:
            # Fetch specific recipes
            recipes = []
            for recipe_id in recipe_ids:
                try:
                    doc = search_client.get_document(key=recipe_id)
                    recipes.append(dict(doc))
                except Exception as e:
                    print(f"⚠️  Could not fetch recipe {recipe_id}: {e}")
        else:
            # Fetch a batch of recipes
            print(f"📥 Fetching {limit} recipes from Azure...")
            recipes = fetch_recipes_batch(search_client, None, limit, 0)
        
        if not recipes:
            print("❌ No recipes found")
            return
        
        print(f"\n{'='*80}")
        print(f"Embedding Text Preview for {len(recipes)} Recipe(s)")
        print(f"{'='*80}\n")
        
        for idx, recipe in enumerate(recipes, 1):
            # Convert to internal format
            internal_doc = to_internal_doc(recipe)
            
            # Prepare text for embedding
            embedding_text = enricher._prepare_text_for_embedding(internal_doc)
            
            recipe_id = recipe.get("recipeId") or recipe.get("id") or "unknown"
            recipe_name = recipe.get("friendlyName") or recipe.get("name") or "Unknown Recipe"
            
            print(f"Recipe #{idx}: {recipe_name} (ID: {recipe_id})")
            print(f"{'-'*80}")
            print(f"📝 Embedding Text ({len(embedding_text)} characters):")
            print(f"{embedding_text}")
            print()
            
            # Show breakdown
            print("📋 Text Components:")
            if internal_doc.get("title"):
                print(f"  • Title: {internal_doc['title']}")
            if internal_doc.get("description"):
                desc = internal_doc['description'][:100] + "..." if len(internal_doc['description']) > 100 else internal_doc['description']
                print(f"  • Description: {desc}")
            if internal_doc.get("ingredients"):
                ingredients = internal_doc['ingredients']
                if isinstance(ingredients, list):
                    print(f"  • Ingredients ({len(ingredients)}): {', '.join(str(i)[:50] for i in ingredients[:5])}")
                    if len(ingredients) > 5:
                        print(f"    ... and {len(ingredients) - 5} more")
                else:
                    print(f"  • Ingredients: {str(ingredients)[:100]}")
            if internal_doc.get("instructions"):
                inst = internal_doc['instructions'][:100] + "..." if len(internal_doc['instructions']) > 100 else internal_doc['instructions']
                print(f"  • Instructions: {inst}")
            if internal_doc.get("cuisine"):
                print(f"  • Cuisine: {internal_doc['cuisine']}")
            if internal_doc.get("dietary_tags"):
                print(f"  • Dietary Tags: {', '.join(internal_doc['dietary_tags'])}")
            
            print(f"\n{'='*80}\n")
        
        # Show summary
        print("📊 Summary:")
        print(f"  • Total recipes shown: {len(recipes)}")
        print(f"  • Embedding format: 'Title: ... | Description: ... | Ingredients: ... | Instructions: ... | Cuisine: ... | Dietary Tags: ...'")
        print(f"  • Text separator: ' | '")
        print(f"  • Model: {enricher.get_model_name()}")
        print(f"  • Provider: {enricher.get_provider_name()}")
        
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


def show_embedding_text_from_file(file_path: str, limit: int = 5):
    """
    Show embedding text for recipes from a JSON file.
    
    Args:
        file_path: Path to JSON file with recipes
        limit: Number of recipes to show
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Extract recipes from different JSON structures
        if isinstance(data, list):
            recipes = data[:limit]
        elif isinstance(data, dict) and "results" in data:
            recipes = data["results"][:limit]
        else:
            print(f"❌ Unsupported JSON structure in {file_path}")
            return
        
        enricher = SentenceTransformersEmbeddingEnricher()
        
        print(f"\n{'='*80}")
        print(f"Embedding Text Preview from {file_path}")
        print(f"{'='*80}\n")
        
        for idx, recipe in enumerate(recipes, 1):
            internal_doc = to_internal_doc(recipe)
            embedding_text = enricher._prepare_text_for_embedding(internal_doc)
            
            recipe_id = recipe.get("recipeId") or recipe.get("id") or "unknown"
            recipe_name = recipe.get("friendlyName") or recipe.get("name") or "Unknown Recipe"
            
            print(f"Recipe #{idx}: {recipe_name} (ID: {recipe_id})")
            print(f"{'-'*80}")
            print(f"📝 Embedding Text ({len(embedding_text)} characters):")
            print(f"{embedding_text}")
            print(f"\n{'='*80}\n")
        
    except Exception as e:
        print(f"❌ Error reading file: {str(e)}")
        import traceback
        traceback.print_exc()


def main():
    """Main entry point"""
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        
        if arg == "--help" or arg == "-h":
            print("""
Show Embedding Text Utility
============================

Usage:
  python show_embedding_text.py [OPTIONS]

Options:
  --file PATH          Show embedding text from a JSON file
  --ids ID1 ID2 ...    Show embedding text for specific recipe IDs
  --limit N           Show N recipes (default: 5)
  --help, -h           Show this help message

Examples:
  # Show text for 5 recipes from Azure
  python show_embedding_text.py --limit 5
  
  # Show text for specific recipe IDs
  python show_embedding_text.py --ids recipe123 recipe456
  
  # Show text from a JSON file
  python show_embedding_text.py --file enriched_results.json --limit 3
            """)
            return
        
        if arg == "--file" and len(sys.argv) > 2:
            file_path = sys.argv[2]
            limit = int(sys.argv[3]) if len(sys.argv) > 3 else 5
            show_embedding_text_from_file(file_path, limit)
            return
        
        if arg == "--ids" and len(sys.argv) > 2:
            recipe_ids = sys.argv[2:]
            show_embedding_text_for_recipes(recipe_ids=recipe_ids)
            return
        
        if arg == "--limit" and len(sys.argv) > 2:
            limit = int(sys.argv[2])
            show_embedding_text_for_recipes(limit=limit)
            return
    
    # Default: show 5 recipes from Azure
    show_embedding_text_for_recipes(limit=5)


if __name__ == "__main__":
    main()

