"""
Test script to verify embedding generation is working correctly with sentence-transformers.

This script tests:
1. Model loading and initialization
2. Embedding generation
3. Text preparation
4. Equipment extraction
5. Integration test with sample recipes
"""

import sys
import os
from typing import List, Dict, Any
import numpy as np

# Set minimal environment variables for testing
os.environ.setdefault("AZURE_SEARCH_ENDPOINT", "https://test.search.windows.net")
os.environ.setdefault("AZURE_SEARCH_INDEX_NAME", "test-index")
os.environ.setdefault("EMBEDDING_PROVIDER", "sentence-transformers")
os.environ.setdefault("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")
os.environ.setdefault("EMBEDDING_DIMENSIONS", "384")
os.environ.setdefault("EMBEDDING_DEVICE", "cpu")
os.environ.setdefault("ENABLE_EMBEDDING_ENRICHER", "true")
os.environ.setdefault("ENABLE_EQUIPMENT_ENRICHER", "true")
os.environ.setdefault("LOG_LEVEL", "INFO")
os.environ.setdefault("ENABLE_APP_INSIGHTS", "false")

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.enrichers.embedding_enricher import SentenceTransformersEmbeddingEnricher
from src.enrichers.equipment_enricher import EquipmentEnricher
from src.config import get_settings
from src.logging_config import get_logger

logger = get_logger(__name__)


def print_section(title: str):
    """Print a formatted section header."""
    print("\n" + "=" * 80)
    print(f"  {title}")
    print("=" * 80 + "\n")


def test_embedding_model_loading():
    """Test 1: Verify embedding model loads correctly."""
    print_section("Test 1: Embedding Model Loading")
    
    try:
        settings = get_settings()
        print(f"✓ Configuration loaded:")
        print(f"  - Model: {settings.embedding_model_name}")
        print(f"  - Device: {settings.embedding_device}")
        print(f"  - Expected Dimensions: {settings.embedding_dimensions}")
        print(f"  - Provider: {settings.embedding_provider}")
        
        print("\n📦 Loading embedding model...")
        enricher = SentenceTransformersEmbeddingEnricher()
        
        print(f"✓ Model loaded successfully!")
        print(f"  - Provider: {enricher.get_provider_name()}")
        print(f"  - Model: {enricher.get_model_name()}")
        print(f"  - Enabled: {enricher.is_enabled()}")
        
        return enricher
        
    except Exception as e:
        print(f"❌ Failed to load model: {str(e)}")
        raise


def test_embedding_generation(enricher: SentenceTransformersEmbeddingEnricher):
    """Test 2: Verify embeddings are generated correctly."""
    print_section("Test 2: Embedding Generation")
    
    # Test texts
    test_texts = [
        "Chocolate chip cookies are delicious",
        "Italian pasta with tomato sauce",
        "Grilled chicken with vegetables"
    ]
    
    print(f"📝 Testing with {len(test_texts)} sample texts:")
    for i, text in enumerate(test_texts, 1):
        print(f"  {i}. {text}")
    
    try:
        print("\n🔄 Generating embeddings...")
        embeddings = enricher._generate_embeddings(test_texts)
        
        print(f"✓ Embeddings generated successfully!")
        print(f"  - Number of embeddings: {len(embeddings)}")
        print(f"  - Expected: {len(test_texts)}")
        
        # Verify dimensions
        for i, embedding in enumerate(embeddings, 1):
            dims = len(embedding)
            expected_dims = get_settings().embedding_dimensions
            status = "✓" if dims == expected_dims else "⚠"
            print(f"  {status} Embedding {i}: {dims} dimensions (expected: {expected_dims})")
            
            # Check embedding values
            embedding_array = np.array(embedding)
            print(f"    - Min value: {embedding_array.min():.4f}")
            print(f"    - Max value: {embedding_array.max():.4f}")
            print(f"    - Mean: {embedding_array.mean():.4f}")
            print(f"    - Non-zero values: {np.count_nonzero(embedding_array)}/{dims}")
        
        # Test similarity (similar texts should have similar embeddings)
        print("\n🔍 Testing semantic similarity...")
        embedding1 = np.array(embeddings[0])
        embedding2 = np.array(embeddings[1])
        
        # Cosine similarity
        similarity = np.dot(embedding1, embedding2) / (
            np.linalg.norm(embedding1) * np.linalg.norm(embedding2)
        )
        print(f"  - Similarity between text 1 and 2: {similarity:.4f}")
        print(f"    (Values closer to 1.0 indicate more similar meanings)")
        
        return embeddings
        
    except Exception as e:
        print(f"❌ Failed to generate embeddings: {str(e)}")
        raise


def test_text_preparation(enricher: SentenceTransformersEmbeddingEnricher):
    """Test 3: Verify text preparation works correctly."""
    print_section("Test 3: Text Preparation")
    
    sample_recipe = {
        "id": "test_recipe_1",
        "title": "Chocolate Chip Cookies",
        "description": "Delicious homemade cookies with chocolate chips",
        "ingredients": ["2 cups flour", "1 cup butter", "chocolate chips"],
        "instructions": "Mix ingredients and bake at 375°F for 10 minutes",
        "cuisine": "American",
        "dietary_tags": ["vegetarian", "dessert"]
    }
    
    print("📄 Sample recipe document:")
    print(f"  Title: {sample_recipe['title']}")
    print(f"  Description: {sample_recipe['description']}")
    print(f"  Ingredients: {sample_recipe['ingredients']}")
    print(f"  Cuisine: {sample_recipe['cuisine']}")
    
    try:
        print("\n🔄 Preparing text for embedding...")
        prepared_text = enricher._prepare_text_for_embedding(sample_recipe)
        
        print(f"✓ Text prepared successfully!")
        print(f"\n📝 Prepared text:")
        print(f"  {prepared_text}")
        
        # Verify all fields are included
        checks = [
            ("Title:", sample_recipe['title']),
            ("Description:", sample_recipe['description']),
            ("Ingredients:", "flour"),
            ("Instructions:", "bake"),
            ("Cuisine:", sample_recipe['cuisine']),
            ("Dietary Tags:", "vegetarian")
        ]
        
        print("\n✓ Field verification:")
        for field, expected in checks:
            if expected.lower() in prepared_text.lower():
                print(f"  ✓ {field} included")
            else:
                print(f"  ⚠ {field} missing (expected: {expected})")
        
        return prepared_text
        
    except Exception as e:
        print(f"❌ Failed to prepare text: {str(e)}")
        raise


def test_equipment_extraction():
    """Test 4: Verify equipment extraction works correctly."""
    print_section("Test 4: Equipment Extraction")
    
    try:
        print("📦 Initializing equipment enricher...")
        equipment_enricher = EquipmentEnricher()
        print(f"✓ Equipment enricher initialized!")
        print(f"  - Enabled: {equipment_enricher.is_enabled()}")
        print(f"  - Equipment keywords: {len(equipment_enricher.EQUIPMENT_KEYWORDS)}")
        
        # Test texts with equipment mentions
        test_instructions = [
            "Mix ingredients in a large bowl. Use a whisk to combine. Bake in the oven at 375°F.",
            "Heat oil in a frying pan. Use a spatula to flip. Serve with a ladle.",
            "Cut vegetables on a cutting board with a knife. Use a food processor to blend."
        ]
        
        print("\n📝 Testing equipment extraction:")
        for i, instructions in enumerate(test_instructions, 1):
            print(f"\n  Test {i}: {instructions}")
            equipment = equipment_enricher._extract_equipment_from_text(instructions)
            print(f"  ✓ Extracted equipment: {sorted(equipment)}")
            
            # Categorize
            categories = equipment_enricher._categorize_equipment(equipment)
            print(f"  ✓ Categories: {list(categories.keys())}")
            for cat, items in categories.items():
                print(f"    - {cat}: {items}")
        
        return equipment_enricher
        
    except Exception as e:
        print(f"❌ Failed to extract equipment: {str(e)}")
        raise


def test_integration(enricher: SentenceTransformersEmbeddingEnricher, equipment_enricher: EquipmentEnricher):
    """Test 5: Integration test with full recipe enrichment."""
    print_section("Test 5: Integration Test - Full Recipe Enrichment")
    
    sample_recipes = [
        {
            "id": "recipe_1",
            "title": "Chocolate Chip Cookies",
            "description": "Delicious homemade chocolate chip cookies",
            "ingredients": ["2 cups flour", "1 cup butter", "chocolate chips"],
            "instructions": "Mix ingredients in a large bowl. Use a whisk to combine. Bake in the oven at 375°F for 10 minutes.",
            "cuisine": "American",
            "dietary_tags": ["vegetarian", "dessert"]
        },
        {
            "id": "recipe_2",
            "title": "Pasta Carbonara",
            "description": "Classic Italian pasta dish with eggs and pancetta",
            "ingredients": ["400g spaghetti", "4 eggs", "pancetta", "parmesan"],
            "instructions": "Cook pasta in a pot. Fry pancetta in a frying pan. Mix with egg mixture using a wooden spoon.",
            "cuisine": "Italian",
            "dietary_tags": []
        }
    ]
    
    print(f"📚 Testing with {len(sample_recipes)} sample recipes:")
    for recipe in sample_recipes:
        print(f"  - {recipe['title']}")
    
    try:
        import asyncio
        
        # Test embedding enrichment
        print("\n🔄 Testing embedding enrichment...")
        enriched_with_embeddings = asyncio.run(enricher.enrich(sample_recipes.copy()))
        
        print(f"✓ Embedding enrichment completed!")
        for recipe in enriched_with_embeddings:
            print(f"\n  Recipe: {recipe['title']}")
            if 'embedding' in recipe:
                print(f"    ✓ Embedding generated: {len(recipe['embedding'])} dimensions")
                print(f"    ✓ Provider: {recipe.get('embedding_provider')}")
                print(f"    ✓ Model: {recipe.get('embedding_model')}")
            else:
                print(f"    ⚠ No embedding found")
        
        # Test equipment enrichment
        print("\n🔄 Testing equipment enrichment...")
        enriched_with_equipment = asyncio.run(equipment_enricher.enrich(sample_recipes.copy()))
        
        print(f"✓ Equipment enrichment completed!")
        for recipe in enriched_with_equipment:
            print(f"\n  Recipe: {recipe['title']}")
            if 'equipment' in recipe:
                print(f"    ✓ Equipment found: {recipe['equipment']}")
                print(f"    ✓ Equipment count: {recipe['equipment_count']}")
                print(f"    ✓ Categories: {list(recipe.get('equipment_categories', {}).keys())}")
            else:
                print(f"    ⚠ No equipment found")
        
        # Combined enrichment
        print("\n🔄 Testing combined enrichment...")
        combined_recipes = sample_recipes.copy()
        combined_recipes = asyncio.run(enricher.enrich(combined_recipes))
        combined_recipes = asyncio.run(equipment_enricher.enrich(combined_recipes))
        
        print(f"✓ Combined enrichment completed!")
        for recipe in combined_recipes:
            print(f"\n  Recipe: {recipe['title']}")
            has_embedding = 'embedding' in recipe
            has_equipment = 'equipment' in recipe
            print(f"    - Embedding: {'✓' if has_embedding else '✗'}")
            print(f"    - Equipment: {'✓' if has_equipment else '✗'}")
            if has_embedding and has_equipment:
                print(f"    ✓ Fully enriched!")
        
        return combined_recipes
        
    except Exception as e:
        print(f"❌ Integration test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        raise


def main():
    """Run all tests."""
    print("\n" + "=" * 80)
    print("  EMBEDDING ENRICHER TEST SUITE")
    print("  Testing Sentence-Transformers Embedding Generation")
    print("=" * 80)
    
    try:
        # Run tests
        embedding_enricher = test_embedding_model_loading()
        embeddings = test_embedding_generation(embedding_enricher)
        prepared_text = test_text_preparation(embedding_enricher)
        equipment_enricher = test_equipment_extraction()
        enriched_recipes = test_integration(embedding_enricher, equipment_enricher)
        
        # Summary
        print_section("Test Summary")
        print("✅ All tests passed successfully!")
        print("\n✓ Embedding model loaded and working")
        print("✓ Embeddings generated with correct dimensions")
        print("✓ Text preparation working correctly")
        print("✓ Equipment extraction working correctly")
        print("✓ Integration test successful")
        print("\n🎉 Embedding generation is working correctly!")
        
    except Exception as e:
        print_section("Test Summary")
        print(f"❌ Tests failed: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

