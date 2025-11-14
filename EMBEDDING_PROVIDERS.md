# Embedding Providers Guide

This service supports multiple embedding providers, allowing you to choose based on your requirements for cost, quality, speed, and deployment constraints.

## Available Providers

### 1. Sentence-Transformers (Local) ⭐ Default

**When to use:**
- ✅ Cost-sensitive deployments (completely free)
- ✅ Privacy requirements (no data leaves your infrastructure)
- ✅ Offline/air-gapped environments
- ✅ High-volume processing (no per-request costs)
- ✅ Low-latency requirements (no network calls)

**Configuration:**
```env
EMBEDDING_PROVIDER=sentence-transformers
EMBEDDING_MODEL_NAME=all-MiniLM-L6-v2
EMBEDDING_DIMENSIONS=384
EMBEDDING_DEVICE=cpu  # or 'cuda' for GPU
```

**Characteristics:**
- **Cost**: $0 (free, only compute costs)
- **Latency**: Very fast (local processing, ~700 sentences/sec CPU, 5000+/sec GPU)
- **Quality**: Good (sufficient for most use cases)
- **Dimensions**: 384 (all-MiniLM-L6-v2), 768 (all-mpnet-base-v2)
- **Deployment**: Runs in your container

### 2. Azure OpenAI (Cloud)

**When to use:**
- ✅ Highest quality embeddings needed
- ✅ Existing Azure OpenAI investment
- ✅ Managed service preferred
- ✅ Scale without managing compute
- ✅ Latest embedding models

**Configuration:**
```env
EMBEDDING_PROVIDER=azure-openai
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-ada-002
EMBEDDING_DIMENSIONS=1536
```

**Authentication (Auto-fallback):**
```env
# Option 1: Managed Identity (recommended)
# No API key needed in Azure Container Apps

# Option 2: API Key (local dev)
AZURE_OPENAI_API_KEY=your-api-key
```

**Characteristics:**
- **Cost**: ~$0.0001 per 1K tokens (~$0.10 per 1M tokens)
- **Latency**: Network-dependent (~100-500ms per request)
- **Quality**: Excellent (state-of-the-art)
- **Dimensions**: 1536 (ada-002), 3072 (ada-003 large)
- **Deployment**: Cloud service (Azure manages infrastructure)

## Comparison Matrix

| Feature | Sentence-Transformers | Azure OpenAI |
|---------|----------------------|--------------|
| **Cost** | Free | ~$0.10 per 1M tokens |
| **Quality** | Good ⭐⭐⭐ | Excellent ⭐⭐⭐⭐⭐ |
| **Speed** | Very Fast ⚡⚡⚡ | Moderate ⚡⚡ |
| **Privacy** | Complete (local) | Data sent to Azure |
| **Scalability** | Vertical (add compute) | Horizontal (Azure handles) |
| **Maintenance** | Manage models/compute | Fully managed |
| **Offline** | Yes ✅ | No ❌ |
| **GPU Support** | Yes ✅ | N/A |

## Configuration Examples

### Scenario 1: Cost-Optimized (Local)

**Use Case:** High-volume processing, cost-sensitive

```env
EMBEDDING_PROVIDER=sentence-transformers
EMBEDDING_MODEL_NAME=all-MiniLM-L6-v2
EMBEDDING_DIMENSIONS=384
EMBEDDING_DEVICE=cpu
```

**Cost for 1M recipes:** $0 (just compute time)

### Scenario 2: Quality-Optimized (Cloud)

**Use Case:** Premium search experience, quality over cost

```env
EMBEDDING_PROVIDER=azure-openai
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-ada-002
EMBEDDING_DIMENSIONS=1536
```

**Cost for 1M recipes (200 tokens avg):** ~$20

### Scenario 3: Hybrid (Dev/Prod)

**Local Development:**
```env
EMBEDDING_PROVIDER=sentence-transformers
EMBEDDING_MODEL_NAME=all-MiniLM-L6-v2
```

**Production:**
```env
EMBEDDING_PROVIDER=azure-openai
AZURE_OPENAI_ENDPOINT=https://prod-openai.openai.azure.com
# Use Managed Identity, no API key
```

## Switching Providers

### Important Considerations

⚠️ **Embedding Dimensions Must Match Index:**
- Sentence-Transformers: 384 dims (all-MiniLM-L6-v2) or 768 (all-mpnet-base-v2)
- Azure OpenAI: 1536 dims (ada-002) or 3072 (ada-003)

⚠️ **Switching Requires Re-indexing:**
If you switch providers with different dimensions, you must:
1. Update Azure Search index schema
2. Re-enrich all documents

### Migration Process

**From Sentence-Transformers to Azure OpenAI:**

```bash
# 1. Update index schema to 1536 dimensions
# (via Azure Portal or API)

# 2. Mark all documents for re-enrichment
# (via Azure Search API or script)

# 3. Update configuration
az containerapp update \
  --name recipe-enrichment-service \
  --resource-group <rg> \
  --set-env-vars \
    EMBEDDING_PROVIDER=azure-openai \
    AZURE_OPENAI_ENDPOINT=https://... \
    EMBEDDING_DIMENSIONS=1536

# 4. Service will re-enrich all documents
```

**From Azure OpenAI to Sentence-Transformers:**

```bash
# 1. Update index schema to 384 dimensions

# 2. Mark all documents for re-enrichment

# 3. Update configuration
az containerapp update \
  --name recipe-enrichment-service \
  --resource-group <rg> \
  --set-env-vars \
    EMBEDDING_PROVIDER=sentence-transformers \
    EMBEDDING_DIMENSIONS=384 \
    AZURE_OPENAI_ENDPOINT=
```

## Azure OpenAI Setup

### Prerequisites

1. **Azure OpenAI Resource**
```bash
az cognitiveservices account create \
  --name <openai-resource-name> \
  --resource-group <rg> \
  --kind OpenAI \
  --sku S0 \
  --location eastus
```

2. **Deploy Embedding Model**
```bash
az cognitiveservices account deployment create \
  --name <openai-resource-name> \
  --resource-group <rg> \
  --deployment-name text-embedding-ada-002 \
  --model-name text-embedding-ada-002 \
  --model-version "2" \
  --model-format OpenAI \
  --sku-name "Standard" \
  --sku-capacity 1
```

3. **Get Endpoint**
```bash
az cognitiveservices account show \
  --name <openai-resource-name> \
  --resource-group <rg> \
  --query properties.endpoint \
  --output tsv
```

### Authentication with Managed Identity

**Grant Access:**
```bash
# Get Container App Managed Identity
PRINCIPAL_ID=$(az containerapp identity show \
  --name recipe-enrichment-service \
  --resource-group <rg> \
  --query principalId \
  --output tsv)

# Get OpenAI Resource ID
OPENAI_RESOURCE_ID=$(az cognitiveservices account show \
  --name <openai-resource-name> \
  --resource-group <rg> \
  --query id \
  --output tsv)

# Assign role
az role assignment create \
  --assignee $PRINCIPAL_ID \
  --role "Cognitive Services OpenAI User" \
  --scope $OPENAI_RESOURCE_ID
```

## Performance Benchmarks

### Sentence-Transformers (all-MiniLM-L6-v2)

**CPU (4 cores):**
- Single document: ~1.5ms
- Batch of 50: ~70ms (700 docs/sec)
- Memory: ~200MB model + processing

**GPU (T4):**
- Single document: ~0.3ms
- Batch of 50: ~10ms (5000 docs/sec)
- Memory: ~1GB GPU + model

### Azure OpenAI (ada-002)

**Standard Deployment (1K TPM):**
- Single document: ~200ms (includes network)
- Batch of 50: ~300ms (165 docs/sec)
- Rate limits apply

**High-Performance (10K TPM):**
- Batch of 50: ~300ms (165 docs/sec per connection)
- Parallel connections: ~1650 docs/sec

## Cost Analysis

### Example: 100K Recipes, 200 tokens each

**Sentence-Transformers:**
- One-time: $0
- Ongoing: $0
- Infrastructure: Standard compute costs

**Azure OpenAI (ada-002):**
- One-time enrichment: 100K × 200 tokens = 20M tokens
- Cost: 20M × $0.0001/1K = $2.00
- Re-enrichment: $2.00 each time
- Monthly (if re-enriching): $0 (unless data changes)

### Break-Even Analysis

For 100K recipes:
- **Sentence-Transformers**: Always $0
- **Azure OpenAI**: $2 per full enrichment

If you re-enrich frequently or have millions of recipes, local embeddings provide significant cost savings.

## Recommendations

### Choose Sentence-Transformers if:
- ✅ Budget-constrained
- ✅ High volume (>1M documents)
- ✅ Privacy-sensitive data
- ✅ Need offline capability
- ✅ Have GPU available
- ✅ Can manage infrastructure

### Choose Azure OpenAI if:
- ✅ Quality is paramount
- ✅ Moderate volume (<1M documents)
- ✅ Want managed service
- ✅ Have Azure OpenAI investment
- ✅ Need latest embedding models
- ✅ Scale without managing compute

### Hybrid Approach:
- **Development**: Sentence-Transformers (fast iteration, no costs)
- **Production**: Azure OpenAI (best quality)
- **Bulk Processing**: Sentence-Transformers (cost effective)
- **Real-time Queries**: Azure OpenAI (always available)

## Monitoring

### Metrics Tracked

Both providers track:
- `embeddings_generated`: Count of documents enriched
- `api_call_duration`: Time per batch
- `enrichment_errors`: Failed operations

**View metrics in Application Insights:**
```kusto
customMetrics
| where name == "embeddings_generated"
| extend provider = tostring(customDimensions.enricher)
| summarize count=sum(value) by provider, bin(timestamp, 1h)
```

## Troubleshooting

### Sentence-Transformers Issues

**Issue: Out of memory**
```env
BATCH_SIZE=10  # Reduce batch size
EMBEDDING_MODEL_NAME=all-MiniLM-L6-v2  # Use smaller model
```

**Issue: Slow on CPU**
```env
EMBEDDING_DEVICE=cuda  # Use GPU
# Or reduce model size
```

### Azure OpenAI Issues

**Issue: Rate limiting**
```bash
# Increase TPM quota in Azure Portal
# Or reduce batch size
BATCH_SIZE=10
```

**Issue: Authentication failed**
```bash
# Verify Managed Identity has role
az role assignment list \
  --assignee <principal-id> \
  --scope <openai-resource-id>
```

**Issue: Deployment not found**
```bash
# Verify deployment name
az cognitiveservices account deployment list \
  --name <openai-resource-name> \
  --resource-group <rg>
```

## Additional Resources

- [Sentence-Transformers Models](https://www.sbert.net/docs/pretrained_models.html)
- [Azure OpenAI Embeddings](https://learn.microsoft.com/en-us/azure/ai-services/openai/concepts/understand-embeddings)
- [MODELS.md](./MODELS.md) - Detailed local model comparison
- [Azure OpenAI Pricing](https://azure.microsoft.com/en-us/pricing/details/cognitive-services/openai-service/)

