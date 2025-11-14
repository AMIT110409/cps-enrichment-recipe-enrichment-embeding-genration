# Run Batch Enrichment with Azure Credentials

# Set environment variables
$env:AZURE_SEARCH_ENDPOINT = "https://ar-az-est1-d-cps-ais-001.search.windows.net"
$env:AZURE_SEARCH_INDEX_NAME = "recipes-search-index"
#$env:AZURE_SEARCH_KEY = "oMINOP"
$env:EMBEDDING_PROVIDER = "sentence-transformers"
$env:EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
$env:EMBEDDING_DEVICE = "cpu"
$env:EMBEDDING_DIMENSIONS = "384"

# Get arguments
$topRecipes = $args[0] -as [int]
if (-not $topRecipes) { $topRecipes = 100 }

$filterQuery = $args[1]
if ($filterQuery) {
    Write-Host "[*] Running batch enrichment for top $topRecipes recipes with filter: $filterQuery"
    python batch_enrich_azure_recipes.py --top $topRecipes --filter $filterQuery
} else {
    Write-Host "[*] Running batch enrichment for top $topRecipes recipes (no filter)"
    python batch_enrich_azure_recipes.py --top $topRecipes
}
