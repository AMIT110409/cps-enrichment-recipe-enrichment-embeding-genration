# Local Development Guide

This guide covers running the service locally for development without requiring Azure Application Insights.

## Quick Local Setup (No Azure App Insights)

For local development, you can run the service without Application Insights telemetry.

### Minimal Configuration

Create a `.env` file with just the essentials:

```env
# Azure AI Search Configuration (Required)
AZURE_SEARCH_ENDPOINT=https://your-search-service.search.windows.net
AZURE_SEARCH_KEY=your-search-key
AZURE_SEARCH_INDEX_NAME=recipes-index

# Disable Application Insights for local dev
ENABLE_APP_INSIGHTS=false

# Optional: Embedding Configuration
EMBEDDING_MODEL_NAME=all-MiniLM-L6-v2
EMBEDDING_DIMENSIONS=384
EMBEDDING_DEVICE=cpu

# Optional: Service Configuration
LOG_LEVEL=DEBUG
BATCH_SIZE=10
ENRICHMENT_INTERVAL_SECONDS=30
```

### What Happens Without App Insights?

When `ENABLE_APP_INSIGHTS=false` or no connection string is provided:

✅ **Logging**: Console logging works normally (JSON format to stdout)
✅ **Metrics**: Metrics tracking calls are no-ops (silently ignored)
✅ **Enrichment**: All enrichment functionality works normally
✅ **Service**: Service runs without any telemetry overhead

You'll see log messages like:
```json
{
  "level": "INFO",
  "message": "Azure Application Insights logging disabled",
  "enabled": false,
  "configured": false
}
```

```json
{
  "level": "INFO",
  "message": "Metrics client disabled - Azure Application Insights not configured"
}
```

## Full Setup (With Azure App Insights)

For production-like local testing with telemetry:

```env
# Azure AI Search Configuration
AZURE_SEARCH_ENDPOINT=https://your-search-service.search.windows.net
AZURE_SEARCH_KEY=your-search-key
AZURE_SEARCH_INDEX_NAME=recipes-index

# Enable Application Insights
ENABLE_APP_INSIGHTS=true
APPLICATIONINSIGHTS_CONNECTION_STRING=InstrumentationKey=xxx;IngestionEndpoint=https://...

# Rest of configuration...
```

## Running Locally

### Option 1: Python Virtual Environment

```bash
# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Create minimal .env (see above)
nano .env

# Run service
python -m src.main
```

### Option 2: Docker (Local)

```bash
# Create .env with minimal config
cp config.example.env .env
# Edit .env and set ENABLE_APP_INSIGHTS=false

# Run with docker-compose
docker-compose up
```

## Development Workflow

### Testing Changes

1. **Quick Iteration**:
```bash
# Set small batch size and short interval
BATCH_SIZE=5
ENRICHMENT_INTERVAL_SECONDS=10
```

2. **Debug Mode**:
```bash
# Enable verbose logging
LOG_LEVEL=DEBUG
```

3. **Test Specific Enrichers**:
```bash
# Disable embedding generation (faster)
ENABLE_EMBEDDING_ENRICHER=false
ENABLE_INGREDIENTS_ENRICHER=true
```

### Console Output

Without App Insights, you'll see clean console output:

```json
{"asctime": "2025-10-24 10:30:15", "level": "INFO", "logger": "recipe_enrichment.main", "message": "Starting Recipe Enrichment Service", "service": "recipe-enrichment-service", "environment": "development"}
{"asctime": "2025-10-24 10:30:15", "level": "INFO", "logger": "recipe_enrichment.logging_config", "message": "Azure Application Insights logging disabled", "enabled": false, "configured": false}
{"asctime": "2025-10-24 10:30:15", "level": "INFO", "logger": "recipe_enrichment.metrics", "message": "Metrics client disabled - Azure Application Insights not configured"}
{"asctime": "2025-10-24 10:30:16", "level": "INFO", "logger": "recipe_enrichment.enrichment_service", "message": "EnrichmentService initialized", "enrichers": ["EmbeddingEnricher", "IngredientsEnricher"], "batch_size": 10}
```

## Testing with Sample Data

### 1. Create Test Documents

Add test documents to your Azure Search index with `needsEnrichment: true`:

```python
# test_data.py
from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential

client = SearchClient(
    endpoint="https://your-service.search.windows.net",
    index_name="recipes-index",
    credential=AzureKeyCredential("your-key")
)

test_recipes = [
    {
        "id": "test-001",
        "title": "Spaghetti Carbonara",
        "description": "Classic Italian pasta",
        "ingredients": [
            "400g spaghetti",
            "200g pancetta, diced",
            "4 eggs",
            "100g parmesan"
        ],
        "instructions": "Cook pasta. Fry pancetta. Mix with eggs and cheese.",
        "needsEnrichment": True
    }
]

client.upload_documents(documents=test_recipes)
print("Test data uploaded")
```

### 2. Run Service

```bash
python -m src.main
```

### 3. Verify Results

Check that documents are enriched:

```python
# verify_enrichment.py
from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential

client = SearchClient(
    endpoint="https://your-service.search.windows.net",
    index_name="recipes-index",
    credential=AzureKeyCredential("your-key")
)

# Get the test document
result = client.get_document(key="test-001")

print(f"needsEnrichment: {result.get('needsEnrichment')}")  # Should be False
print(f"has embedding: {'embedding' in result}")  # Should be True
print(f"embedding dimensions: {len(result.get('embedding', []))}")  # Should be 384
print(f"parsed ingredients: {len(result.get('parsed_ingredients', []))}")  # Should be 4
```

## Debugging Tips

### Enable Debug Logging

```env
LOG_LEVEL=DEBUG
```

This will show detailed information:
- Document IDs being processed
- Embedding generation details
- Ingredient parsing results
- API call timings

### Test Individual Enrichers

Create a test script:

```python
# test_enricher.py
import asyncio
from src.enrichers import IngredientsEnricher

async def test():
    enricher = IngredientsEnricher()
    
    test_doc = {
        "id": "test",
        "ingredients": [
            "2 cups flour",
            "1 tsp salt",
            "3 eggs"
        ]
    }
    
    result = await enricher.enrich([test_doc])
    
    print("Parsed ingredients:")
    for ing in result[0]['parsed_ingredients']:
        print(f"  - {ing['ingredient_name']}: {ing['quantity']} {ing['unit']}")

asyncio.run(test())
```

### Check for Errors

Filter logs for errors:

```bash
python -m src.main 2>&1 | grep ERROR
```

### Monitor Resource Usage

```bash
# CPU and memory
top -p $(pgrep -f "python -m src.main")

# Or with docker
docker stats recipe-enrichment-service
```

## Performance Optimization

### For Faster Local Development

```env
# Small batches
BATCH_SIZE=5

# Short intervals
ENRICHMENT_INTERVAL_SECONDS=10

# Disable expensive enrichers
ENABLE_EMBEDDING_ENRICHER=false
```

### For Testing at Scale

```env
# Larger batches
BATCH_SIZE=100

# Use GPU if available
EMBEDDING_DEVICE=cuda
```

## Common Issues

### Issue: No Documents Being Processed

**Check**:
1. Do documents have `needsEnrichment: true`?
2. Is the index name correct?
3. Are Azure Search credentials valid?

**Solution**:
```bash
# Test Azure Search connection
python -c "
from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential
client = SearchClient(
    endpoint='https://your-service.search.windows.net',
    index_name='recipes-index',
    credential=AzureKeyCredential('your-key')
)
results = list(client.search('*', filter='needsEnrichment eq true', top=1))
print(f'Found {len(results)} documents needing enrichment')
"
```

### Issue: Model Download Slow

First run downloads the embedding model (~80MB).

**Solution**:
```bash
# Pre-download the model
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"
```

### Issue: Out of Memory

**Solution**:
```env
BATCH_SIZE=5  # Reduce batch size
```

## IDE Configuration

### VS Code

Create `.vscode/launch.json`:

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Python: Enrichment Service",
      "type": "python",
      "request": "launch",
      "module": "src.main",
      "console": "integratedTerminal",
      "envFile": "${workspaceFolder}/.env",
      "justMyCode": false
    }
  ]
}
```

### PyCharm

1. Run → Edit Configurations
2. Add Python configuration
3. Script path: `src/main.py`
4. Environment variables: Load from `.env`
5. Working directory: Project root

## Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test file
pytest tests/test_enrichers.py

# Run with verbose output
pytest -v

# Run with debug logging
pytest -s --log-cli-level=DEBUG
```

## Clean Up

### Stop Service

```bash
# If running in terminal
Ctrl+C

# If running with docker-compose
docker-compose down
```

### Reset Test Data

```python
# reset_test_data.py
from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential

client = SearchClient(
    endpoint="https://your-service.search.windows.net",
    index_name="recipes-index",
    credential=AzureKeyCredential("your-key")
)

# Delete test documents
test_ids = ["test-001", "test-002"]
client.delete_documents(documents=[{"id": id} for id in test_ids])
print("Test data removed")
```

## Next Steps

Once local development is working:

1. Test with production-like data volume
2. Enable App Insights for monitoring
3. Optimize batch sizes and intervals
4. Deploy to staging environment
5. See [DEPLOYMENT.md](DEPLOYMENT.md) for production deployment

## Getting Help

- Check logs: Look for ERROR or WARNING messages
- Enable debug logging: `LOG_LEVEL=DEBUG`
- Test individual components: Use test scripts above
- Review configuration: `python -c "from src.config import get_settings; print(get_settings())"`

