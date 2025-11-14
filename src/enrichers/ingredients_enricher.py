"""Ingredients enricher for parsing and normalizing ingredient data."""

from typing import List, Dict, Any
import re

from src.enrichers.base import BaseEnricher
from src.config import get_settings
from src.logging_config import get_logger
from src.metrics import track_enrichment_operation, get_metrics_client

logger = get_logger(__name__)


class IngredientsEnricher(BaseEnricher):
    """Enricher that parses and normalizes ingredient information."""

    def __init__(self):
        """Initialize the ingredients enricher."""
        settings = get_settings()
        super().__init__(enabled=settings.enable_ingredients_enricher)
        
        self.metrics = get_metrics_client()
        
        # Common measurement units
        self.measurement_units = {
            "cup", "cups", "tablespoon", "tablespoons", "tbsp", "teaspoon", "teaspoons", "tsp",
            "ounce", "ounces", "oz", "pound", "pounds", "lb", "lbs", "gram", "grams", "g",
            "kilogram", "kilograms", "kg", "milliliter", "milliliters", "ml", "liter", "liters", "l",
            "pinch", "dash", "clove", "cloves", "piece", "pieces"
        }
        
        logger.info("IngredientsEnricher initialized")

    def _parse_ingredient(self, ingredient_text: str) -> Dict[str, Any]:
        """Parse a single ingredient string into structured data.
        
        Args:
            ingredient_text: Raw ingredient text (e.g., "2 cups flour")
            
        Returns:
            Structured ingredient data
        """
        ingredient_data = {
            "original_text": ingredient_text,
            "quantity": None,
            "unit": None,
            "ingredient_name": None,
            "preparation": None,
            "normalized_name": None
        }
        
        # Clean the text
        text = ingredient_text.strip()
        
        # Extract quantity (numbers, fractions)
        quantity_pattern = r'^([\d\./\-]+)\s*'
        quantity_match = re.match(quantity_pattern, text)
        if quantity_match:
            ingredient_data["quantity"] = quantity_match.group(1).strip()
            text = text[len(quantity_match.group(0)):].strip()
        
        # Extract unit
        text_lower = text.lower()
        for unit in self.measurement_units:
            if text_lower.startswith(unit + " ") or text_lower == unit:
                ingredient_data["unit"] = unit
                text = text[len(unit):].strip()
                break
        
        # Extract preparation instructions (words after comma or in parentheses)
        preparation_patterns = [
            r',\s*(.+)$',  # After comma
            r'\(([^)]+)\)',  # In parentheses
        ]
        
        for pattern in preparation_patterns:
            prep_match = re.search(pattern, text)
            if prep_match:
                ingredient_data["preparation"] = prep_match.group(1).strip()
                text = re.sub(pattern, '', text).strip()
                break
        
        # Remaining text is the ingredient name
        ingredient_data["ingredient_name"] = text.strip()
        ingredient_data["normalized_name"] = self._normalize_ingredient_name(text)
        
        return ingredient_data

    def _normalize_ingredient_name(self, name: str) -> str:
        """Normalize ingredient name for consistency.
        
        Args:
            name: Raw ingredient name
            
        Returns:
            Normalized ingredient name
        """
        # Convert to lowercase
        normalized = name.lower().strip()
        
        # Remove extra whitespace
        normalized = re.sub(r'\s+', ' ', normalized)
        
        # Remove common adjectives and articles
        remove_words = ["fresh", "dried", "frozen", "canned", "the", "a", "an"]
        words = normalized.split()
        normalized = " ".join(word for word in words if word not in remove_words)
        
        return normalized.strip()

    def _categorize_ingredient(self, ingredient_name: str) -> str:
        """Categorize ingredient into food groups.
        
        Args:
            ingredient_name: Normalized ingredient name
            
        Returns:
            Category name
        """
        # Simple categorization (can be expanded with ML or database lookup)
        categories = {
            "vegetables": ["onion", "garlic", "tomato", "carrot", "celery", "pepper", "potato", "spinach", "broccoli"],
            "proteins": ["chicken", "beef", "pork", "fish", "tofu", "egg", "turkey", "lamb"],
            "dairy": ["milk", "cheese", "butter", "cream", "yogurt", "sour cream"],
            "grains": ["flour", "rice", "pasta", "bread", "oat", "wheat"],
            "spices": ["salt", "pepper", "paprika", "cumin", "oregano", "basil", "thyme", "cinnamon"],
            "oils": ["oil", "olive oil", "vegetable oil", "coconut oil"],
        }
        
        name_lower = ingredient_name.lower()
        
        for category, keywords in categories.items():
            for keyword in keywords:
                if keyword in name_lower:
                    return category
        
        return "other"

    @track_enrichment_operation
    async def enrich(self, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Enrich documents with parsed and normalized ingredient data.
        
        Args:
            documents: List of recipe documents
            
        Returns:
            Documents with enriched ingredient information
        """
        enriched_documents = []
        
        for doc in documents:
            try:
                ingredients = doc.get("ingredients", [])
                
                if not ingredients:
                    logger.warning(
                        f"No ingredients found in document",
                        extra={"document_id": doc.get("id", "unknown")}
                    )
                    enriched_documents.append(doc)
                    continue
                
                # Parse each ingredient
                parsed_ingredients = []
                ingredient_categories = set()
                normalized_ingredients = []
                
                for ingredient in ingredients:
                    if isinstance(ingredient, str):
                        parsed = self._parse_ingredient(ingredient)
                        parsed_ingredients.append(parsed)
                        
                        # Track normalized names
                        if parsed["normalized_name"]:
                            normalized_ingredients.append(parsed["normalized_name"])
                        
                        # Categorize
                        if parsed["ingredient_name"]:
                            category = self._categorize_ingredient(parsed["ingredient_name"])
                            ingredient_categories.add(category)
                
                # Add enriched data to document
                doc["parsed_ingredients"] = parsed_ingredients
                doc["ingredient_categories"] = list(ingredient_categories)
                doc["normalized_ingredients"] = normalized_ingredients
                doc["ingredient_count"] = len(parsed_ingredients)
                
                enriched_documents.append(doc)
                
                logger.debug(
                    f"Enriched ingredients for document",
                    extra={
                        "document_id": doc.get("id", "unknown"),
                        "ingredient_count": len(parsed_ingredients),
                        "categories": list(ingredient_categories)
                    }
                )
                
            except Exception as e:
                logger.error(
                    f"Failed to enrich document ingredients: {str(e)}",
                    extra={
                        "document_id": doc.get("id", "unknown"),
                        "error": str(e)
                    }
                )
                # Keep the document without ingredient enrichment
                enriched_documents.append(doc)
        
        self.metrics.track_count(
            "ingredients_parsed",
            len(enriched_documents),
            {"enricher": "IngredientsEnricher"}
        )
        
        return enriched_documents

