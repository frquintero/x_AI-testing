"""
Database Manager for xAI API Client

Handles SQLite database operations for storing and retrieving LLM responses.
"""

import sqlite3
import json
from typing import List, Dict, Optional, Any
from pathlib import Path


class DatabaseManager:
    """Manages SQLite database operations for LLM responses."""

    def __init__(self, db_path: str = "responses.db"):
        """Initialize database manager with database path."""
        self.db_path = Path(db_path)

    def init_db(self) -> None:
        """Initialize the database and create tables if they don't exist."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # Create main responses table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS llm_responses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query TEXT NOT NULL,
                    response_text TEXT NOT NULL,
                    total_tokens INTEGER,
                    input_tokens INTEGER,
                    output_tokens INTEGER,
                    reasoning_tokens INTEGER,
                    cached_tokens INTEGER,
                    prompt_image_tokens INTEGER,
                    model TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    response_id TEXT UNIQUE,
                    citations TEXT,
                    tool_usage TEXT
                )
            """)

            # Create FTS (Full-Text Search) virtual table for search functionality
            cursor.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS responses_fts USING fts5(
                    query, response_text, content=llm_responses,
                    content_rowid=id
                )
            """)

            # Create triggers to keep FTS table in sync
            cursor.execute("""
                CREATE TRIGGER IF NOT EXISTS responses_fts_insert AFTER INSERT ON llm_responses
                BEGIN
                    INSERT INTO responses_fts(rowid, query, response_text)
                    VALUES (new.id, new.query, new.response_text);
                END
            """)

            cursor.execute("""
                CREATE TRIGGER IF NOT EXISTS responses_fts_delete AFTER DELETE ON llm_responses
                BEGIN
                    DELETE FROM responses_fts WHERE rowid = old.id;
                END
            """)

            cursor.execute("""
                CREATE TRIGGER IF NOT EXISTS responses_fts_update AFTER UPDATE ON llm_responses
                BEGIN
                    UPDATE responses_fts SET query = new.query, response_text = new.response_text
                    WHERE rowid = new.id;
                END
            """)

            conn.commit()

    def save_response(self, query: str, response_obj: Any) -> int:
        """Save a response to the database.

        Args:
            query: The user's query string
            response_obj: The response object from xAI API

        Returns:
            The database ID of the saved response
        """
        # Extract data from response object
        response_text = self._extract_response_text(response_obj)
        usage = response_obj.usage if hasattr(response_obj, 'usage') else None
        model = getattr(response_obj, 'model', None)
        response_id = getattr(response_obj, 'id', None)
        citations = self._extract_citations(response_obj)
        tool_usage = self._extract_tool_usage(response_obj)

        # Extract token usage
        total_tokens = getattr(usage, 'total_tokens', None) if usage else None
        input_tokens = getattr(usage, 'input_tokens', None) if usage else None
        output_tokens = getattr(usage, 'output_tokens', None) if usage else None
        reasoning_tokens = getattr(usage, 'reasoning_tokens', None) if usage else None
        cached_tokens = getattr(usage, 'cached_prompt_text_tokens', None) if usage else None
        prompt_image_tokens = getattr(usage, 'prompt_image_tokens', None) if usage else None

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO llm_responses (
                    query, response_text, total_tokens, input_tokens, output_tokens,
                    reasoning_tokens, cached_tokens, prompt_image_tokens, model,
                    response_id, citations, tool_usage
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                query, response_text, total_tokens, input_tokens, output_tokens,
                reasoning_tokens, cached_tokens, prompt_image_tokens, model,
                response_id, citations, tool_usage
            ))

            response_db_id = cursor.lastrowid
            conn.commit()

            return response_db_id

    def get_response_by_id(self, response_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve a response by its database ID.

        Args:
            response_id: The database ID of the response

        Returns:
            Dictionary containing response data or None if not found
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row  # Enable column access by name
            cursor = conn.cursor()

            cursor.execute("""
                SELECT * FROM llm_responses WHERE id = ?
            """, (response_id,))

            row = cursor.fetchone()

            if row:
                return dict(row)
            return None

    def search_by_keywords(self, keywords: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Search responses by keywords in query and response text.

        Args:
            keywords: Keywords to search for
            limit: Maximum number of results to return

        Returns:
            List of matching response dictionaries
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            # Use FTS to search for keywords
            cursor.execute("""
                SELECT r.* FROM llm_responses r
                JOIN responses_fts fts ON r.id = fts.rowid
                WHERE responses_fts MATCH ?
                ORDER BY rank
                LIMIT ?
            """, (keywords, limit))

            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def get_recent_responses(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get the most recent responses.

        Args:
            limit: Maximum number of responses to return

        Returns:
            List of recent response dictionaries
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute("""
                SELECT * FROM llm_responses
                ORDER BY id DESC
                LIMIT ?
            """, (limit,))

            rows = cursor.fetchall()
            return [dict(row) for row in rows]


    def _extract_response_text(self, response_obj: Any) -> str:
        """Extract the main response text from the response object."""
        try:
            # Navigate through the response structure
            # The response has output as a list with reasoning and message items
            if hasattr(response_obj, 'output') and response_obj.output:
                # Find the message item (not reasoning)
                for item in response_obj.output:
                    if hasattr(item, 'type') and item.type == 'message':
                        if hasattr(item, 'content') and item.content:
                            for content_item in item.content:
                                if hasattr(content_item, 'text'):
                                    return content_item.text

            # Alternative: check if response has output_text directly
            if hasattr(response_obj, 'output_text'):
                return response_obj.output_text

            return str(response_obj)  # Fallback
        except Exception:
            return "Error extracting response text"

    def _extract_citations(self, response_obj: Any) -> Optional[str]:
        """Extract citations from the response object."""
        try:
            if hasattr(response_obj, 'citations') and response_obj.citations:
                return json.dumps(response_obj.citations)
            return None
        except Exception:
            return None

    def _extract_tool_usage(self, response_obj: Any) -> Optional[str]:
        """Extract tool usage statistics from the response object."""
        try:
            if hasattr(response_obj, 'server_side_tool_usage') and response_obj.server_side_tool_usage:
                return json.dumps(dict(response_obj.server_side_tool_usage))
            return None
        except Exception:
            return None


# Convenience function for getting database manager instance
def get_db_manager(db_path: str = "responses.db") -> DatabaseManager:
    """Get a database manager instance."""
    return DatabaseManager(db_path)
