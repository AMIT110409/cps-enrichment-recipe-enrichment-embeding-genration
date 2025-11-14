# Recipe Search Enrichment Service - Architecture

## Overview

This document provides detailed architectural information about the Recipe Search Enrichment Service.

## Design Principles

### 1. Modularity
- **Pluggable Enrichers**: Each enricher is a self-contained module implementing the `BaseEnricher` interface
- **Feature Flags**: Individual enrichers can be enabled/disabled via configuration
- **No Dependencies**: Enrichers operate independently; failure in one doesn't affect others

### 2. Scalability
- **Batch Processing**: Documents processed in configurable batches
- **Async Operations**: Asynchronous processing for better concurrency
- **Stateless**: Service is stateless, can scale horizontally
- **Resource Limits**: Docker container limits prevent resource exhaustion

### 3. Reliability
- **Retry Logic**: Automatic retries with exponential backoff
- **Error Isolation**: Errors in one enricher don't stop the pipeline
- **Idempotency**: `needsEnrichment` flag prevents duplicate processing
- **Graceful Degradation**: Service continues operating despite partial failures

### 4. Observability
- **Structured Logging**: JSON logs with contextual information
- **Metrics**: Comprehensive metrics sent to Application Insights
- **Health Checks**: Docker health checks for monitoring
- **Distributed Tracing**: Ready for OpenTelemetry integration

## Component Architecture

### Core Components

#### 1. EnrichmentService (Orchestrator)
**Responsibility**: Coordinate the enrichment pipeline

**Flow**:
```
1. Retrieve documents from Azure Search (filter: needsEnrichment=true)
2. Pass documents through each enabled enricher sequentially
3. Update enriched documents back to Azure Search
4. Mark documents as enriched (needsEnrichment=false)
5. Wait for configured interval
6. Repeat
```

**Key Methods**:
- `process_pending_documents()`: Main processing loop
- `enrich_batch()`: Pipeline documents through enrichers
- `run_continuous()`: Continuous operation mode

#### 2. AzureSearchClientWrapper
**Responsibility**: Azure AI Search operations

**Features**:
- Automatic retry on failures
- Metrics tracking for all operations
- Batch document updates
- Query optimization

**Key Methods**:
- `get_documents_needing_enrichment()`: Query with filter
- `update_documents()`: Bulk update/merge

#### 3. BaseEnricher (Abstract)
**Responsibility**: Interface for all enrichers

**Contract**:
```python
async def enrich(documents: List[Dict]) -> List[Dict]:
    """Transform documents, return enriched versions"""
```

**Built-in Features**:
- Enable/disable capability
- Standardized error handling
- Metrics decorator support

### Enricher Implementations

#### EmbeddingEnricher

**Purpose**: Generate vector embeddings for semantic search

**Process**:
1. Combine recipe fields (title, description, ingredients, instructions)
2. Generate embeddings using sentence-transformers (local model)
3. Process documents in batch for efficiency
4. Add embedding vector to document
5. Track embedding model used

**Configuration**:
- Model selection (e.g., `all-MiniLM-L6-v2`)
- Dimensions (default: 384 for all-MiniLM-L6-v2)
- Device selection (cpu or cuda)
- Batch processing for speed

**Output Fields**:
- `embedding`: Vector array (384 dimensions)
- `embedding_model`: Model identifier (e.g., "all-MiniLM-L6-v2")
- `embedding_dimensions`: Number of dimensions

**Advantages of Local Model**:
- No API costs
- No network latency
- Better privacy (no data sent externally)
- Faster batch processing
- GPU acceleration available

#### IngredientsEnricher

**Purpose**: Parse and normalize ingredient data

**Process**:
1. Parse ingredient strings (quantity, unit, name, preparation)
2. Normalize ingredient names
3. Categorize into food groups
4. Extract structured data

**Output Fields**:
- `parsed_ingredients`: Array of structured ingredient objects
- `ingredient_categories`: List of categories
- `normalized_ingredients`: List of normalized names
- `ingredient_count`: Total count

**Example Output**:
```json
{
  "parsed_ingredients": [
    {
      "original_text": "2 cups flour",
      "quantity": "2",
      "unit": "cups",
      "ingredient_name": "flour",
      "normalized_name": "flour",
      "preparation": null
    }
  ],
  "ingredient_categories": ["grains"],
  "normalized_ingredients": ["flour"],
  "ingredient_count": 1
}
```

## Data Flow

### Enrichment Cycle

```
┌─────────────────────────────────────────────────────────┐
│ 1. RETRIEVE                                             │
│    Azure Search Query:                                  │
│    filter: "needsEnrichment eq true"                   │
│    top: BATCH_SIZE                                      │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│ 2. ENRICH                                               │
│    For each enabled enricher:                           │
│      - EmbeddingEnricher.enrich(documents)             │
│      - IngredientsEnricher.enrich(documents)           │
│      - ... (more enrichers)                            │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│ 3. UPDATE                                               │
│    Azure Search Merge:                                  │
│    - Add enriched fields                               │
│    - Set needsEnrichment = false                      │
│    - Set enrichment_version                            │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│ 4. WAIT                                                 │
│    Sleep for ENRICHMENT_INTERVAL_SECONDS               │
└────────────────────┬────────────────────────────────────┘
                     │
                     └──────────► (Repeat from step 1)
```

## Configuration Management

### Hierarchical Configuration

1. **Code Defaults**: Sensible defaults in `config.py`
2. **Environment Variables**: Override via `.env` file
3. **Docker Compose**: Override for containerized deployment
4. **Runtime**: Dynamic feature flags

### Configuration Categories

#### Azure Services
- Search endpoint and credentials
- Application Insights connection string
- Index name(s)

#### External APIs
- OpenAI API key and model settings
- Future: Other API integrations

#### Service Behavior
- Batch sizes
- Retry policies
- Processing intervals
- Resource limits

#### Feature Flags
- Per-enricher enable/disable
- Future: A/B testing flags

## Error Handling Strategy

### Levels of Error Handling

#### 1. Enricher Level
```python
try:
    enriched = await enricher.enrich(documents)
except Exception:
    log_error()
    track_metrics()
    # Continue with next enricher
```

#### 2. Document Level
```python
for doc in documents:
    try:
        enrich_single_document(doc)
    except Exception:
        # Keep original document, continue
```

#### 3. API Level (with Retry)
```python
@retry(stop=stop_after_attempt(3))
async def api_call():
    # Automatic retry on failure
```

#### 4. Service Level
```python
while True:
    try:
        process_batch()
    except Exception:
        log_error()
        wait_and_retry()
```

## Metrics and Monitoring

### Key Metrics

#### Performance
- **enrichment_duration**: End-to-end pipeline time
- **api_call_duration**: External API latencies
- **batch_size**: Documents per batch

#### Volume
- **documents_processed**: Total processed count
- **documents_updated**: Successfully updated count
- **documents_failed**: Failed update count

#### Errors
- **enrichment_errors**: Errors by type and enricher
- **api_failures**: Failed API calls

### Dimensions (Tags)
- `enricher_type`: Which enricher
- `status`: success/failure
- `error_type`: Exception class
- `environment`: dev/staging/prod

### Logging Standards

**Log Levels**:
- `DEBUG`: Detailed processing info
- `INFO`: Normal operations, cycle completion
- `WARNING`: Degraded performance, empty batches
- `ERROR`: Failures requiring attention

**Structured Format**:
```json
{
  "timestamp": "2025-10-24T10:30:15Z",
  "level": "INFO",
  "service": "recipe-enrichment-service",
  "logger": "enrichment_service",
  "message": "Enrichment cycle completed",
  "context": {
    "retrieved": 50,
    "enriched": 50,
    "updated": 48,
    "failed": 2
  }
}
```

## Deployment Architecture

### Container Strategy

**Multi-Stage Build**:
1. **Builder Stage**: Compile dependencies
2. **Runtime Stage**: Minimal image with only runtime needs

**Benefits**:
- Smaller image size
- Faster deployment
- Reduced attack surface

### Resource Allocation

**Default Limits** (docker-compose.yml):
- CPU: 2 cores max, 0.5 reserved
- Memory: 2GB max, 512MB reserved

**Scaling Considerations**:
- Horizontal: Multiple instances (ensure no document overlap)
- Vertical: Increase batch size and resources

### Health Checks

**Strategy**: Simple Python runtime check

**Future**: REST endpoint for detailed health status

## Extensibility

### Adding New Enrichers

**Steps**:
1. Create class inheriting `BaseEnricher`
2. Implement `async def enrich()`
3. Add configuration flag
4. Register in `EnrichmentService`
5. Update documentation

**Example Use Cases**:
- Nutritional analysis
- Allergen detection
- Cuisine classification
- Recipe complexity scoring
- Image analysis integration

### Supporting Multiple Entity Types

**Option A: Generic Service** (Recommended for similar entities)
```python
# Configuration-driven entity type
ENTITY_TYPE=recipes
ENTITY_TYPE=products

# Entity-specific enricher sets
enrichers = get_enrichers_for_entity(ENTITY_TYPE)
```

**Option B: Separate Services** (Recommended for distinct entities)
```
recipe-search-enrichment/
product-search-enrichment/
menu-search-enrichment/
```

## Security Considerations

### Secrets Management
- All secrets via environment variables
- No hardcoded credentials
- Support for Azure Key Vault (future)

### Network Security
- Container network isolation
- No exposed ports (unless needed)
- HTTPS for all Azure communication

### Container Security
- Non-root user
- Minimal base image
- Regular dependency updates
- No shell in production image

## Performance Optimization

### Current Optimizations
- Async operations for I/O
- Batch processing
- Connection pooling (Azure SDK)
- Retry with exponential backoff

### Future Optimizations
- Parallel enricher execution (where independent)
- Caching for repeated lookups
- Batch embedding API calls
- Database for enrichment state

## Testing Strategy

### Unit Tests
- Individual enricher logic
- Parsing and normalization
- Configuration validation

### Integration Tests
- Full enrichment pipeline
- Azure Search operations (mocked)
- Error handling scenarios

### End-to-End Tests
- Real Azure Search instance (dev)
- Real API calls (with test keys)
- Full cycle validation

## Future Enhancements

### Short Term
- REST API for on-demand enrichment
- Webhook notifications on completion
- Enhanced health check endpoint
- Additional enrichers (nutritional, allergen)

### Medium Term
- ML-based enrichment (cuisine classification, complexity)
- Image analysis integration
- Multi-index support
- A/B testing framework

### Long Term
- Real-time enrichment via change feed
- Graph-based recipe relationships
- Personalized enrichment
- Multi-cloud support

## References

- [Azure AI Search Documentation](https://learn.microsoft.com/en-us/azure/search/)
- [Azure Monitor Application Insights](https://learn.microsoft.com/en-us/azure/azure-monitor/app/app-insights-overview)
- [OpenAI Embeddings API](https://platform.openai.com/docs/guides/embeddings)
- [Python asyncio](https://docs.python.org/3/library/asyncio.html)

