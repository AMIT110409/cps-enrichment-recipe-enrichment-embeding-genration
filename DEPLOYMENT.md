# Deployment Guide

This guide covers deploying the Recipe Search Enrichment Service to various environments.

## Prerequisites

- Docker installed
- Azure AI Search service configured
- Azure Application Insights resource
- Access to container registry (for production)

## Environment Setup

### 1. Azure Resources Required

#### Azure AI Search
```bash
# Create search service (if not exists)
az search service create \
  --name <search-service-name> \
  --resource-group <resource-group> \
  --sku basic \
  --location <location>

# Get admin key
az search admin-key show \
  --service-name <search-service-name> \
  --resource-group <resource-group>
```

#### Application Insights
```bash
# Create App Insights (if not exists)
az monitor app-insights component create \
  --app <app-insights-name> \
  --location <location> \
  --resource-group <resource-group>

# Get connection string
az monitor app-insights component show \
  --app <app-insights-name> \
  --resource-group <resource-group> \
  --query connectionString
```

### 2. Index Schema

Ensure your Azure Search index includes these fields:

```json
{
  "name": "recipes-index",
  "fields": [
    {
      "name": "id",
      "type": "Edm.String",
      "key": true,
      "searchable": false
    },
    {
      "name": "needsEnrichment",
      "type": "Edm.Boolean",
      "filterable": true,
      "searchable": false
    },
    {
      "name": "title",
      "type": "Edm.String",
      "searchable": true
    },
    {
      "name": "description",
      "type": "Edm.String",
      "searchable": true
    },
    {
      "name": "ingredients",
      "type": "Collection(Edm.String)",
      "searchable": true
    },
    {
      "name": "instructions",
      "type": "Edm.String",
      "searchable": true
    },
    {
      "name": "embedding",
      "type": "Collection(Edm.Single)",
      "dimensions": 384,
      "vectorSearchProfile": "default"
    },
    {
      "name": "parsed_ingredients",
      "type": "Edm.ComplexType",
      "fields": [
        {"name": "original_text", "type": "Edm.String"},
        {"name": "quantity", "type": "Edm.String"},
        {"name": "unit", "type": "Edm.String"},
        {"name": "ingredient_name", "type": "Edm.String"},
        {"name": "normalized_name", "type": "Edm.String"},
        {"name": "preparation", "type": "Edm.String"}
      ]
    },
    {
      "name": "ingredient_categories",
      "type": "Collection(Edm.String)",
      "filterable": true
    },
    {
      "name": "normalized_ingredients",
      "type": "Collection(Edm.String)",
      "searchable": true
    },
    {
      "name": "enrichment_version",
      "type": "Edm.String",
      "filterable": true
    }
  ]
}
```

## Deployment Options

### Option 1: Local Development

```bash
# Clone repository
git clone <repository-url>
cd CPS.recipe-search-enrichment

# Setup virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp config.example.env .env
# Edit .env with your credentials

# Run service
python -m src.main
```

### Option 2: Docker (Local)

```bash
# Configure environment
cp config.example.env .env
# Edit .env with your credentials

# Build and run
docker-compose up -d

# View logs
docker-compose logs -f

# Stop service
docker-compose down
```

### Option 3: Azure Container Instances

```bash
# Build image
docker build -t recipe-enrichment:latest .

# Tag for Azure Container Registry
docker tag recipe-enrichment:latest <your-acr>.azurecr.io/recipe-enrichment:latest

# Push to ACR
az acr login --name <your-acr>
docker push <your-acr>.azurecr.io/recipe-enrichment:latest

# Create container instance
az container create \
  --resource-group <resource-group> \
  --name recipe-enrichment-service \
  --image <your-acr>.azurecr.io/recipe-enrichment:latest \
  --registry-login-server <your-acr>.azurecr.io \
  --registry-username <username> \
  --registry-password <password> \
  --environment-variables \
    AZURE_SEARCH_ENDPOINT="<endpoint>" \
    AZURE_SEARCH_KEY="<key>" \
    AZURE_SEARCH_INDEX_NAME="recipes-index" \
    APPLICATIONINSIGHTS_CONNECTION_STRING="<connection-string>" \
    OPENAI_API_KEY="<api-key>" \
    ENVIRONMENT="production" \
  --cpu 2 \
  --memory 2 \
  --restart-policy Always
```

### Option 4: Azure Kubernetes Service (AKS)

#### Create Kubernetes Resources

**deployment.yaml**:
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: recipe-enrichment
  namespace: default
spec:
  replicas: 2
  selector:
    matchLabels:
      app: recipe-enrichment
  template:
    metadata:
      labels:
        app: recipe-enrichment
    spec:
      containers:
      - name: recipe-enrichment
        image: <your-acr>.azurecr.io/recipe-enrichment:latest
        resources:
          requests:
            memory: "512Mi"
            cpu: "500m"
          limits:
            memory: "2Gi"
            cpu: "2000m"
        env:
        - name: AZURE_SEARCH_ENDPOINT
          valueFrom:
            secretKeyRef:
              name: enrichment-secrets
              key: search-endpoint
        - name: AZURE_SEARCH_KEY
          valueFrom:
            secretKeyRef:
              name: enrichment-secrets
              key: search-key
        - name: AZURE_SEARCH_INDEX_NAME
          value: "recipes-index"
        - name: APPLICATIONINSIGHTS_CONNECTION_STRING
          valueFrom:
            secretKeyRef:
              name: enrichment-secrets
              key: appinsights-connection
        - name: OPENAI_API_KEY
          valueFrom:
            secretKeyRef:
              name: enrichment-secrets
              key: openai-key
        - name: ENVIRONMENT
          value: "production"
        - name: BATCH_SIZE
          value: "50"
        - name: ENRICHMENT_INTERVAL_SECONDS
          value: "60"
```

**secret.yaml**:
```yaml
apiVersion: v1
kind: Secret
metadata:
  name: enrichment-secrets
type: Opaque
stringData:
  search-endpoint: "<endpoint>"
  search-key: "<key>"
  appinsights-connection: "<connection-string>"
  openai-key: "<api-key>"
```

**Deploy**:
```bash
# Create secrets
kubectl apply -f secret.yaml

# Deploy application
kubectl apply -f deployment.yaml

# Check status
kubectl get pods -l app=recipe-enrichment
kubectl logs -f deployment/recipe-enrichment
```

### Option 5: Azure App Service (Container)

```bash
# Create App Service Plan
az appservice plan create \
  --name recipe-enrichment-plan \
  --resource-group <resource-group> \
  --is-linux \
  --sku P1V2

# Create Web App
az webapp create \
  --resource-group <resource-group> \
  --plan recipe-enrichment-plan \
  --name recipe-enrichment-app \
  --deployment-container-image-name <your-acr>.azurecr.io/recipe-enrichment:latest

# Configure container registry credentials
az webapp config container set \
  --name recipe-enrichment-app \
  --resource-group <resource-group> \
  --docker-custom-image-name <your-acr>.azurecr.io/recipe-enrichment:latest \
  --docker-registry-server-url https://<your-acr>.azurecr.io \
  --docker-registry-server-user <username> \
  --docker-registry-server-password <password>

# Set environment variables
az webapp config appsettings set \
  --resource-group <resource-group> \
  --name recipe-enrichment-app \
  --settings \
    AZURE_SEARCH_ENDPOINT="<endpoint>" \
    AZURE_SEARCH_KEY="<key>" \
    AZURE_SEARCH_INDEX_NAME="recipes-index" \
    APPLICATIONINSIGHTS_CONNECTION_STRING="<connection-string>" \
    OPENAI_API_KEY="<api-key>" \
    ENVIRONMENT="production"
```

## Configuration Management

### Environment-Specific Configuration

#### Development
```env
LOG_LEVEL=DEBUG
BATCH_SIZE=10
ENRICHMENT_INTERVAL_SECONDS=30
ENABLE_EMBEDDING_ENRICHER=false  # Save API costs
```

#### Staging
```env
LOG_LEVEL=INFO
BATCH_SIZE=50
ENRICHMENT_INTERVAL_SECONDS=60
ENABLE_EMBEDDING_ENRICHER=true
```

#### Production
```env
LOG_LEVEL=INFO
BATCH_SIZE=100
ENRICHMENT_INTERVAL_SECONDS=60
ENABLE_EMBEDDING_ENRICHER=true
ENABLE_INGREDIENTS_ENRICHER=true
```

## Monitoring

### Application Insights Queries

**Active Documents Needing Enrichment**:
```kusto
customMetrics
| where name == "documents_processed"
| summarize sum(value) by bin(timestamp, 1h)
```

**Enrichment Duration**:
```kusto
customMetrics
| where name == "enrichment_duration"
| summarize avg(value), percentile(value, 95) by enricher_type
```

**Error Rate**:
```kusto
customMetrics
| where name == "enrichment_errors"
| summarize count() by enricher_type, error_type, bin(timestamp, 1h)
```

### Alerts

**High Error Rate**:
```bash
az monitor metrics alert create \
  --name enrichment-high-errors \
  --resource-group <resource-group> \
  --scopes <app-insights-resource-id> \
  --condition "count customMetrics where name == 'enrichment_errors' > 10" \
  --window-size 5m \
  --evaluation-frequency 1m
```

## Scaling

### Horizontal Scaling

**Considerations**:
- Ensure documents aren't processed by multiple instances simultaneously
- Use distributed locking or partition-based processing
- Monitor batch overlap

**Implementation Options**:
1. **Shard by document ID**: Each instance handles specific ID ranges
2. **Leader election**: Only one instance processes at a time
3. **Message queue**: Use Azure Service Bus for work distribution

### Vertical Scaling

Increase resources for single instance:
```yaml
resources:
  limits:
    memory: "4Gi"
    cpu: "4000m"
```

Adjust batch size:
```env
BATCH_SIZE=200
```

## Troubleshooting

### Common Issues

#### High Memory Usage
- Reduce `BATCH_SIZE`
- Check for memory leaks in custom enrichers
- Monitor embedding vector sizes

#### Slow Processing
- Increase `BATCH_SIZE`
- Enable parallel enrichment (if enrichers are independent)
- Check external API latency

#### Failed Document Updates
- Verify Azure Search permissions
- Check document schema compatibility
- Review error logs for specific failures

### Debug Mode

Enable verbose logging:
```env
LOG_LEVEL=DEBUG
```

Check logs:
```bash
# Docker
docker-compose logs -f

# Kubernetes
kubectl logs -f deployment/recipe-enrichment

# Azure Container Instances
az container logs --resource-group <rg> --name <name>
```

## Rollback

### Docker Compose
```bash
# Stop current version
docker-compose down

# Deploy previous version
docker-compose up -d recipe-enrichment:previous-tag
```

### Kubernetes
```bash
# Rollback to previous revision
kubectl rollout undo deployment/recipe-enrichment

# Rollback to specific revision
kubectl rollout undo deployment/recipe-enrichment --to-revision=2
```

## Security Checklist

- [ ] All secrets in environment variables or Azure Key Vault
- [ ] Container runs as non-root user
- [ ] Azure Search uses managed identity (if possible)
- [ ] Network security groups configured
- [ ] Container image scanned for vulnerabilities
- [ ] HTTPS enforced for all external communication
- [ ] Sensitive data not logged
- [ ] Regular dependency updates

## Maintenance

### Regular Tasks

**Weekly**:
- Review error logs
- Check enrichment metrics
- Monitor resource usage

**Monthly**:
- Update dependencies
- Review and optimize batch sizes
- Analyze enrichment quality

**Quarterly**:
- Security audit
- Performance optimization
- Cost analysis

## Cost Optimization

### Strategies

1. **Batch Size**: Larger batches = fewer API calls overhead
2. **Interval**: Longer intervals = less frequent processing
3. **Feature Flags**: Disable expensive enrichers when not needed
4. **Caching**: Cache repeated API calls (e.g., common ingredients)
5. **Right-sizing**: Use appropriate container resources

### Cost Monitoring

```kusto
// OpenAI API costs (approximate)
customMetrics
| where name == "api_call_duration" and api_name == "openai_embeddings"
| summarize calls = count() by bin(timestamp, 1d)
| extend estimated_cost = calls * 0.0001  // Adjust rate
```

## Support

For issues or questions:
- Check logs in Application Insights
- Review error metrics
- Consult ARCHITECTURE.md for design decisions
- Contact DevOps team

## Appendix

### Useful Commands

```bash
# Check service health
docker exec recipe-enrichment-service python -c "import sys; sys.exit(0)"

# View real-time logs with filtering
docker-compose logs -f | grep ERROR

# Export metrics
az monitor metrics list --resource <resource-id> --metric-names enrichment_duration

# Restart service
docker-compose restart

# Update configuration without rebuild
docker-compose up -d --force-recreate
```

