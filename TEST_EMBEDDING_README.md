# Testing Embedding Generation

This guide explains how to test the embedding enricher to verify that embeddings are being generated correctly using sentence-transformers.

## Prerequisites

1. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Environment Configuration**
   Create a `.env` file (or copy from `config.example.env`) with minimal settings:
   ```env
   EMBEDDING_PROVIDER=sentence-transformers
   EMBEDDING_MODEL_NAME=all-MiniLM-L6-v2
   EMBEDDING_DIMENSIONS=384
   EMBEDDING_DEVICE=cpu
   ENABLE_EMBEDDING_ENRICHER=true
   ENABLE_EQUIPMENT_ENRICHER=true
   
   # Required for config to load (but not used in tests)
   AZURE_SEARCH_ENDPOINT=https://test.search.windows.net
   AZURE_SEARCH_INDEX_NAME=test-index
   ```

## Running the Test

### Option 1: Run the Comprehensive Test Script

```bash
python test_embedding_generation.py
```

This script will:
1. ✅ Load and verify the embedding model
2. ✅ Generate embeddings for sample texts
3. ✅ Test text preparation
4. ✅ Test equipment extraction
5. ✅ Run integration tests

### Option 2: Quick Manual Test

You can also test directly in Python:

```python
from src.enrichers.embedding_enricher import SentenceTransformersEmbeddingEnricher
import asyncio

# Initialize
enricher = SentenceTransformersEmbeddingEnricher()

# Test document
recipe = {
    "title": "Chocolate Chip Cookies",
    "description": "Delicious cookies",
    "ingredients": ["flour", "butter", "chocolate"],
    "instructions": "Mix and bake",
    "cuisine": "American"
}

# Generate embedding
result = asyncio.run(enricher.enrich([recipe]))

# Check result
if 'embedding' in result[0]:
    print(f"✅ Embedding generated: {len(result[0]['embedding'])} dimensions")
    print(f"   Model: {result[0]['embedding_model']}")
else:
    print("❌ No embedding generated")
```

## Expected Output

When running successfully, you should see:

```
================================================================================
  EMBEDDING ENRICHER TEST SUITE
  Testing Sentence-Transformers Embedding Generation
================================================================================

================================================================================
  Test 1: Embedding Model Loading
================================================================================

✓ Configuration loaded:
  - Model: all-MiniLM-L6-v2
  - Device: cpu
  - Expected Dimensions: 384
  - Provider: sentence-transformers

📦 Loading embedding model...
✓ Model loaded successfully!
  - Provider: sentence-transformers
  - Model: all-MiniLM-L6-v2
  - Enabled: True

[Additional test outputs...]

🎉 Embedding generation is working correctly!
```

## Troubleshooting

### Issue: ModuleNotFoundError
**Solution**: Install dependencies:
```bash
pip install -r requirements.txt
```

### Issue: Model download is slow
**Solution**: The first run downloads the model (~80MB). Subsequent runs will be faster as it's cached.

### Issue: CUDA/GPU errors
**Solution**: Set `EMBEDDING_DEVICE=cpu` in your `.env` file if you don't have GPU support.

### Issue: Out of memory
**Solution**: Use a smaller model like `paraphrase-MiniLM-L3-v2` (smaller, faster).

## What Gets Tested

1. **Model Loading**: Verifies the sentence-transformers model loads correctly
2. **Embedding Generation**: Creates embeddings with correct dimensions
3. **Text Preparation**: Combines recipe fields into embedding-ready text
4. **Equipment Extraction**: Tests equipment keyword matching
5. **Integration**: Tests full enrichment pipeline

## Verification Checklist

After running tests, verify:
- [ ] Model loads without errors
- [ ] Embeddings have correct dimensions (384 for all-MiniLM-L6-v2)
- [ ] Embedding values are non-zero
- [ ] Text preparation includes all recipe fields
- [ ] Equipment extraction finds equipment in instructions
- [ ] Integration test enriches documents completely



