from controllers.auth import db, AuthError
try:
    from controllers.audit_logger import log_security_event
except ImportError:
    def log_security_event(*args, **kwargs): pass # No-op if logger not found

class PermissionDeniedError(AuthError):
    def __init__(self, message="Permission denied.", status_code=403):
        super().__init__(message, status_code)

class ResourceNotFoundError(AuthError):
    def __init__(self, message="Resource not found.", status_code=404):
        super().__init__(message, status_code)

def assert_resource_owner(collection_name: str, doc_id: str, authenticated_uid: str):
    """
    Asserts that the authenticated user is the owner of the resource.
    Returns the resource data if successful.
    """
    if not doc_id:
        raise ResourceNotFoundError(f"Resource ID for '{collection_name}' is missing.")

    doc_ref = db.collection(collection_name).document(doc_id)
    doc = doc_ref.get()
    
    if not doc.exists:
        raise ResourceNotFoundError(f"Resource '{doc_id}' in '{collection_name}' not found.")
    
    resource_data = doc.to_dict()
    owner_uid = resource_data.get('owner_uid')
    
    if not owner_uid or owner_uid != authenticated_uid:
        # [GROUP H] Log the authorization failure event
        log_security_event(
            event_type='PERMISSION_DENIED',
            details={
                'resource_collection': collection_name,
                'resource_id': doc_id,
                'claimed_owner_uid': owner_uid,
                'accessor_uid': authenticated_uid
            },
            severity='WARNING'
        )
        raise PermissionDeniedError(f"Access denied. User is not the owner of resource '{doc_id}'.")
    
    resource_data['id'] = doc.id # Add document ID to data
    return resource_data

# Specific helpers for clarity
def assert_class_owner(class_id: str, authenticated_uid: str):
    return assert_resource_owner('kelas', class_id, authenticated_uid)

def assert_remote_session_owner(session_id: str, authenticated_uid: str):
    return assert_resource_owner('remote_sessions', session_id, authenticated_uid)
