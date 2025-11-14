"""Pytest configuration and fixtures."""

import pytest
from unittest.mock import Mock, patch
import os


@pytest.fixture(scope="session", autouse=True)
def setup_test_environment():
    """Setup test environment variables."""
    os.environ.update({
        "AZURE_SEARCH_ENDPOINT": "https://test-search.search.windows.net",
        "AZURE_SEARCH_KEY": "test-key",
        "AZURE_SEARCH_INDEX_NAME": "test-recipes-index",
        "APPLICATIONINSIGHTS_CONNECTION_STRING": "InstrumentationKey=test-key",
        "OPENAI_API_KEY": "test-api-key",
        "OPENAI_EMBEDDING_MODEL": "text-embedding-3-small",
        "OPENAI_EMBEDDING_DIMENSIONS": "1536",
        "LOG_LEVEL": "DEBUG",
        "BATCH_SIZE": "10",
        "MAX_RETRIES": "1",
        "ENRICHMENT_INTERVAL_SECONDS": "5",
        "ENABLE_EMBEDDING_ENRICHER": "false",  # Disable for tests
        "ENABLE_INGREDIENTS_ENRICHER": "true",
        "ENVIRONMENT": "test"
    })


@pytest.fixture
def sample_recipe_document():
    """Sample recipe document for testing."""
    return {
        "id": "recipe123",
        "title": "Chocolate Chip Cookies",
        "description": "Delicious homemade chocolate chip cookies",
        "ingredients": [
            "2 cups all-purpose flour",
            "1 cup butter, softened",
            "3/4 cup granulated sugar",
            "3/4 cup packed brown sugar",
            "2 large eggs",
            "2 tsp vanilla extract",
            "1 tsp baking soda",
            "1 tsp salt",
            "2 cups chocolate chips"
        ],
        "instructions": "Mix ingredients and bake at 375°F for 10-12 minutes.",
        "cuisine": "American",
        "dietary_tags": ["vegetarian"],
        "needsEnrichment": True
    }


@pytest.fixture
def sample_recipe_documents(sample_recipe_document):
    """Multiple sample recipe documents."""
    return [
        sample_recipe_document,
        {
            "id": "recipe456",
            "title": "Pasta Carbonara",
            "description": "Classic Italian pasta dish",
            "ingredients": [
                "400g spaghetti",
                "200g pancetta",
                "4 large eggs",
                "100g parmesan cheese",
                "Salt and black pepper"
            ],
            "instructions": "Cook pasta, fry pancetta, mix with egg mixture.",
            "cuisine": "Italian",
            "dietary_tags": [],
            "needsEnrichment": True
        }
    ]


@pytest.fixture
def mock_search_client():
    """Mock Azure Search client."""
    mock = Mock()
    mock.search = Mock(return_value=[])
    mock.merge_or_upload_documents = Mock(return_value=[])
    mock.close = Mock()
    return mock


@pytest.fixture
def mock_metrics_client():
    """Mock metrics client."""
    mock = Mock()
    mock.track_duration = Mock()
    mock.track_count = Mock()
    mock.track_error = Mock()
    mock.track_api_call = Mock()
    mock.track_operation = Mock()
    return mock

