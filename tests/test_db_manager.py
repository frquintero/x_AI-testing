"""
Tests for the database manager module.
"""

import pytest
import tempfile
import os
from pathlib import Path
from src.database.db_manager import DatabaseManager


class TestDatabaseManager:
    """Test cases for DatabaseManager class."""

    def setup_method(self):
        """Set up test fixtures."""
        # Create a temporary database file
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db.close()
        self.db_path = self.temp_db.name
        self.db_manager = DatabaseManager(self.db_path)

    def teardown_method(self):
        """Clean up test fixtures."""
        if os.path.exists(self.db_path):
            os.unlink(self.db_path)

    def test_init_db_creates_tables(self):
        """Test that init_db creates the required tables."""
        self.db_manager.init_db()

        # Check that tables exist
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Check main table
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='llm_responses'")
        assert cursor.fetchone() is not None

        # Check FTS table
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='responses_fts'")
        assert cursor.fetchone() is not None

        conn.close()

    def test_save_and_retrieve_response(self):
        """Test saving and retrieving a response."""
        self.db_manager.init_db()

        # Create a mock response object
        class MockResponse:
            def __init__(self):
                self.id = "test-response-id"
                self.model = "test-model"
                self.usage = MockUsage()

        class MockUsage:
            def __init__(self):
                self.total_tokens = 100
                self.input_tokens = 50
                self.output_tokens = 50

        mock_response = MockResponse()

        # Save response
        db_id = self.db_manager.save_response("Test query", mock_response)
        assert db_id == 1

        # Retrieve response
        result = self.db_manager.get_response_by_id(db_id)
        assert result is not None
        assert result['query'] == "Test query"
        assert result['response_id'] == "test-response-id"
        assert result['total_tokens'] == 100

    def test_search_functionality(self):
        """Test full-text search functionality."""
        self.db_manager.init_db()

        # Add some test responses
        class MockResponse:
            def __init__(self, response_id):
                self.id = response_id
                self.model = "test-model"

        self.db_manager.save_response("What is Python?", MockResponse("resp1"))
        self.db_manager.save_response("What is Java?", MockResponse("resp2"))
        self.db_manager.save_response("Python programming", MockResponse("resp3"))

        # Search for "Python"
        results = self.db_manager.search_by_keywords("Python")
        assert len(results) == 2  # Should find 2 responses with "Python"

        # Search for "Java"
        results = self.db_manager.search_by_keywords("Java")
        assert len(results) == 1

        # Search for non-existent term
        results = self.db_manager.search_by_keywords("nonexistent")
        assert len(results) == 0

    def test_recent_responses(self):
        """Test retrieving recent responses."""
        self.db_manager.init_db()

        class MockResponse:
            def __init__(self, response_id):
                self.id = response_id

        # Add responses with small delays to ensure different timestamps
        import time
        self.db_manager.save_response("Query 1", MockResponse("resp1"))
        time.sleep(0.01)  # Small delay
        self.db_manager.save_response("Query 2", MockResponse("resp2"))
        time.sleep(0.01)  # Small delay
        self.db_manager.save_response("Query 3", MockResponse("resp3"))

        # Get recent responses
        recent = self.db_manager.get_recent_responses(2)
        assert len(recent) == 2

        # Check that we got the 2 most recent (order may vary due to timing)
        queries = {r['query'] for r in recent}
        assert "Query 2" in queries
        assert "Query 3" in queries


if __name__ == "__main__":
    pytest.main([__file__])
