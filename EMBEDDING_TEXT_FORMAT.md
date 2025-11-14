# Embedding Text Format

This document explains how text is prepared for embedding generation in the batch enrichment script.

## Text Format

The embedding text is created by combining multiple recipe fields with a separator. The format is:

```
Title: {title} | Description: {description} | Ingredients: {ingredients} | Instructions: {instructions} | Cuisine: {cuisine} | Dietary Tags: {tags}
```

## Field Details

### 1. Title
- **Source**: `title` field from the recipe document
- **Format**: `Title: {title}`
- **Example**: `Title: Chocolate Chip Cookies`

### 2. Description
- **Source**: `description` field from the recipe document
- **Format**: `Description: {description}`
- **Example**: `Description: Delicious homemade chocolate chip cookies`

### 3. Ingredients
- **Source**: `ingredients` field (can be a list or string)
- **Format**: `Ingredients: {ingredient1}, {ingredient2}, ...`
- **Example**: `Ingredients: 2 cups flour, 1 cup sugar, 2 eggs`

### 4. Instructions
- **Source**: `instructions` field from the recipe document
- **Format**: `Instructions: {instructions}`
- **Example**: `Instructions: Mix ingredients and bake at 375°F for 10-12 minutes.`

### 5. Cuisine
- **Source**: `cuisine` field from the recipe document
- **Format**: `Cuisine: {cuisine}`
- **Example**: `Cuisine: American`

### 6. Dietary Tags
- **Source**: `dietary_tags` field (list of tags)
- **Format**: `Dietary Tags: {tag1}, {tag2}, ...`
- **Example**: `Dietary Tags: vegetarian, gluten-free`

## Complete Example

### Input Recipe Document:
```json
{
  "recipeId": "recipe123",
  "title": "Chocolate Chip Cookies",
  "description": "Delicious homemade chocolate chip cookies",
  "ingredients": [
    "2 cups all-purpose flour",
    "1 cup butter, softened",
    "3/4 cup granulated sugar",
    "2 cups chocolate chips"
  ],
  "instructions": "Mix ingredients and bake at 375°F for 10-12 minutes.",
  "cuisine": "American",
  "dietary_tags": ["vegetarian"]
}
```

### Generated Embedding Text:
```
Title: Chocolate Chip Cookies | Description: Delicious homemade chocolate chip cookies | Ingredients: 2 cups all-purpose flour, 1 cup butter, softened, 3/4 cup granulated sugar, 2 cups chocolate chips | Instructions: Mix ingredients and bake at 375°F for 10-12 minutes. | Cuisine: American | Dietary Tags: vegetarian
```

## Field Mapping from Azure Index

The batch enrichment script maps Azure index fields to internal format:

| Azure Field | Internal Field | Used in Embedding |
|------------|----------------|-------------------|
| `friendlyName` or `name` | `title` | ✅ Yes |
| `description` or `briefDescription` or `menuItemDescription` | `description` | ✅ Yes |
| `ingredientNames` or `ingredients` | `ingredients` | ✅ Yes |
| `instructions` | `instructions` | ✅ Yes |
| `categoryNames` or `cuisine` | `cuisine` | ✅ Yes |
| `therapeuticDimensionNames` | `dietary_tags` | ✅ Yes |

## How to View Embedding Text

### Option 1: Using the Utility Script

```bash
# Show embedding text for 5 recipes from Azure
python show_embedding_text.py --limit 5

# Show embedding text for specific recipe IDs
python show_embedding_text.py --ids recipe123 recipe456

# Show embedding text from a JSON file
python show_embedding_text.py --file enriched_results.json --limit 3
```

### Option 2: Enable Debug Logging

Set the log level to DEBUG to see embedding text in logs:

```bash
export LOG_LEVEL=DEBUG
python batch_enrich_azure_recipes.py --top 10
```

### Option 3: Add Logging to Batch Script

You can modify `batch_enrich_azure_recipes.py` to log the embedding text by adding this in the `enrich_batch` function:

```python
# After preparing texts for embedding
if embedding_enricher:
    texts = [embedding_enricher._prepare_text_for_embedding(doc) for doc in internal_docs]
    logger.debug(f"Embedding texts: {texts[:3]}")  # Log first 3 texts
```

## Text Length Considerations

- **Typical length**: 200-1000 characters per recipe
- **Maximum recommended**: Most embedding models handle up to 512 tokens (~2000 characters)
- **Truncation**: The current implementation doesn't truncate, but very long texts may be truncated by the embedding model

## Separator

- **Separator**: ` | ` (space, pipe, space)
- **Purpose**: Clearly separates different sections of the recipe
- **Why**: Helps the embedding model understand the structure of the recipe

## Notes

1. **Missing Fields**: If a field is missing, it's simply omitted from the embedding text
2. **Empty Fields**: Empty strings are included (e.g., `Title: `)
3. **List Fields**: Lists are joined with commas (e.g., ingredients, dietary tags)
4. **Order**: Fields always appear in the same order for consistency


