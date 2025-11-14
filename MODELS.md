# Embedding Models Guide

This service uses **sentence-transformers** for generating embeddings locally. This guide helps you choose and configure the right model for your needs.

## Default Model: all-MiniLM-L6-v2

The service uses `all-MiniLM-L6-v2` by default, which provides an excellent balance of speed, size, and quality.

**Specifications**:
- **Dimensions**: 384
- **Model Size**: ~80MB
- **Speed**: Very fast (~700 sentences/sec on CPU)
- **Quality**: Good for most use cases
- **Best for**: General recipe search, ingredient matching

## Alternative Models

### For Better Quality

#### all-mpnet-base-v2
```env
EMBEDDING_MODEL_NAME=all-mpnet-base-v2
EMBEDDING_DIMENSIONS=768
```

**Specifications**:
- **Dimensions**: 768
- **Model Size**: ~420MB
- **Speed**: Moderate (~300 sentences/sec on CPU)
- **Quality**: Excellent, best overall performance
- **Best for**: High-quality semantic search, complex recipe matching

#### multi-qa-mpnet-base-dot-v1
```env
EMBEDDING_MODEL_NAME=multi-qa-mpnet-base-dot-v1
EMBEDDING_DIMENSIONS=768
```

**Specifications**:
- **Dimensions**: 768
- **Model Size**: ~420MB
- **Speed**: Moderate
- **Quality**: Optimized for question-answering
- **Best for**: Recipe search with natural language queries

### For Speed/Smaller Size

#### all-MiniLM-L12-v2
```env
EMBEDDING_MODEL_NAME=all-MiniLM-L12-v2
EMBEDDING_DIMENSIONS=384
```

**Specifications**:
- **Dimensions**: 384
- **Model Size**: ~120MB
- **Speed**: Fast
- **Quality**: Better than L6, slightly slower
- **Best for**: Good quality with manageable size

#### paraphrase-MiniLM-L3-v2
```env
EMBEDDING_MODEL_NAME=paraphrase-MiniLM-L3-v2
EMBEDDING_DIMENSIONS=384
```

**Specifications**:
- **Dimensions**: 384
- **Model Size**: ~60MB
- **Speed**: Very fast
- **Quality**: Lower but acceptable
- **Best for**: Maximum speed, resource-constrained environments

### For Multilingual Support

#### paraphrase-multilingual-MiniLM-L12-v2
```env
EMBEDDING_MODEL_NAME=paraphrase-multilingual-MiniLM-L12-v2
EMBEDDING_DIMENSIONS=384
```

**Specifications**:
- **Dimensions**: 384
- **Model Size**: ~470MB
- **Languages**: 50+ languages
- **Speed**: Moderate
- **Quality**: Good for multilingual content
- **Best for**: International recipe collections

## Performance Comparison

| Model | Dimensions | Size | Speed (CPU) | Quality | Use Case |
|-------|------------|------|-------------|---------|----------|
| all-MiniLM-L6-v2 ⭐ | 384 | 80MB | ⚡⚡⚡ | ⭐⭐⭐ | Default, balanced |
| all-MiniLM-L12-v2 | 384 | 120MB | ⚡⚡ | ⭐⭐⭐⭐ | Better quality |
| all-mpnet-base-v2 | 768 | 420MB | ⚡ | ⭐⭐⭐⭐⭐ | Best quality |
| paraphrase-MiniLM-L3-v2 | 384 | 60MB | ⚡⚡⚡⚡ | ⭐⭐ | Maximum speed |
| multilingual-L12-v2 | 384 | 470MB | ⚡⚡ | ⭐⭐⭐⭐ | Multi-language |

## GPU Acceleration

For significantly faster processing, use GPU:

```env
EMBEDDING_DEVICE=cuda
```

**Performance Gains**:
- CPU: ~700 sentences/sec (all-MiniLM-L6-v2)
- GPU: ~5000+ sentences/sec (all-MiniLM-L6-v2)

**Requirements**:
- CUDA-capable GPU
- CUDA toolkit installed
- PyTorch with CUDA support

### Docker with GPU

Update `docker-compose.yml`:

```yaml
services:
  recipe-enrichment:
    # ... other config ...
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
```

## Index Configuration

Ensure your Azure Search index vector field matches the embedding dimensions:

### For all-MiniLM-L6-v2 (384 dimensions)

```json
{
  "name": "embedding",
  "type": "Collection(Edm.Single)",
  "dimensions": 384,
  "vectorSearchProfile": "default"
}
```

### For all-mpnet-base-v2 (768 dimensions)

```json
{
  "name": "embedding",
  "type": "Collection(Edm.Single)",
  "dimensions": 768,
  "vectorSearchProfile": "default"
}
```

## Changing Models

### Important Notes

1. **Dimension Mismatch**: Changing models with different dimensions requires:
   - Updating Azure Search index schema
   - Re-indexing all documents

2. **Batch Re-enrichment**: To switch models:
   ```bash
   # Set all documents to need re-enrichment
   # Update via Azure Search API or Portal
   # Change EMBEDDING_MODEL_NAME in .env
   # Restart service
   ```

3. **Model Download**: First run downloads the model (~80-420MB)
   - Downloads to `~/.cache/torch/sentence_transformers/`
   - Include in Docker image for faster startup (optional)

## Custom Models

You can use any model from Hugging Face:

```env
EMBEDDING_MODEL_NAME=sentence-transformers/your-custom-model
EMBEDDING_DIMENSIONS=<model-dimensions>
```

Or fine-tuned models:

```env
EMBEDDING_MODEL_NAME=your-org/recipe-embeddings-v1
EMBEDDING_DIMENSIONS=384
```

## Benchmarking

Test different models with your data:

```python
from sentence_transformers import SentenceTransformer
import time

models = [
    "all-MiniLM-L6-v2",
    "all-MiniLM-L12-v2",
    "all-mpnet-base-v2"
]

sample_recipes = [
    "Chocolate chip cookies with butter and vanilla",
    "Pasta carbonara with eggs and pancetta",
    # ... more samples
]

for model_name in models:
    model = SentenceTransformer(model_name)
    
    start = time.time()
    embeddings = model.encode(sample_recipes)
    duration = time.time() - start
    
    print(f"{model_name}:")
    print(f"  Dimensions: {embeddings.shape[1]}")
    print(f"  Time: {duration:.2f}s")
    print(f"  Speed: {len(sample_recipes)/duration:.0f} recipes/sec")
    print()
```

## Model Selection Guide

### Choose all-MiniLM-L6-v2 (default) if:
- ✅ You want balanced performance
- ✅ Running on CPU
- ✅ Limited storage/memory
- ✅ Processing large volumes

### Choose all-mpnet-base-v2 if:
- ✅ Quality is top priority
- ✅ You have GPU available
- ✅ Storage is not a constraint
- ✅ Complex semantic matching needed

### Choose multilingual model if:
- ✅ Recipes in multiple languages
- ✅ International recipe collection
- ✅ Need cross-language search

### Choose smaller model (L3) if:
- ✅ Very resource-constrained
- ✅ Maximum throughput needed
- ✅ Quality is acceptable at lower level

## Troubleshooting

### Model Download Issues

```bash
# Pre-download model
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"
```

### Out of Memory

- Use smaller batch size: `BATCH_SIZE=10`
- Use smaller model: `all-MiniLM-L6-v2`
- Use CPU instead of GPU: `EMBEDDING_DEVICE=cpu`

### Dimension Mismatch

The service will automatically detect and warn about dimension mismatches. Update your configuration to match the actual model output.

## References

- [Sentence-Transformers Documentation](https://www.sbert.net/)
- [Pre-trained Models](https://www.sbert.net/docs/pretrained_models.html)
- [Model Benchmarks](https://www.sbert.net/docs/pretrained_models.html#model-overview)
- [Hugging Face Models](https://huggingface.co/sentence-transformers)

## Cost Comparison

### sentence-transformers (Local)
- **Cost**: $0 (free)
- **Infrastructure**: CPU/GPU costs only
- **Scaling**: Linear with compute

### OpenAI (API)
- **Cost**: ~$0.0001 per 1K tokens
- **Infrastructure**: No local compute needed
- **Scaling**: Pay per use

**Example**: 100K recipes with ~200 tokens each
- OpenAI: ~$2,000 per full enrichment
- Local: $0 (just compute time)

