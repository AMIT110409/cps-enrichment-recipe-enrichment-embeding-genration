"""Tests for enrichment modules."""

import pytest
from unittest.mock import Mock, AsyncMock, patch

from src.enrichers.ingredients_enricher import IngredientsEnricher


class TestIngredientsEnricher:
    """Tests for IngredientsEnricher."""

    @pytest.fixture
    def enricher(self):
        """Create enricher instance."""
        with patch('src.enrichers.ingredients_enricher.get_settings') as mock_settings:
            mock_settings.return_value.enable_ingredients_enricher = True
            return IngredientsEnricher()

    def test_parse_ingredient_basic(self, enricher):
        """Test basic ingredient parsing."""
        result = enricher._parse_ingredient("2 cups flour")
        
        assert result["quantity"] == "2"
        assert result["unit"] == "cups"
        assert "flour" in result["ingredient_name"].lower()

    def test_parse_ingredient_with_preparation(self, enricher):
        """Test ingredient parsing with preparation instructions."""
        result = enricher._parse_ingredient("1 onion, diced")
        
        assert result["quantity"] == "1"
        assert "onion" in result["ingredient_name"].lower()
        assert result["preparation"] == "diced"

    def test_normalize_ingredient_name(self, enricher):
        """Test ingredient name normalization."""
        result = enricher._normalize_ingredient_name("Fresh Organic Tomatoes")
        
        assert result == "organic tomatoes"

    def test_categorize_ingredient(self, enricher):
        """Test ingredient categorization."""
        assert enricher._categorize_ingredient("chicken breast") == "proteins"
        assert enricher._categorize_ingredient("tomato") == "vegetables"
        assert enricher._categorize_ingredient("olive oil") == "oils"

    @pytest.mark.asyncio
    async def test_enrich_documents(self, enricher):
        """Test document enrichment."""
        documents = [
            {
                "id": "recipe1",
                "ingredients": [
                    "2 cups flour",
                    "1 tsp salt",
                    "3 eggs"
                ]
            }
        ]
        
        result = await enricher.enrich(documents)
        
        assert len(result) == 1
        assert "parsed_ingredients" in result[0]
        assert len(result[0]["parsed_ingredients"]) == 3
        assert "ingredient_categories" in result[0]


class TestEmbeddingEnricher:
    """Tests for EmbeddingEnricher - placeholder for actual implementation."""

    @pytest.mark.asyncio
    async def test_embedding_enricher_placeholder(self):
        """Placeholder test for embedding enricher."""
        # TODO: Implement tests once OpenAI client is mockable
        pass


# Example test for integration
@pytest.mark.asyncio
async def test_enrichment_pipeline_integration():
    """Test the full enrichment pipeline integration."""
    # This would test the full flow from search client to enrichment to update
    # Requires mocking Azure services
    pass

