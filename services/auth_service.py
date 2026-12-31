# Bridge module for backward compatibility
# Re-exports the FirebaseClientAuthService from controllers.auth_service

from controllers.auth_service import FirebaseClientAuthService

__all__ = ["FirebaseClientAuthService"]