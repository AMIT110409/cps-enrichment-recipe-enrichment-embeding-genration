# Docker Container for Batch Enrichment Script

This guide explains how to build, push, and run the batch enrichment script as a Docker container.

## Building the Docker Image

### Build locally:
```bash
docker build -f Dockerfile.batch -t recipe-batch-enrichment:latest .
```

### Build with custom tag:
```bash
docker build -f Dockerfile.batch -t your-dockerhub-username/recipe-batch-enrichment:v1.0.0 .
```

## Pushing to Docker Hub

### 1. Login to Docker Hub:
```bash
docker login
```

### 2. Tag the image:
```bash
docker tag recipe-batch-enrichment:latest your-dockerhub-username/recipe-batch-enrichment:v1.0.0
```

### 3. Push to Docker Hub:
```bash
docker push your-dockerhub-username/recipe-batch-enrichment:v1.0.0
```

Or push the latest tag:
```bash
docker push your-dockerhub-username/recipe-batch-enrichment:latest
```

## Running the Container

### Using Docker Compose (Recommended):

1. Create a `.env` file with your Azure credentials:
```env
AZURE_SEARCH_ENDPOINT=https://your-service.search.windows.net
AZURE_SEARCH_KEY=your-search-key
AZURE_SEARCH_INDEX_NAME=recipes-search-index
EMBEDDING_PROVIDER=sentence-transformers
EMBEDDING_MODEL_NAME=all-MiniLM-L6-v2
EMBEDDING_DEVICE=cpu
```

2. Run with default settings (processes all recipes):
```bash
docker-compose -f docker-compose.batch.yml run --rm batch-enrichment
```

3. Run with custom options:
```bash
# Process only 50 recipes
docker-compose -f docker-compose.batch.yml run --rm batch-enrichment --top 50

# Process recipes that need enrichment
docker-compose -f docker-compose.batch.yml run --rm batch-enrichment --filter "needsEnrichment eq true"

# Custom batch sizes
docker-compose -f docker-compose.batch.yml run --rm batch-enrichment \
  --top 100 \
  --batch-size 50 \
  --fetch-size 500 \
  --upload-size 500
```

### Using Docker directly:

```bash
# Run with environment variables
docker run --rm \
  -e AZURE_SEARCH_ENDPOINT="https://your-service.search.windows.net" \
  -e AZURE_SEARCH_KEY="your-key" \
  -e AZURE_SEARCH_INDEX_NAME="recipes-search-index" \
  your-dockerhub-username/recipe-batch-enrichment:latest \
  --top 50

# Run with .env file
docker run --rm \
  --env-file .env \
  your-dockerhub-username/recipe-batch-enrichment:latest \
  --top 100
```

## Using from Docker Hub

Once pushed, others can use it:

```bash
docker pull your-dockerhub-username/recipe-batch-enrichment:latest

docker run --rm \
  -e AZURE_SEARCH_ENDPOINT="https://your-service.search.windows.net" \
  -e AZURE_SEARCH_KEY="your-key" \
  -e AZURE_SEARCH_INDEX_NAME="recipes-search-index" \
  your-dockerhub-username/recipe-batch-enrichment:latest \
  --top 50
```

## Running as a Scheduled Job

### Using cron (Linux/Mac):
```bash
# Edit crontab
crontab -e

# Run every day at 2 AM
0 2 * * * docker run --rm --env-file /path/to/.env your-dockerhub-username/recipe-batch-enrichment:latest --filter "needsEnrichment eq true"
```

### Using Kubernetes CronJob:
```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: recipe-batch-enrichment
spec:
  schedule: "0 2 * * *"  # Daily at 2 AM
  jobTemplate:
    spec:
      template:
        spec:
          containers:
          - name: batch-enrichment
            image: your-dockerhub-username/recipe-batch-enrichment:latest
            env:
            - name: AZURE_SEARCH_ENDPOINT
              valueFrom:
                secretKeyRef:
                  name: azure-secrets
                  key: search-endpoint
            - name: AZURE_SEARCH_KEY
              valueFrom:
                secretKeyRef:
                  name: azure-secrets
                  key: search-key
            - name: AZURE_SEARCH_INDEX_NAME
              value: "recipes-search-index"
            args: ["--filter", "needsEnrichment eq true"]
          restartPolicy: OnFailure
```

### Using Azure Container Instances:
```bash
az container create \
  --resource-group myResourceGroup \
  --name batch-enrichment \
  --image your-dockerhub-username/recipe-batch-enrichment:latest \
  --environment-variables \
    AZURE_SEARCH_ENDPOINT="https://your-service.search.windows.net" \
    AZURE_SEARCH_INDEX_NAME="recipes-search-index" \
  --secure-environment-variables \
    AZURE_SEARCH_KEY="your-key" \
  --command-line "python batch_enrich_azure_recipes.py --top 100"
```

## Environment Variables

Required:
- `AZURE_SEARCH_ENDPOINT` - Your Azure Search endpoint
- `AZURE_SEARCH_KEY` - Your Azure Search API key (or use Managed Identity)
- `AZURE_SEARCH_INDEX_NAME` - Index name (default: recipes-search-index)

Optional:
- `EMBEDDING_PROVIDER` - Provider: `sentence-transformers` or `azure-openai` (default: sentence-transformers)
- `EMBEDDING_MODEL_NAME` - Model name (default: all-MiniLM-L6-v2)
- `EMBEDDING_DIMENSIONS` - Embedding dimensions (default: 384)
- `EMBEDDING_DEVICE` - Device: `cpu` or `cuda` (default: cpu)
- `ENABLE_EMBEDDING_ENRICHER` - Enable embedding enrichment (default: true)
- `ENABLE_EQUIPMENT_ENRICHER` - Enable equipment enrichment (default: true)
- `LOG_LEVEL` - Logging level (default: INFO)

## Command Line Options

- `--top N` - Process only first N recipes
- `--filter FILTER` - OData filter expression (e.g., "needsEnrichment eq true")
- `--batch-size N` - Number of recipes to process at once (default: 100)
- `--fetch-size N` - Number of recipes to fetch per batch (default: 1000)
- `--upload-size N` - Number of recipes to upload per batch (default: 1000)
- `--help` - Show help message

## Troubleshooting

### Check logs:
```bash
docker logs recipe-batch-enrichment
```

### Run interactively for debugging:
```bash
docker run -it --rm \
  --env-file .env \
  your-dockerhub-username/recipe-batch-enrichment:latest \
  --top 10
```

### Check image size:
```bash
docker images recipe-batch-enrichment
```

## Image Optimization

The Dockerfile uses multi-stage builds to minimize image size. The final image includes:
- Python 3.11 slim base
- Required Python packages
- Application code
- Non-root user for security

Expected image size: ~1.5-2GB (includes sentence-transformers models)

