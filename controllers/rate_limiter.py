from datetime import datetime, timedelta, timezone

# Match the import style of other Cloud Function files
from controllers.auth import db, AuthError, firestore
try:
    from controllers.audit_logger import log_security_event
except ImportError:
    def log_security_event(*args, **kwargs): pass # No-op if logger not found

def rate_limit_check(uid: str, endpoint: str, limit: int, period: timedelta):
    """
    [GROUP C] Checks and updates a user's request rate using Firestore.
    This is a server-side mechanism to prevent abuse from authenticated users.

    Args:
        uid: The user's unique ID.
        endpoint: A name for the endpoint being protected (e.g., 'create_class').
        limit: The number of allowed requests in the period.
        period: The time window for the limit (a timedelta object).

    Raises:
        AuthError: If the rate limit is exceeded, with status_code 429.
    """
    doc_ref = db.collection('rate_limits').document(f"{uid}_{endpoint}")
    now = datetime.now(timezone.utc)

    @firestore.transactional
    def _update_in_transaction(transaction):
        snapshot = doc_ref.get(transaction=transaction)
        
        if not snapshot.exists:
            # First request in a new window
            transaction.set(doc_ref, {
                'count': 1,
                'window_start': now
            })
            return True, now
        
        data = snapshot.to_dict()
        window_start = data.get('window_start')
        count = data.get('count', 0)

        # If window has expired, reset it
        if now > window_start + period:
            transaction.update(doc_ref, {
                'count': 1,
                'window_start': now
            })
            return True, now
        
        # If within window, check limit
        if count >= limit:
            # Deny request
            return False, window_start
        else:
            # Allow and increment
            transaction.update(doc_ref, {'count': firestore.Increment(1)})
            return True, window_start

    is_allowed, window_start_from_db = _update_in_transaction(db.transaction())

    if not is_allowed:
        # [GROUP H] Log the rate limit trigger event
        log_security_event(
            event_type='RATE_LIMIT_TRIGGERED',
            details={
                'uid': uid,
                'endpoint': endpoint,
                'limit': limit,
                'period_seconds': period.total_seconds()
            },
            severity='NOTICE' # Use NOTICE or INFO as this is expected behavior
        )
        retry_after = (window_start_from_db + period - now).total_seconds()
        # Ensure retry_after is not negative and at least 1 second
        retry_after = max(1, int(retry_after) + 1)
        
        headers = {'Retry-After': str(retry_after)}
        raise AuthError(
            f"Rate limit exceeded. Try again in {retry_after} seconds.", 
            status_code=429,
            headers=headers
        )
