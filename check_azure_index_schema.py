"""
Script to check and display the Azure AI Search index schema.
Shows all fields with their types, properties, and configurations.
"""

import os
import sys
import json
from azure.search.documents.indexes import SearchIndexClient
from azure.core.credentials import AzureKeyCredential
from azure.identity import DefaultAzureCredential

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

def get_credential():
    """Get credential with fallback from API Key to Managed Identity."""
    # Try API Key first (for local development)
    api_key = os.environ.get("AZURE_SEARCH_KEY")
    if api_key:
        return AzureKeyCredential(api_key)
    
    # Fall back to Managed Identity (for Azure environments)
    try:
        credential = DefaultAzureCredential()
        return credential
    except Exception as e:
        pass
    
    raise ValueError("No valid credentials found. Set AZURE_SEARCH_KEY or use Managed Identity.")


def get_index_schema():
    """Retrieve and display the Azure Search index schema."""
    endpoint = os.environ.get("AZURE_SEARCH_ENDPOINT")
    index_name = os.environ.get("AZURE_SEARCH_INDEX_NAME")
    
    if not endpoint or not index_name:
        print("❌ Missing required environment variables:")
        if not endpoint:
            print("   - AZURE_SEARCH_ENDPOINT")
        if not index_name:
            print("   - AZURE_SEARCH_INDEX_NAME")
        print("\nPlease set these variables and try again.")
        sys.exit(1)
    
    try:
        credential = get_credential()
        index_client = SearchIndexClient(endpoint=endpoint, credential=credential)
        
        print(f"\n{'='*80}")
        print(f"Azure AI Search Index Schema")
        print(f"{'='*80}")
        print(f"Endpoint: {endpoint}")
        print(f"Index Name: {index_name}")
        print(f"{'='*80}\n")
        
        # Get the index
        index = index_client.get_index(index_name)
        
        print(f"Index Name: {index.name}")
        print(f"Total Fields: {len(index.fields)}\n")
        
        # Display fields
        print(f"{'Field Name':<30} {'Type':<25} {'Key':<6} {'Searchable':<12} {'Filterable':<12} {'Retrievable':<12}")
        print("-" * 100)
        
        fields_data = []
        for field in index.fields:
            field_info = {
                "name": field.name,
                "type": field.type,
                "key": getattr(field, "key", False),
                "searchable": getattr(field, "searchable", False),
                "filterable": getattr(field, "filterable", False),
                "facetable": getattr(field, "facetable", False),
                "sortable": getattr(field, "sortable", False),
                "retrievable": getattr(field, "retrievable", True),
            }
            
            # Check for vector properties
            if hasattr(field, "vector_search_dimensions"):
                field_info["vector_dimensions"] = field.vector_search_dimensions
            if hasattr(field, "vector_search_profile_name"):
                field_info["vector_profile"] = field.vector_search_profile_name
            
            # Check for complex type fields
            if hasattr(field, "fields") and field.fields:
                field_info["complex_fields"] = [f.name for f in field.fields]
            
            fields_data.append(field_info)
            
            # Display field
            key_str = "✓" if field_info["key"] else ""
            searchable_str = "✓" if field_info["searchable"] else ""
            filterable_str = "✓" if field_info["filterable"] else ""
            retrievable_str = "✓" if field_info["retrievable"] else ""
            
            print(f"{field_info['name']:<30} {field_info['type']:<25} {key_str:<6} {searchable_str:<12} {filterable_str:<12} {retrievable_str:<12}")
            
            # Show additional properties if present
            extras = []
            if "vector_dimensions" in field_info:
                extras.append(f"vector_dimensions={field_info['vector_dimensions']}")
            if "vector_profile" in field_info:
                extras.append(f"vector_profile={field_info['vector_profile']}")
            if "complex_fields" in field_info:
                extras.append(f"complex_fields={len(field_info['complex_fields'])}")
            
            if extras:
                print(f"  └─ {' | '.join(extras)}")
        
        print("\n" + "="*80)
        print("Field Details (JSON):")
        print("="*80)
        print(json.dumps(fields_data, indent=2, default=str))
        
        # Check for specific fields we care about
        print("\n" + "="*80)
        print("Key Field Checks:")
        print("="*80)
        
        field_names = {f["name"] for f in fields_data}
        
        checks = {
            "needsEnrichment": "Required for enrichment flag",
            "needs_enrichment": "Legacy snake_case version",
            "embedding": "Required for vector embeddings",
            "recipeId": "Recipe identifier",
            "id": "Document identifier",
            "parsed_ingredients": "Ingredients enrichment output",
            "ingredient_categories": "Ingredients enrichment output",
            "equipment": "Equipment enrichment output",
        }
        
        for field_name, description in checks.items():
            status = "✓" if field_name in field_names else "✗"
            print(f"  {status} {field_name:<30} - {description}")
        
        return fields_data
        
    except Exception as e:
        print(f"\n❌ Error retrieving index schema: {str(e)}")
        print(f"\nError type: {type(e).__name__}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    get_index_schema()

