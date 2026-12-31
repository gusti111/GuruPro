# Bridge module for backward compatibility
# Re-exports the API client from backend.api_client

from backend.api_client import api_client, APIError

__all__ = ["api_client", "APIError"]