# Quick Start Guide

Get the Recipe Search Enrichment Service running in 5 minutes.

## Prerequisites

- Docker and Docker Compose installed
- Azure AI Search service with a recipe index
- (Optional) Azure Application Insights resource for monitoring

## Step 1: Clone and Setup

```bash
# Clone the repository
git clone <repository-url>
cd CPS.recipe-search-enrichment

# Copy environment configuration
cp config.example.env .env
```

## Step 2: Configure Environment

Edit `.env` file with your credentials:

```env
# Required Configuration
AZURE_SEARCH_ENDPOINT=https://YOUR-SEARCH-SERVICE.search.windows.net
AZURE_SEARCH_INDEX_NAME=recipes-index

# Authentication (provide one of these):
# Option 1: API Key (for local dev)
AZURE_SEARCH_KEY=YOUR_SEARCH_KEY
# Option 2: Use Managed Identity (omit API key in Azure Container Apps)

# Optional: Application Insights (for production monitoring)
# For local dev, you can disable this:
ENABLE_APP_INSIGHTS=false
# APPLICATIONINSIGHTS_CONNECTION_STRING=InstrumentationKey=YOUR_KEY;IngestionEndpoint=https://...

# Optional Configuration (defaults shown)
# Embedding provider: 'sentence-transformers' (local/free) or 'azure-openai' (cloud/paid)
EMBEDDING_PROVIDER=sentence-transformers
EMBEDDING_MODEL_NAME=all-MiniLM-L6-v2
EMBEDDING_DEVICE=cpu  # Use 'cuda' if you have GPU
LOG_LEVEL=INFO
BATCH_SIZE=50
ENRICHMENT_INTERVAL_SECONDS=60
ENABLE_EMBEDDING_ENRICHER=true
ENABLE_INGREDIENTS_ENRICHER=true
```

## Step 3: Prepare Your Index

Ensure your Azure Search index has documents with `needsEnrichment` field set to `true`:

```json
{
  "id": "recipe123",
  "title": "Chocolate Chip Cookies",
  "description": "Delicious cookies",
  "ingredients": ["2 cups flour", "1 cup sugar"],
  "needsEnrichment": true
}
```

## Step 4: Run the Service

### Option A: Docker (Recommended)

```bash
# Build and start
docker-compose up -d

# View logs
docker-compose logs -f

# Check status
docker-compose ps
```

### Option B: Local Python

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run service
python -m src.main
```

## Step 5: Monitor Progress

### Check Logs

You should see log entries like:

```json
{
  "level": "INFO",
  "message": "Found 50 documents needing enrichment",
  "count": 50
}
```

```json
{
  "level": "INFO",
  "message": "Enrichment cycle completed",
  "retrieved": 50,
  "enriched": 50,
  "updated": 50,
  "failed": 0
}
```

### Verify in Azure Search

Query your index to see enriched documents:

```bash
# Documents should now have:
# - needsEnrichment: false
# - embedding: [array of floats]
# - parsed_ingredients: [structured data]
# - ingredient_categories: ["vegetables", "proteins", ...]
```

### Monitor in Application Insights

1. Go to Azure Portal → Application Insights
2. View **Logs** and run:

```kusto
customMetrics
| where name in ("documents_processed", "enrichment_duration")
| order by timestamp desc
| take 100
```

## Common Operations

### Stop the Service

```bash
docker-compose down
```

### View Logs

```bash
# All logs
docker-compose logs -f

# Only errors
docker-compose logs -f | grep ERROR

# Last 100 lines
docker-compose logs --tail=100
```

### Restart Service

```bash
docker-compose restart
```

### Update Configuration

```bash
# 1. Edit .env file
nano .env

# 2. Restart service
docker-compose down
docker-compose up -d
```

### Run on Different Schedule

```env
# In .env file
ENRICHMENT_INTERVAL_SECONDS=300  # Run every 5 minutes
```

## Disable Specific Enrichers

For testing or if you don't need certain enrichments:

```env
# Disable embedding generation
ENABLE_EMBEDDING_ENRICHER=false

# Only run ingredient parsing
ENABLE_INGREDIENTS_ENRICHER=true
```

### Use GPU for Faster Embeddings

If you have a GPU available (for sentence-transformers):

```env
EMBEDDING_DEVICE=cuda
```

This will significantly speed up embedding generation for large batches.

### Use Azure OpenAI for Best Quality

Switch to Azure OpenAI for premium embeddings:

```env
EMBEDDING_PROVIDER=azure-openai
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-ada-002
EMBEDDING_DIMENSIONS=1536
```

**Note:** Requires Azure OpenAI resource and updated index schema (1536 dimensions).

See [EMBEDDING_PROVIDERS.md](./EMBEDDING_PROVIDERS.md) for full comparison.

## Testing

### Test with Sample Data

Create test documents in your index:

```json
{
  "id": "test-recipe-1",
  "title": "Pasta Carbonara",
  "description": "Classic Italian pasta",
  "ingredients": [
    "400g spaghetti",
    "200g pancetta, diced",
    "4 eggs",
    "100g parmesan cheese, grated"
  ],
  "instructions": "Cook pasta, fry pancetta, mix with eggs and cheese.",
  "needsEnrichment": true
}
```

### Verify Enrichment

After the service runs, query the document:

```bash
# Should now have enriched fields:
{
  "id": "test-recipe-1",
  "needsEnrichment": false,
  "embedding": [0.123, -0.456, ...],  # 1536 dimensions
  "parsed_ingredients": [
    {
      "original_text": "400g spaghetti",
      "quantity": "400",
      "unit": "g",
      "ingredient_name": "spaghetti",
      "normalized_name": "spaghetti"
    },
    ...
  ],
  "ingredient_categories": ["grains", "proteins", "dairy"],
  "enrichment_version": "1.0"
}
```

## Troubleshooting

### No Documents Being Processed

**Check**:
- Do documents have `needsEnrichment: true`?
- Is the index name correct in `.env`?
- Are Azure Search credentials valid?

**Debug**:
```bash
# Check logs for connection errors
docker-compose logs | grep ERROR
```

### Slow Embedding Generation

**Solution**:
- Use GPU if available: `EMBEDDING_DEVICE=cuda`
- Reduce batch size: `BATCH_SIZE=10`
- Use a smaller model: `EMBEDDING_MODEL_NAME=all-MiniLM-L6-v2` (already default)

### Service Crashes

**Check**:
```bash
# View container status
docker-compose ps

# View full logs
docker-compose logs

# Check resource usage
docker stats
```

**Solutions**:
- Reduce batch size if memory issues
- Check Azure credentials
- Verify OpenAI API key is valid

## Next Steps

1. **Monitor Performance**: Check Application Insights dashboards
2. **Optimize Configuration**: Adjust batch size and intervals
3. **Add Custom Enrichers**: See ARCHITECTURE.md
4. **Deploy to Production**: See DEPLOYMENT.md

## Quick Reference

### Useful Makefile Commands

```bash
make help              # Show all commands
make install           # Install dependencies
make dev              # Run locally
make docker-build     # Build Docker image
make docker-run       # Run Docker container
make docker-logs      # View logs
make docker-stop      # Stop container
```

### Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `AZURE_SEARCH_ENDPOINT` | Yes | - | Search service URL |
| `AZURE_SEARCH_KEY` | Yes | - | Admin API key |
| `AZURE_SEARCH_INDEX_NAME` | No | recipes-index | Index name |
| `EMBEDDING_PROVIDER` | No | sentence-transformers | sentence-transformers or azure-openai |
| `EMBEDDING_MODEL_NAME` | No | all-MiniLM-L6-v2 | Model for sentence-transformers |
| `EMBEDDING_DEVICE` | No | cpu | cpu or cuda (for sentence-transformers) |
| `AZURE_OPENAI_ENDPOINT` | No* | - | Azure OpenAI endpoint (*if using azure-openai) |
| `BATCH_SIZE` | No | 50 | Documents per batch |
| `ENRICHMENT_INTERVAL_SECONDS` | No | 60 | Seconds between runs |

## Getting Help

- **Logs**: Check `docker-compose logs -f`
- **Metrics**: View in Application Insights
- **Architecture**: Read `ARCHITECTURE.md`
- **Deployment**: See `DEPLOYMENT.md`
- **Issues**: Check GitHub issues or contact team

## Quick Health Check

```bash
# Is service running?
docker-compose ps

# Any errors?
docker-compose logs | grep ERROR | tail -20

# Recent activity?
docker-compose logs --tail=50
```

## Clean Up

To completely remove the service:

```bash
# Stop and remove containers
docker-compose down

# Remove images (optional)
docker rmi recipe-enrichment-service:latest

# Remove volumes (optional)
docker volume prune
```

---

**You're all set!** The service should now be enriching your recipe documents automatically. 🚀

