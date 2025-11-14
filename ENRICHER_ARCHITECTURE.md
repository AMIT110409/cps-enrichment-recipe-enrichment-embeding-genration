# Enricher Architecture Guide

This document explains the plugin-based enricher architecture used in the recipe enrichment service.

## Architecture Overview

The service uses a **layered interface architecture** with abstract base classes (ABCs) and the **Factory Pattern** to provide a clean, extensible enrichment system.

```
┌─────────────────────────────────────────────────────────┐
│                    BaseEnricher (ABC)                    │
│                  - Common enricher logic                 │
│                  - enrich() abstract method              │
└──────────────────────┬──────────────────────────────────┘
                       │
           ┌───────────┴────────────┬─────────────────────┐
           │                        │                     │
┌──────────▼──────────┐  ┌─────────▼──────────┐  ┌───────▼────────┐
│ BaseEmbeddingEnricher│  │IngredientsEnricher │  │ Other Enrichers│
│  (Embedding ABC)     │  │                    │  │                │
└──────────┬──────────┘  └────────────────────┘  └────────────────┘
           │
           │
     ┌─────┴─────────────────┐
     │                       │
┌────▼─────────────┐  ┌─────▼──────────────────┐
│SentenceTransform-│  │AzureOpenAIEmbedding-   │
│ersEmbeddingEnricher  │Enricher                │
└──────────────────┘  └────────────────────────┘
           │                       │
           └───────────┬───────────┘
                       │
           ┌───────────▼────────────┐
           │ EmbeddingEnricherFactory│
           │  (Creates enrichers)    │
           └─────────────────────────┘
```

## Core Components

### 1. BaseEnricher (Abstract Base Class)

**File**: `src/enrichers/base.py`

**Purpose**: Defines the interface that ALL enrichers must implement.

**Key Methods**:
- `enrich(documents)` - Abstract method that all enrichers must implement
- `process_batch(documents)` - Common batch processing logic
- `is_enabled()` - Check if enricher is enabled
- `get_name()` - Get enricher name

**Usage**:
```python
from abc import ABC, abstractmethod
from src.enrichers.base import BaseEnricher

class MyCustomEnricher(BaseEnricher):
    def __init__(self):
        super().__init__(enabled=True)
    
    async def enrich(self, documents):
        # Your enrichment logic
        return documents
```

### 2. BaseEmbeddingEnricher (Specialized ABC)

**File**: `src/enrichers/base_embedding_enricher.py`

**Purpose**: Defines the interface specifically for embedding enrichers.

**Why a separate interface?**
- Embedding enrichers share common patterns (text preparation, batch processing)
- Enforces consistent implementation across providers
- Provides shared functionality for all embedding types
- Makes adding new embedding providers easier

**Key Abstract Methods** (must be implemented):
- `_prepare_text_for_embedding(document)` - Convert document to text
- `_generate_embeddings(texts)` - Provider-specific embedding generation
- `get_provider_name()` - Return provider name (e.g., "azure-openai")
- `get_model_name()` - Return specific model being used

**Key Concrete Methods** (already implemented):
- `enrich(documents)` - Complete enrichment workflow
- `_add_embedding_metadata(doc, embedding)` - Add metadata to documents

**Example**:
```python
from src.enrichers.base_embedding_enricher import BaseEmbeddingEnricher

class MyEmbeddingEnricher(BaseEmbeddingEnricher):
    def get_provider_name(self) -> str:
        return "my-provider"
    
    def get_model_name(self) -> str:
        return "my-model-v1"
    
    def _prepare_text_for_embedding(self, document):
        return f"{document['title']} {document['description']}"
    
    def _generate_embeddings(self, texts):
        # Your embedding generation logic
        return [[0.1, 0.2, ...] for text in texts]
```

### 3. EmbeddingEnricherFactory (Factory Pattern)

**File**: `src/enrichers/embedding_factory.py`

**Purpose**: Creates the appropriate embedding enricher based on configuration.

**Benefits**:
- ✅ Centralized provider selection logic
- ✅ Easy to add new providers (just add to factory)
- ✅ Configuration-driven instantiation
- ✅ Clear error handling
- ✅ Single source of truth for supported providers

**Key Methods**:
- `create_enricher(settings)` - Main factory method
- `get_supported_providers()` - List of available providers
- `validate_provider(name)` - Check if provider is supported

**Usage**:
```python
from src.enrichers.embedding_factory import EmbeddingEnricherFactory

# Automatically creates the right enricher based on config
enricher = EmbeddingEnricherFactory.create_enricher()

# Or pass settings explicitly
enricher = EmbeddingEnricherFactory.create_enricher(my_settings)

# Check supported providers
providers = EmbeddingEnricherFactory.get_supported_providers()
# Returns: ["sentence-transformers", "azure-openai"]
```

## Implementation Details

### Current Embedding Providers

#### 1. SentenceTransformersEmbeddingEnricher

**File**: `src/enrichers/embedding_enricher.py`

**Provider**: `sentence-transformers`

**Inheritance**:
```python
BaseEnricher → BaseEmbeddingEnricher → SentenceTransformersEmbeddingEnricher
```

**Key Features**:
- Local processing (runs in container)
- Uses sentence-transformers library
- GPU support
- Zero API costs
- Batch processing for efficiency

#### 2. AzureOpenAIEmbeddingEnricher

**File**: `src/enrichers/azure_openai_embedding_enricher.py`

**Provider**: `azure-openai`

**Inheritance**:
```python
BaseEnricher → BaseEmbeddingEnricher → AzureOpenAIEmbeddingEnricher
```

**Key Features**:
- Cloud-based (Azure OpenAI)
- Managed Identity support
- API key fallback
- Premium quality embeddings
- Batch API calls

### Configuration Flow

```
1. Service starts
2. EnrichmentService._initialize_enrichers() called
3. Factory.create_enricher(settings) called
4. Factory reads settings.embedding_provider
5. Factory creates appropriate enricher instance
6. Enricher added to enrichers list
7. Service processes documents through enrichers
```

## Adding a New Embedding Provider

Adding a new embedding provider is straightforward:

### Step 1: Create the Enricher Class

```python
# src/enrichers/my_provider_enricher.py
from src.enrichers.base_embedding_enricher import BaseEmbeddingEnricher
from src.config import get_settings

class MyProviderEmbeddingEnricher(BaseEmbeddingEnricher):
    """Enricher using My Provider for embeddings."""
    
    def __init__(self):
        settings = get_settings()
        super().__init__(enabled=settings.enable_embedding_enricher)
        self.settings = settings
        # Initialize your provider client here
    
    def get_provider_name(self) -> str:
        return "my-provider"
    
    def get_model_name(self) -> str:
        return self.settings.my_provider_model_name
    
    def _prepare_text_for_embedding(self, document):
        # Combine relevant fields
        parts = []
        if "title" in document:
            parts.append(document["title"])
        if "description" in document:
            parts.append(document["description"])
        return " ".join(parts)
    
    def _generate_embeddings(self, texts):
        # Call your provider's API
        response = self.client.embed(texts)
        return [item.vector for item in response]
```

### Step 2: Update the Factory

```python
# src/enrichers/embedding_factory.py

@staticmethod
def _create_my_provider_enricher() -> BaseEmbeddingEnricher:
    """Create My Provider embedding enricher."""
    from src.enrichers.my_provider_enricher import MyProviderEmbeddingEnricher
    logger.debug("Creating My Provider embedding enricher")
    return MyProviderEmbeddingEnricher()

@staticmethod
def create_enricher(settings: Optional[Settings] = None):
    # ... existing code ...
    
    elif provider == "my-provider":
        return EmbeddingEnricherFactory._create_my_provider_enricher()
    
    # ... rest of code ...

@staticmethod
def get_supported_providers():
    return ["sentence-transformers", "azure-openai", "my-provider"]
```

### Step 3: Update Configuration

```python
# src/config.py

# Add provider-specific configuration
my_provider_endpoint: Optional[str] = Field(
    default=None,
    description="My Provider endpoint"
)
my_provider_model_name: str = Field(
    default="model-v1",
    description="My Provider model name"
)
```

### Step 4: Update Validation

```python
# src/config.py - in validate_configuration method

if self.embedding_provider == "my-provider":
    if not self.my_provider_endpoint:
        raise ValueError("MY_PROVIDER_ENDPOINT required for my-provider")
```

### Step 5: Export from Module

```python
# src/enrichers/__init__.py

from src.enrichers.my_provider_enricher import MyProviderEmbeddingEnricher

__all__ = [
    # ... existing exports ...
    "MyProviderEmbeddingEnricher",
]
```

That's it! The factory will automatically use your new provider when configured.

## Adding Non-Embedding Enrichers

For enrichers that don't generate embeddings (like IngredientsEnricher):

1. **Inherit directly from BaseEnricher**
2. **Implement the `enrich()` method**
3. **Add to enrichers list in EnrichmentService**

```python
from src.enrichers.base import BaseEnricher

class MyCustomEnricher(BaseEnricher):
    def __init__(self):
        settings = get_settings()
        super().__init__(enabled=settings.enable_my_enricher)
    
    async def enrich(self, documents):
        # Your custom enrichment logic
        for doc in documents:
            doc["my_field"] = "my_value"
        return documents

# Add to enrichment_service.py
enrichers.extend([
    IngredientsEnricher(),
    MyCustomEnricher(),
])
```

## Benefits of This Architecture

### 1. **Clear Contracts**
- ABCs enforce implementation of required methods
- Type hints ensure correctness
- Python raises errors if abstract methods aren't implemented

### 2. **Code Reuse**
- Common embedding logic in `BaseEmbeddingEnricher`
- No duplication between providers
- Shared metadata handling

### 3. **Easy Extension**
- Add new providers with minimal changes
- Factory pattern centralizes creation logic
- Clear template to follow

### 4. **Type Safety**
- All enrichers conform to `BaseEnricher` interface
- Factory returns `BaseEmbeddingEnricher` type
- IDE autocomplete and type checking work perfectly

### 5. **Testability**
- Mock providers easily
- Test base classes independently
- Factory makes dependency injection simple

### 6. **Maintainability**
- Single place to change provider selection (factory)
- Clear hierarchy and relationships
- Self-documenting through interfaces

## Design Patterns Used

### 1. **Abstract Factory Pattern**
The `EmbeddingEnricherFactory` is an abstract factory that creates families of related objects (embedding enrichers).

### 2. **Template Method Pattern**
`BaseEmbeddingEnricher.enrich()` defines the algorithm structure, with subclasses implementing specific steps.

### 3. **Strategy Pattern**
Different embedding strategies (sentence-transformers vs Azure OpenAI) can be swapped at runtime via configuration.

## Testing

### Unit Testing Enrichers

```python
import pytest
from src.enrichers.embedding_enricher import SentenceTransformersEmbeddingEnricher

@pytest.mark.asyncio
async def test_sentence_transformers_enricher():
    enricher = SentenceTransformersEmbeddingEnricher()
    
    documents = [{
        "id": "1",
        "title": "Test Recipe",
        "description": "Test description"
    }]
    
    result = await enricher.enrich(documents)
    
    assert "embedding" in result[0]
    assert len(result[0]["embedding"]) == 384
    assert result[0]["embedding_provider"] == "sentence-transformers"
```

### Testing the Factory

```python
def test_factory_creates_correct_enricher(monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "azure-openai")
    
    enricher = EmbeddingEnricherFactory.create_enricher()
    
    assert enricher.get_provider_name() == "azure-openai"
```

## Best Practices

### ✅ Do's

1. **Always inherit from the appropriate base class**
   - Embedding enrichers → `BaseEmbeddingEnricher`
   - Other enrichers → `BaseEnricher`

2. **Implement all abstract methods**
   - Python will raise errors if you forget

3. **Use the factory for creation**
   - Don't instantiate enrichers directly in service code
   - Use `EmbeddingEnricherFactory.create_enricher()`

4. **Add comprehensive logging**
   - Log provider name, model name, and key metrics
   - Use structured logging with extra fields

5. **Handle errors gracefully**
   - Return documents without enrichment rather than crashing
   - Log errors clearly

### ❌ Don'ts

1. **Don't bypass the factory**
   - Always use factory for provider selection

2. **Don't hardcode provider names**
   - Use configuration and factory pattern

3. **Don't duplicate logic**
   - Put shared logic in base classes

4. **Don't skip abstract methods**
   - Implement all required methods

5. **Don't tightly couple**
   - Keep providers independent of each other

## Summary

The enricher architecture provides:

- 🎯 **Clear Interfaces**: ABCs define contracts
- 🏭 **Factory Pattern**: Centralized creation logic
- 🔌 **Plugin System**: Easy to add new enrichers
- 🧪 **Testability**: Mock and test independently
- 📝 **Maintainability**: Clear structure and hierarchy
- 🔒 **Type Safety**: Full type hints and validation

This architecture makes the service highly extensible while maintaining code quality and clarity.

