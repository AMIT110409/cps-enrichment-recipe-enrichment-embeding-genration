# Azure Authentication Guide

This service supports automatic authentication fallback for Azure AI Search, prioritizing Managed Identity over API keys.

## Authentication Priority Order

The service automatically tries authentication methods in this order:

1. **Environment Variables (Service Principal)**
   - `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`, `AZURE_TENANT_ID`

2. **Managed Identity** (System or User-assigned)
   - Automatically available in Azure Container Apps, AKS, VMs

3. **Azure CLI**
   - For local development after `az login`

4. **Visual Studio Code**
   - If logged into Azure in VS Code

5. **API Key (Fallback)**
   - Uses `AZURE_SEARCH_KEY` if all above fail

## Configuration Examples

### Azure Container Apps (Production) ✅ Recommended

**No API key needed!**

```env
AZURE_SEARCH_ENDPOINT=https://my-search-service.search.windows.net
AZURE_SEARCH_INDEX_NAME=recipes-index
# AZURE_SEARCH_KEY not needed - Managed Identity used automatically
```

**Setup Steps:**

```bash
# 1. Enable System-Assigned Managed Identity
az containerapp identity assign \
  --name recipe-enrichment-service \
  --resource-group <resource-group> \
  --system-assigned

# 2. Get the Principal ID
PRINCIPAL_ID=$(az containerapp identity show \
  --name recipe-enrichment-service \
  --resource-group <resource-group> \
  --query principalId \
  --output tsv)

# 3. Grant access to Azure AI Search
SEARCH_RESOURCE_ID=$(az search service show \
  --name <search-service-name> \
  --resource-group <resource-group> \
  --query id \
  --output tsv)

az role assignment create \
  --assignee $PRINCIPAL_ID \
  --role "Search Index Data Contributor" \
  --scope $SEARCH_RESOURCE_ID
```

### Local Development with Azure CLI

**No API key needed if logged in!**

```bash
# 1. Login to Azure
az login

# 2. Set environment
export AZURE_SEARCH_ENDPOINT=https://my-search-service.search.windows.net
export AZURE_SEARCH_INDEX_NAME=recipes-index

# 3. Run service
python -m src.main
```

**Result:** Uses your Azure CLI credentials automatically ✅

### Local Development with API Key

If you don't have Azure CLI or Managed Identity configured:

```env
AZURE_SEARCH_ENDPOINT=https://my-search-service.search.windows.net
AZURE_SEARCH_INDEX_NAME=recipes-index
AZURE_SEARCH_KEY=your-api-key-here
```

**Result:** Falls back to API Key authentication ✅

### CI/CD Pipeline (Service Principal)

Set these as pipeline secrets/variables:

```env
AZURE_CLIENT_ID=<service-principal-client-id>
AZURE_CLIENT_SECRET=<service-principal-secret>
AZURE_TENANT_ID=<tenant-id>
AZURE_SEARCH_ENDPOINT=https://my-search-service.search.windows.net
AZURE_SEARCH_INDEX_NAME=recipes-index
```

**Result:** Uses Service Principal credentials ✅

## Required Azure Roles

Your Managed Identity or Service Principal needs one of these roles on Azure AI Search:

### Option 1: Combined Role (Recommended)
```bash
az role assignment create \
  --assignee <principal-id> \
  --role "Search Index Data Contributor" \
  --scope <search-resource-id>
```

### Option 2: Separate Read/Write Roles
```bash
# Read access
az role assignment create \
  --assignee <principal-id> \
  --role "Search Index Data Reader" \
  --scope <search-resource-id>

# Write access
az role assignment create \
  --assignee <principal-id> \
  --role "Search Index Data Writer" \
  --scope <search-resource-id>
```

## User-Assigned Managed Identity (Alternative)

If you prefer User-Assigned over System-Assigned:

```bash
# 1. Create User-Assigned Identity
az identity create \
  --name recipe-enrichment-identity \
  --resource-group <resource-group>

# 2. Get IDs
CLIENT_ID=$(az identity show \
  --name recipe-enrichment-identity \
  --resource-group <resource-group> \
  --query clientId \
  --output tsv)

PRINCIPAL_ID=$(az identity show \
  --name recipe-enrichment-identity \
  --resource-group <resource-group> \
  --query principalId \
  --output tsv)

# 3. Assign to Container App
az containerapp identity assign \
  --name recipe-enrichment-service \
  --resource-group <resource-group> \
  --user-assigned /subscriptions/<sub-id>/resourceGroups/<rg>/providers/Microsoft.ManagedIdentity/userAssignedIdentities/recipe-enrichment-identity

# 4. Grant access to Azure AI Search
SEARCH_RESOURCE_ID=$(az search service show \
  --name <search-service-name> \
  --resource-group <resource-group> \
  --query id \
  --output tsv)

az role assignment create \
  --assignee $PRINCIPAL_ID \
  --role "Search Index Data Contributor" \
  --scope $SEARCH_RESOURCE_ID

# 5. Set environment variable (optional for user-assigned)
az containerapp update \
  --name recipe-enrichment-service \
  --resource-group <resource-group> \
  --set-env-vars AZURE_CLIENT_ID=$CLIENT_ID
```

## Log Output Examples

### When Managed Identity Works:

```json
{
  "level": "INFO",
  "message": "Attempting to use DefaultAzureCredential (Managed Identity, Azure CLI, etc.)"
}
{
  "level": "INFO",
  "message": "Successfully authenticated using DefaultAzureCredential",
  "auth_method": "Managed Identity or Azure CLI"
}
{
  "level": "INFO",
  "message": "Azure Search client initialized",
  "credential_type": "DefaultAzureCredential"
}
```

### When Falling Back to API Key:

```json
{
  "level": "INFO",
  "message": "Attempting to use DefaultAzureCredential (Managed Identity, Azure CLI, etc.)"
}
{
  "level": "WARNING",
  "message": "DefaultAzureCredential authentication failed: ... Falling back to API Key authentication."
}
{
  "level": "INFO",
  "message": "Using API Key authentication as fallback"
}
{
  "level": "INFO",
  "message": "Azure Search client initialized",
  "credential_type": "AzureKeyCredential"
}
```

### When Both Fail:

```json
{
  "level": "ERROR",
  "message": "Authentication failed: Neither Managed Identity nor API Key is available. Please provide AZURE_SEARCH_KEY or configure Managed Identity."
}
```

## Troubleshooting

### Issue: "DefaultAzureCredential authentication failed"

**Causes:**
- Not running in Azure (no Managed Identity)
- Not logged in with Azure CLI locally
- Managed Identity not granted access to Search

**Solutions:**
1. **For local dev:** Run `az login` or provide `AZURE_SEARCH_KEY`
2. **For Azure:** Verify Managed Identity is enabled and has RBAC role

### Issue: "Please provide AZURE_SEARCH_KEY or configure Managed Identity"

**Cause:** Neither authentication method is available

**Solution:**
- **Local:** Provide `AZURE_SEARCH_KEY` in `.env`
- **Azure:** Enable Managed Identity on your service

### Issue: Permission Denied

**Cause:** Managed Identity doesn't have proper RBAC role

**Solution:**
```bash
# Verify role assignment
az role assignment list \
  --assignee <principal-id> \
  --scope <search-resource-id>

# Add if missing
az role assignment create \
  --assignee <principal-id> \
  --role "Search Index Data Contributor" \
  --scope <search-resource-id>
```

### Testing Authentication Locally

Test which authentication method will be used:

```python
# test_auth.py
from azure.identity import DefaultAzureCredential

try:
    credential = DefaultAzureCredential(
        exclude_interactive_browser_credential=True,
        exclude_shared_token_cache_credential=True
    )
    
    # Try to get a token
    token = credential.get_token("https://search.azure.com/.default")
    print("✅ DefaultAzureCredential works!")
    print(f"Token expires: {token.expires_on}")
    
except Exception as e:
    print(f"❌ DefaultAzureCredential failed: {e}")
    print("Will fall back to API Key if configured")
```

## Security Best Practices

### ✅ Do's

- Use Managed Identity in production
- Rotate API keys regularly if using them
- Use least-privilege RBAC roles
- Never commit API keys to git
- Use Azure Key Vault for secrets in CI/CD

### ❌ Don'ts

- Don't hardcode API keys in code
- Don't use API keys in production if Managed Identity is available
- Don't grant excessive permissions (avoid "Contributor" role)
- Don't share Managed Identity across unrelated services

## Migration Path

### From API Key to Managed Identity

**Step 1: Add Managed Identity (no disruption)**
```bash
# Enable Managed Identity
az containerapp identity assign \
  --name recipe-enrichment-service \
  --resource-group <resource-group> \
  --system-assigned

# Grant access
az role assignment create \
  --assignee <principal-id> \
  --role "Search Index Data Contributor" \
  --scope <search-resource-id>
```

**Step 2: Test (API key still works as fallback)**
```bash
# Service will try Managed Identity first
# Falls back to API key if issues
# Monitor logs to verify Managed Identity works
```

**Step 3: Remove API Key (after testing)**
```bash
# Remove from environment
az containerapp update \
  --name recipe-enrichment-service \
  --resource-group <resource-group> \
  --remove-env-vars AZURE_SEARCH_KEY
```

## Additional Resources

- [Azure Managed Identity Overview](https://learn.microsoft.com/en-us/azure/active-directory/managed-identities-azure-resources/overview)
- [DefaultAzureCredential Documentation](https://learn.microsoft.com/en-us/python/api/azure-identity/azure.identity.defaultazurecredential)
- [Azure AI Search RBAC](https://learn.microsoft.com/en-us/azure/search/search-security-rbac)
- [Container Apps Managed Identity](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity)

