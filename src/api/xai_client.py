"""
xAI API Client

Handles all interactions with the xAI API, including authentication and response handling.
"""

import os
from typing import Dict, List, Any, Optional
from openai import OpenAI


class XAIClient:
    """Client for interacting with xAI's API."""

    def __init__(self, api_key: Optional[str] = None):
        """Initialize the xAI client.

        Args:
            api_key: xAI API key. If None, reads from XAI_API_KEY environment variable.
        """
        self.api_key = api_key or os.getenv("XAI_API_KEY")
        if not self.api_key:
            raise ValueError("xAI API key not provided. Set XAI_API_KEY environment variable or pass api_key parameter.")

        self.client = OpenAI(
            api_key=self.api_key,
            base_url="https://api.x.ai/v1",
        )

    def query(self, user_query: str, tools: Optional[List[Dict[str, Any]]] = None) -> Any:
        """Send a query to xAI's API.

        Args:
            user_query: The user's question or prompt
            tools: Optional list of tools to use (e.g., web_search)

        Returns:
            The response object from xAI API

        Raises:
            ValueError: If user_query is empty
            Exception: For API-related errors
        """
        if not user_query or not user_query.strip():
            raise ValueError("Query cannot be empty")

        if tools is None:
            tools = [{"type": "web_search"}]

        try:
            response = self.client.responses.create(
                model="grok-4-fast",
                input=[
                    {
                        "role": "user",
                        "content": user_query.strip(),
                    },
                ],
                tools=tools,
            )
            return response
        except Exception as e:
            raise Exception(f"xAI API error: {str(e)}") from e

    def get_response_text(self, response_obj: Any) -> str:
        """Extract the main text content from a response object.

        Args:
            response_obj: Response object from xAI API

        Returns:
            The text content of the response
        """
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
        except Exception as e:
            return f"Error extracting response text: {e}"

    def get_usage_stats(self, response_obj: Any) -> Dict[str, Any]:
        """Extract usage statistics from a response object.

        Args:
            response_obj: Response object from xAI API

        Returns:
            Dictionary with usage statistics
        """
        usage = {}
        if hasattr(response_obj, 'usage'):
            usage_obj = response_obj.usage
            usage = {
                'total_tokens': getattr(usage_obj, 'total_tokens', None),
                'input_tokens': getattr(usage_obj, 'input_tokens', None),
                'output_tokens': getattr(usage_obj, 'output_tokens', None),
                'reasoning_tokens': getattr(usage_obj, 'reasoning_tokens', None),
                'cached_tokens': getattr(usage_obj, 'cached_prompt_text_tokens', None),
                'image_tokens': getattr(usage_obj, 'prompt_image_tokens', None),
            }
        return usage

    def get_citations(self, response_obj: Any) -> List[str]:
        """Extract citations from a response object.

        Args:
            response_obj: Response object from xAI API

        Returns:
            List of citation URLs
        """
        if hasattr(response_obj, 'citations'):
            return response_obj.citations or []
        return []

    def get_tool_usage(self, response_obj: Any) -> Dict[str, Any]:
        """Extract tool usage statistics from a response object.

        Args:
            response_obj: Response object from xAI API

        Returns:
            Dictionary with tool usage statistics
        """
        if hasattr(response_obj, 'server_side_tool_usage'):
            return dict(response_obj.server_side_tool_usage) or {}
        return {}


# Convenience function for getting xAI client instance
def get_xai_client(api_key: Optional[str] = None) -> XAIClient:
    """Get an xAI client instance."""
    return XAIClient(api_key)
