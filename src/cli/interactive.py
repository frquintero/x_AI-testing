"""
Interactive CLI for xAI API Client

Provides an interactive command-line interface for querying xAI's API
and managing response history.
"""

import argparse
from typing import Optional, Any
from ..api.xai_client import XAIClient
from ..database.db_manager import DatabaseManager


class CLI:
    """Command-line interface for the xAI API client."""

    def __init__(self, xai_client: XAIClient, db_manager: DatabaseManager, show_json: bool = False):
        """Initialize the CLI.

        Args:
            xai_client: Configured XAI client instance
            db_manager: Database manager instance
            show_json: Whether to show full JSON responses
        """
        self.xai_client = xai_client
        self.db_manager = db_manager
        self.show_json = show_json

    def run_interactive(self) -> None:
        """Run the interactive query loop."""
        print("Welcome to xAI API Client!")
        print("Type your questions to query the AI, or use commands:")
        print("  /help          - Show available commands")
        print("  /search <text> - Search previous responses")
        print("  /recent        - Show recent responses")
        print("  /response <id> - Show response by ID")
        print("  quit           - Exit the application")
        print("-" * 50)

        while True:
            try:
                user_query = input("\nEnter your question (or 'quit' to exit): ").strip()

                if user_query.lower() == 'quit':
                    print("Goodbye!")
                    break

                if not user_query:
                    print("Please enter a valid question.")
                    continue

                # Check for special commands
                if user_query.startswith('/'):
                    self._handle_command(user_query[1:])
                else:
                    self._handle_query(user_query)

            except KeyboardInterrupt:
                print("\nGoodbye!")
                break
            except Exception as e:
                print(f"Error: {e}")

    def _handle_query(self, query: str) -> None:
        """Handle a single query.

        Args:
            query: The user's question
        """
        print(f"\nQuerying xAI API with: '{query}'\n")

        try:
            # Get response from xAI API
            response = self.xai_client.query(query)

            # Extract and display response text
            response_text = self.xai_client.get_response_text(response)
            print("Response:")
            print(response_text)
            print("\n" + "="*50 + "\n")

            # Save to database
            db_id = self.db_manager.save_response(query, response)
            print(f"Response saved to database (ID: {db_id})")

            # Show full JSON if requested
            if self.show_json:
                import json
                print("Full JSON Response:")
                print(json.dumps(response.model_dump(), indent=2))
                print("\n" + "="*50 + "\n")

        except Exception as e:
            print(f"Query failed: {e}")

    def _handle_command(self, command: str) -> None:
        """Handle special commands.

        Args:
            command: The command string (without the leading /)
        """
        parts = command.strip().split()
        cmd = parts[0].lower() if parts else ""

        if cmd == "search" and len(parts) > 1:
            keywords = " ".join(parts[1:])
            self.search_responses(keywords)
        elif cmd == "recent":
            limit = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 5
            self.show_recent_responses(limit)
        elif cmd == "help":
            self._show_help()
        elif cmd == "stats":
            self._show_stats()
        elif cmd == "response" and len(parts) > 1 and parts[1].isdigit():
            response_id = int(parts[1])
            self.show_response(response_id)
        elif cmd.startswith("id/") and len(cmd) > 3:
            try:
                response_id = int(cmd[3:])
                self.show_response_details(response_id)
            except ValueError:
                print("Invalid ID format. Use: /id/<number>")
        else:
            print(f"Unknown command: {cmd}")
            print("Type /help for available commands.")

    def _show_help(self) -> None:
        """Show available commands."""
        print("\n" + "="*50)
        print("Available Commands:")
        print("="*50)
        print("/search <keywords>    - Search responses by keywords")
        print("/recent [limit]       - Show recent responses (default: 5)")
        print("/response <id>        - Show the LLM response for a specific ID")
        print("/id/<number>          - Show details for specific response ID")
        print("/stats                 - Show database statistics")
        print("/help                  - Show this help message")
        print("="*50)
        print("Or just type your question to query the AI!")

    def _show_stats(self) -> None:
        """Show database statistics."""
        try:
            # Get total count
            import sqlite3
            conn = sqlite3.connect(str(self.db_manager.db_path))
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM llm_responses")
            total_responses = cursor.fetchone()[0]

            # Get date range
            cursor.execute("SELECT MIN(created_at), MAX(created_at) FROM llm_responses")
            date_range = cursor.fetchone()

            # Get model usage stats
            cursor.execute("SELECT model, COUNT(*) FROM llm_responses GROUP BY model")
            model_stats = cursor.fetchall()

            conn.close()

            print("\n" + "="*50)
            print("Database Statistics:")
            print("="*50)
            print(f"Total responses: {total_responses}")
            if date_range[0]:
                print(f"Date range: {date_range[0]} to {date_range[1]}")

            if model_stats:
                print("Model usage:")
                for model, count in model_stats:
                    print(f"  {model or 'Unknown'}: {count}")

            print(f"Database file: {self.db_manager.db_path}")
            print("="*50)

        except Exception as e:
            print(f"Error retrieving statistics: {e}")

    def search_responses(self, keywords: str, limit: int = 10) -> None:
        """Search responses in the database.

        Args:
            keywords: Keywords to search for
            limit: Maximum number of results
        """
        try:
            results = self.db_manager.search_by_keywords(keywords, limit)

            if not results:
                print(f"No responses found for keywords: '{keywords}'")
                return

            print(f"\nFound {len(results)} response(s) for keywords: '{keywords}'\n")

            for i, result in enumerate(results, 1):
                print(f"{i}. ID: {result['id']} | Query: {result['query'][:50]}...")
                print(f"   Response: {result['response_text'][:100]}...")
                print(f"   Date: {result['created_at']}")
                print("-" * 50)

        except Exception as e:
            print(f"Search failed: {e}")

    def show_recent_responses(self, limit: int = 10) -> None:
        """Show recent responses.

        Args:
            limit: Number of recent responses to show
        """
        try:
            results = self.db_manager.get_recent_responses(limit)

            if not results:
                print("No responses found in database.")
                return

            print(f"\nRecent {len(results)} response(s):\n")

            for result in results:
                print(f"ID: {result['id']} | Query: {result['query'][:50]}...")
                print(f"Response: {result['response_text'][:100]}...")
                print(f"Date: {result['created_at']}")
                if result['total_tokens']:
                    print(f"Tokens: {result['total_tokens']}")
                print("-" * 50)

        except Exception as e:
            print(f"Failed to retrieve recent responses: {e}")

    def show_response_details(self, response_id: int) -> None:
        """Show detailed information for a specific response.

        Args:
            response_id: Database ID of the response
        """
        try:
            result = self.db_manager.get_response_by_id(response_id)

            if not result:
                print(f"No response found with ID: {response_id}")
                return

            print(f"\nResponse Details (ID: {response_id}):\n")
            for key, value in result.items():
                if key == 'citations' and value:
                    import json
                    citations = json.loads(value)
                    print(f"{key}: {citations}")
                elif key == 'tool_usage' and value:
                    import json
                    tool_usage = json.loads(value)
                    print(f"{key}: {tool_usage}")
                else:
                    print(f"{key}: {value}")

        except Exception as e:
            print(f"Failed to retrieve response details: {e}")

    def show_response(self, response_id: int) -> None:
        """Show the LLM response for a specific response ID.

        Args:
            response_id: Database ID of the response
        """
        try:
            result = self.db_manager.get_response_by_id(response_id)

            if not result:
                print(f"No response found with ID: {response_id}")
                return

            print(f"\nResponse (ID: {response_id}):\n")
            print(result.get('response_text', "No response text available"))

        except Exception as e:
            print(f"Failed to retrieve response: {e}")


def create_cli_from_args(args: argparse.Namespace) -> CLI:
    """Create a CLI instance from command-line arguments.

    Args:
        args: Parsed command-line arguments

    Returns:
        Configured CLI instance
    """
    xai_client = XAIClient()
    db_manager = DatabaseManager()
    db_manager.init_db()  # Ensure database is initialized

    return CLI(xai_client, db_manager, show_json=getattr(args, 'json', False))
