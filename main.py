"""
xAI API Client - Main Entry Point

Orchestrates the modular components for xAI API interaction,
database storage, and command-line interface.

Usage:
    python main.py [--json]

Options:
    --json    Show full JSON response in addition to text output
"""

import argparse
from dotenv import load_dotenv
from src.cli.interactive import create_cli_from_args


def main():
    """Main entry point for the xAI API client."""
    # Load environment variables
    load_dotenv()

    # Parse command-line arguments
    parser = argparse.ArgumentParser(description="xAI API Client with database storage")
    parser.add_argument('--json', action='store_true',
                       help='Show full JSON response in addition to text output')
    args = parser.parse_args()

    # Create and run CLI
    try:
        cli = create_cli_from_args(args)
        cli.run_interactive()
    except KeyboardInterrupt:
        print("\nGoodbye!")
    except Exception as e:
        print(f"Error: {e}")
        return 1

    return 0


if __name__ == "__main__":
    exit(main())