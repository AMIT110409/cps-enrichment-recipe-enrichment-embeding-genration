# Enricher Explanation: Embedding and Equipment Enrichers

## Overview

This document provides a detailed explanation of the **Embedding Enricher** and **Equipment Enricher** components in the recipe search enrichment service.

---

## 1. Embedding Enricher (`SentenceTransformersEmbeddingEnricher`)

### Purpose
The Embedding Enricher generates vector embeddings (numerical representations) for recipe documents using sentence-transformers models. These embeddings enable semantic search, allowing users to find recipes based on meaning rather than exact keyword matches.

### Architecture

#### Class Hierarchy
```
BaseEnricher (abstract base)
    └── BaseEmbeddingEnricher (abstract base for embeddings)
        └── SentenceTransformersEmbeddingEnricher (concrete implementation)
```

#### Key Components

1. **Initialization (`__init__`)**
   - Loads the sentence-transformers model (default: `all-MiniLM-L6-v2`)
   - Configures device (CPU or CUDA/GPU)
   - Verifies embedding dimensions match configuration
   - Auto-adjusts dimensions if there's a mismatch

2. **Text Preparation (`_prepare_text_for_embedding`)**
   - Combines multiple recipe fields into a single text string:
     - Title
     - Description
     - Ingredients (comma-separated)
     - Instructions
     - Cuisine
     - Dietary tags
   - Format: `"Title: ... | Description: ... | Ingredients: ... | Instructions: ... | Cuisine: ... | Dietary Tags: ..."`

3. **Embedding Generation (`_generate_embeddings`)**
   - Uses `model.encode()` to generate embeddings for multiple texts
   - Processes in batch for efficiency
   - Converts numpy arrays to lists for JSON serialization
   - Tracks metrics (duration, success/failure)

4. **Enrichment Process (`enrich` - inherited from base)**
   - Prepares texts for all documents
   - Generates embeddings in batch
   - Adds metadata to documents:
     - `embedding`: Vector of floats
     - `embedding_dimensions`: Size of vector (e.g., 384)
     - `embedding_provider`: "sentence-transformers"
     - `embedding_model`: Model name (e.g., "all-MiniLM-L6-v2")

### Configuration

Environment variables:
- `EMBEDDING_PROVIDER=sentence-transformers` (default)
- `EMBEDDING_MODEL_NAME=all-MiniLM-L6-v2` (default, 384 dimensions)
- `EMBEDDING_DEVICE=cpu` (or `cuda` for GPU)
- `ENABLE_EMBEDDING_ENRICHER=true`

### Example Output

```json
{
  "id": "recipe123",
  "title": "Chocolate Chip Cookies",
  "embedding": [0.123, -0.456, 0.789, ...],  // 384-dimensional vector
  "embedding_dimensions": 384,
  "embedding_provider": "sentence-transformers",
  "embedding_model": "all-MiniLM-L6-v2"
}
```

### Benefits
- ✅ **Free**: No API costs (runs locally)
- ✅ **Fast**: ~700 sentences/sec on CPU
- ✅ **Private**: No data leaves your infrastructure
- ✅ **Scalable**: No per-request limits

---

## 2. Equipment Enricher (`EquipmentEnricher`)

### Purpose
The Equipment Enricher extracts kitchen equipment and utensils mentioned in recipe instructions, titles, and descriptions. This helps users understand what tools they need before starting a recipe.

### Architecture

#### Class Hierarchy
```
BaseEnricher (abstract base)
    └── EquipmentEnricher (concrete implementation)
```

#### Key Components

1. **Equipment Keywords Dictionary**
   - Comprehensive list of 100+ kitchen items categorized:
     - **Cookware**: pans, pots, skillets, woks
     - **Bakeware**: baking sheets, cake pans, muffin tins
     - **Utensils**: spoons, spatulas, whisks, tongs
     - **Appliances**: ovens, blenders, mixers, air fryers
     - **Measuring Tools**: cups, spoons, scales, thermometers
     - **Cutting Tools**: knives, cutting boards, peelers
     - **Specialty Tools**: rolling pins, garlic presses, pizza cutters
     - **Other**: foil, parchment paper, cooling racks

2. **Pattern Compilation (`_compile_patterns`)**
   - Creates regex pattern from equipment keywords
   - Sorted by length (longest first) to match "frying pan" before "pan"
   - Uses word boundaries to avoid false positives
   - Handles plural forms (e.g., "pans" → "pan")

3. **Equipment Extraction (`_extract_equipment_from_text`)**
   - Scans text using compiled regex pattern
   - Normalizes matches (lowercase, removes plural 's')
   - Returns a set of unique equipment items

4. **Categorization (`_categorize_equipment`)**
   - Groups equipment into categories:
     - `cookware`
     - `bakeware`
     - `utensils`
     - `appliances`
     - `measuring_tools`
     - `cutting_tools`
     - `specialty_tools`
     - `other`

5. **Enrichment Process (`enrich`)**
   - Extracts equipment from:
     - Instructions (primary source)
     - Title (if available)
     - Description (if available)
   - Combines all found equipment
   - Categorizes equipment
   - Adds to document:
     - `equipment`: Sorted list of equipment items
     - `equipment_count`: Number of items found
     - `equipment_categories`: Dictionary of categorized equipment

### Example Output

```json
{
  "id": "recipe123",
  "title": "Chocolate Chip Cookies",
  "instructions": "Mix ingredients in a large bowl. Use a whisk to combine. Bake in the oven at 375°F.",
  "equipment": ["bowl", "oven", "whisk"],
  "equipment_count": 3,
  "equipment_categories": {
    "appliances": ["oven"],
    "utensils": ["whisk"],
    "other": ["bowl"]
  }
}
```

### Benefits
- ✅ **Fast**: Regex-based pattern matching (no ML models)
- ✅ **Comprehensive**: 100+ equipment items recognized
- ✅ **Categorized**: Equipment grouped by type
- ✅ **Normalized**: Handles plurals and variations

---

## How They Work Together

1. **Embedding Enricher** adds semantic search capabilities:
   - User searches: "easy dessert recipes"
   - Finds recipes with similar meanings, not just exact keyword matches

2. **Equipment Enricher** adds practical information:
   - User sees what equipment is needed before starting
   - Helps filter recipes by available equipment

Both enrichers run as part of the enrichment pipeline, processing batches of recipes from Azure AI Search.

---

## Testing

See `test_embedding_generation.py` for a comprehensive test script that verifies:
- Embedding model loads correctly
- Embeddings are generated with correct dimensions
- Text preparation works correctly
- Equipment extraction works correctly



