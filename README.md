# Recipe Search Enrichment Service

A containerized Python service for enriching Azure AI Search recipe indexes with embeddings, ingredient parsing, and other modular enrichment capabilities.

## 🏗️ Architecture

This service is designed with modularity and extensibility in mind:

```
┌─────────────────────────────────────────────────────────┐
│                  Azure AI Search Index                   │
│                  (needsEnrichment=true)                 │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────┐
│              Enrichment Service Orchestrator             │
│  ┌─────────────────────────────────────────────────┐   │
│  │  Search Client → Retrieve Documents (batched)   │   │
│  └─────────────────────────────────────────────────┘   │
│                       │                                  │
│                       ▼                                  │
│  ┌─────────────────────────────────────────────────┐   │
│  │  Modular Enrichment Pipeline                    │   │
│  │  ┌────────────────────────────────────────┐    │   │
│  │  │  1. Embedding Enricher (OpenAI)       │    │   │
│  │  │     - Generate vector embeddings       │    │   │
│  │  │     - Support for multiple models      │    │   │
│  │  └────────────────────────────────────────┘    │   │
│  │  ┌────────────────────────────────────────┐    │   │
│  │  │  2. Ingredients Enricher               │    │   │
│  │  │     - Parse ingredient strings         │    │   │
│  │  │     - Normalize ingredient names       │    │   │
│  │  │     - Categorize food groups           │    │   │
│  │  └────────────────────────────────────────┘    │   │
│  │  ┌────────────────────────────────────────┐    │   │
│  │  │  3. [Future] Nutritional Enricher      │    │   │
│  │  │  4. [Future] Custom Enrichers...       │    │   │
│  │  └────────────────────────────────────────┘    │   │
│  └─────────────────────────────────────────────────┘   │
│                       │                                  │
│                       ▼                                  │
│  ┌─────────────────────────────────────────────────┐   │
│  │  Update Documents (needsEnrichment=false)      │   │
│  └─────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────┐
│           Azure Application Insights                     │
│           (Metrics, Logs, Telemetry)                    │
└─────────────────────────────────────────────────────────┘
```

## 📁 Project Structure

```
CPS.recipe-search-enrichment/
├── src/
│   ├── __init__.py
│   ├── main.py                    # Entry point
│   ├── config.py                  # Configuration management (Pydantic)
│   ├── logging_config.py          # Structured JSON logging
│   ├── metrics.py                 # Azure App Insights integration
│   ├── azure_search_client.py     # Azure Search operations
│   ├── enrichment_service.py      # Main orchestrator
│   └── enrichers/                 # Modular enrichment modules
│       ├── __init__.py
│       ├── base.py                # Base enricher class
│       ├── embedding_enricher.py  # OpenAI embeddings
│       └── ingredients_enricher.py # Ingredient parsing
├── requirements.txt               # Python dependencies
├── Dockerfile                     # Multi-stage Docker build
├── docker-compose.yml             # Docker Compose configuration
├── config.example.env             # Environment variables template
├── .dockerignore
├── .gitignore
├── README.md
├── QUICKSTART.md              # 5-minute setup guide
├── LOCAL_DEVELOPMENT.md       # Local dev without App Insights
├── AZURE_AUTHENTICATION.md    # Managed Identity & auth guide
├── EMBEDDING_PROVIDERS.md     # Compare embedding providers
├── ENRICHER_ARCHITECTURE.md   # Plugin architecture & interfaces
├── MODELS.md                  # Sentence-transformers models
├── ARCHITECTURE.md            # Detailed architecture
└── DEPLOYMENT.md              # Deployment options
```

## 🚀 Features

### Core Capabilities

- **Modular Enrichment Pipeline**: Easily add/remove enrichment modules
- **Batch Processing**: Configurable batch sizes for efficient processing
- **Retry Logic**: Automatic retries with exponential backoff
- **Structured Logging**: JSON-formatted logs for easy parsing
- **Metrics & Telemetry**: Integrated Azure Application Insights
- **Health Checks**: Built-in health check endpoints
- **Graceful Shutdown**: Proper signal handling and cleanup

### Current Enrichers

#### 1. Embedding Enricher (Pluggable)
**Two providers available:**

**A. Sentence-Transformers (Local)** - Default ⭐
- Free, runs locally in your container
- Fast: ~700 sentences/sec (CPU), 5000+/sec (GPU)
- Model: `all-MiniLM-L6-v2` (384 dimensions)
- No API calls, complete privacy
- GPU support: set `EMBEDDING_DEVICE=cuda`

**B. Azure OpenAI (Cloud)** - Premium
- Best quality embeddings (ada-002)
- Managed service, no model hosting needed
- 1536 dimensions
- Cost: ~$0.10 per 1M tokens
- Supports Managed Identity authentication

**Switch providers via config:**
```env
EMBEDDING_PROVIDER=sentence-transformers  # or 'azure-openai'
```

See [EMBEDDING_PROVIDERS.md](./EMBEDDING_PROVIDERS.md) for detailed comparison

#### 2. Ingredients Enricher
- Parses ingredient strings into structured data
- Extracts quantity, unit, ingredient name, and preparation
- Normalizes ingredient names for consistency
- Categorizes ingredients into food groups

#### 3. Equipment Enricher
- Extracts kitchen equipment and utensils from recipe instructions
- Recognizes 70+ types of equipment (pans, ovens, mixers, utensils, etc.)
- Automatically categorizes equipment by type:
  - `cookware`, `bakeware`, `utensils`, `appliances`
  - `measuring_tools`, `cutting_tools`, `specialty_tools`
- Handles plurals and compound names intelligently
- Outputs: `equipment[]`, `equipment_count`, `equipment_categories{}`

**Example output:**
```json
{
  "equipment": ["oven", "mixing bowl", "whisk", "baking sheet"],
  "equipment_count": 4,
  "equipment_categories": {
    "appliances": ["oven"],
    "bakeware": ["baking sheet"],
    "utensils": ["whisk"],
    "other": ["mixing bowl"]
  }
}
```

### Future Enrichers (Examples)

- **Nutritional Enricher**: Calculate nutritional information
- **Allergen Detection**: Identify common allergens
- **Cuisine Classification**: ML-based cuisine type prediction
- **Recipe Similarity**: Generate similarity scores
- **Image Analysis**: Extract info from recipe images

## 🔧 Configuration

### Environment Variables

Copy `config.example.env` to `.env` and configure:

```bash
# Azure AI Search Configuration
AZURE_SEARCH_ENDPOINT=https://your-search-service.search.windows.net
AZURE_SEARCH_INDEX_NAME=recipes-index

# Authentication (Auto-fallback: Managed Identity → API Key)
AZURE_SEARCH_KEY=your-search-key  # Optional if using Managed Identity

# Azure App Insights Configuration (Optional)
# Set ENABLE_APP_INSIGHTS=false to disable telemetry
APPLICATIONINSIGHTS_CONNECTION_STRING=InstrumentationKey=xxx;IngestionEndpoint=https://...
ENABLE_APP_INSIGHTS=true

# Embedding Configuration
EMBEDDING_PROVIDER=sentence-transformers  # or 'azure-openai'

# For sentence-transformers (local, free)
EMBEDDING_MODEL_NAME=all-MiniLM-L6-v2
EMBEDDING_DIMENSIONS=384
EMBEDDING_DEVICE=cpu

# For Azure OpenAI (cloud, paid - uncomment if using)
# AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com
# AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-ada-002

# Service Configuration
LOG_LEVEL=INFO
BATCH_SIZE=50
MAX_RETRIES=3
ENRICHMENT_INTERVAL_SECONDS=60

# Feature Flags - Enable/Disable specific enrichers
ENABLE_EMBEDDING_ENRICHER=true
ENABLE_INGREDIENTS_ENRICHER=true
ENABLE_NUTRITIONAL_ENRICHER=false

# Environment
ENVIRONMENT=development
```

## 🐳 Docker Deployment

### Build and Run with Docker Compose

```bash
# Build the image
docker-compose build

# Run the service
docker-compose up -d

# View logs
docker-compose logs -f

# Stop the service
docker-compose down
```

### Build Docker Image Manually

```bash
# Build
docker build -t recipe-enrichment-service:latest .

# Run
docker run -d \
  --name recipe-enrichment \
  --env-file .env \
  recipe-enrichment-service:latest
```

## 💻 Local Development

### Prerequisites

- Python 3.11+
- Azure AI Search instance
- (Optional) Azure Application Insights for monitoring

### Setup

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy and configure environment
cp config.example.env .env
# Edit .env with your credentials

# Run the service
python -m src.main
```

## 📊 Monitoring & Metrics

The service sends the following metrics to Azure Application Insights:

### Performance Metrics
- **enrichment_duration**: Time taken for enrichment operations
- **api_call_duration**: External API call latencies
- **documents_processed**: Count of processed documents

### Error Metrics
- **enrichment_errors**: Error counts by type and enricher
- Error logs with full context

### Custom Dimensions
- `enricher_type`: Which enricher generated the metric
- `status`: success/failure
- `error_type`: Type of exception
- `operation`: Specific operation name

## 🔌 Adding New Enrichers

The service uses a **plugin-based architecture** with abstract base classes and factory patterns. See [ENRICHER_ARCHITECTURE.md](./ENRICHER_ARCHITECTURE.md) for details.

### Adding an Embedding Provider

```python
# 1. Create enricher inheriting from BaseEmbeddingEnricher
from src.enrichers.base_embedding_enricher import BaseEmbeddingEnricher

class MyProviderEnricher(BaseEmbeddingEnricher):
    def get_provider_name(self) -> str:
        return "my-provider"
    
    def get_model_name(self) -> str:
        return "model-v1"
    
    def _prepare_text_for_embedding(self, document):
        return f"{document['title']} {document['description']}"
    
    def _generate_embeddings(self, texts):
        # Your embedding logic
        return [[0.1, 0.2, ...] for text in texts]

# 2. Register in EmbeddingEnricherFactory
# 3. Add configuration in config.py
# 4. Update supported_providers list
```

See full guide in [ENRICHER_ARCHITECTURE.md](./ENRICHER_ARCHITECTURE.md#adding-a-new-embedding-provider)

### Adding Other Enrichers

```python
from src.enrichers.base import BaseEnricher

class MyCustomEnricher(BaseEnricher):
    async def enrich(self, documents):
        # Your enrichment logic
        return documents

# Add to enrichment_service.py enrichers list
```

## 🔄 Azure Search Index Schema Requirements

Your Azure AI Search index should include:

### Required Fields
- `id` (Edm.String, key): Document identifier
- `needsEnrichment` (Edm.Boolean): Flag for pending enrichment

### Recommended Fields for Recipe Index
- `title` (Edm.String): Recipe title
- `description` (Edm.String): Recipe description
- `ingredients` (Collection(Edm.String)): List of ingredients
- `instructions` (Edm.String): Cooking instructions
- `embedding` (Collection(Edm.Single), dimensions: 384): Vector embedding field
- `parsed_ingredients` (Edm.ComplexType): Structured ingredient data
- `ingredient_categories` (Collection(Edm.String)): Food categories
- `enrichment_version` (Edm.String): Track enrichment version

**Note**: If using a different embedding model, adjust the `dimensions` parameter accordingly (e.g., 768 for all-mpnet-base-v2).

## 🌐 Extending to Other Entities

The service is designed for recipes but can be extended to other entities:

### Option 1: Generic Service (Recommended)
Modify the service to accept entity type as configuration:
- Add `ENTITY_TYPE` environment variable
- Create entity-specific enricher sets
- Use different enricher pipelines based on entity type

### Option 2: Separate Services
Create similar services for different entities:
- `CPS.product-search-enrichment`
- `CPS.menu-search-enrichment`
- Each service can have entity-specific enrichers
- Shared base classes and utilities

## 🧪 Testing

```bash
# Run tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test
pytest tests/test_enrichers.py
```

## 📝 Logging

Logs are JSON-formatted and include:
- Timestamp
- Log level
- Service name
- Environment
- Custom context (document IDs, enricher names, etc.)

Example log entry:
```json
{
  "asctime": "2025-10-24 10:30:15",
  "level": "INFO",
  "logger": "recipe_enrichment.enrichment_service",
  "message": "Enrichment cycle completed",
  "service": "recipe-enrichment-service",
  "environment": "production",
  "retrieved": 50,
  "enriched": 50,
  "updated": 48,
  "failed": 2
}
```

## 🔒 Security Best Practices

- ✅ Non-root user in Docker container
- ✅ Multi-stage Docker build (minimal attack surface)
- ✅ Secrets via environment variables (not hardcoded)
- ✅ Resource limits in docker-compose
- ✅ Health checks for monitoring
- ✅ Structured logging (no sensitive data in logs)

## 🚨 Error Handling

The service implements comprehensive error handling:
- Retry logic with exponential backoff
- Graceful degradation (continues on single enricher failure)
- Error metrics and logging
- Health checks for monitoring

## 📚 Dependencies

Key libraries:
- `azure-search-documents`: Azure AI Search integration
- `azure-monitor-opentelemetry`: Application Insights
- `sentence-transformers`: Local embedding model generation
- `torch`: ML framework for sentence-transformers
- `pydantic`: Configuration validation
- `tenacity`: Retry logic
- `structlog`: Structured logging

## 🤝 Contributing

When adding new features:
1. Follow the modular architecture
2. Add appropriate logging and metrics
3. Include error handling and retries
4. Update configuration and documentation
5. Add tests for new functionality

## 📄 License

[Your License Here]

## 👥 Contact

[Your Contact Information]

---

**Note**: This service is designed to run continuously and process documents at regular intervals. The `needsEnrichment` flag ensures idempotent processing and prevents re-enrichment of already processed documents.

