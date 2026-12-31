"""
GROUP E & F: Centralized Remote Command Security Handler.

This module enforces a strict allowlist for all remote commands and validates
their parameters before they are processed. This is the primary security
boundary against arbitrary command execution and malicious input.
"""

class CommandError(ValueError):
    """Custom exception for invalid commands or parameters."""
    pass

def _validate_navigate(params):
    """Validates parameters for the 'navigate' command."""
    if not isinstance(params, dict) or 'index' not in params:
        raise CommandError("Parameter 'index' is required for navigate command.")
    
    index = params['index']
    if isinstance(index, bool) or not isinstance(index, int):
        raise CommandError(f"Invalid navigation index: {index}. Must be an integer.")
    
    # The command to be written to the DB is different from the request.
    # We map the index to a safe, known command name.
    nav_map = {0: "buka_dashboard", 1: "buka_kelas"}
    if index not in nav_map:
        raise CommandError(f"Navigation to index {index} is not supported.")
        
    return nav_map[index]

def _validate_rename_device(params):
    """Validates parameters for the 'rename_device' command."""
    if not isinstance(params, dict) or 'name' not in params:
        raise CommandError("Parameter 'name' is required for rename_device command.")
    
    name = params['name']
    if not isinstance(name, str) or not (0 < len(name) <= 50):
        raise CommandError("Device name must be a non-empty string up to 50 characters.")
    
    # Return the validated data to be written to the DB
    return {"custom_name": name}

# --- COMMAND ALLOWLIST ---
# This dictionary is the core of the security model.
# Only commands defined here are permitted.
COMMAND_ALLOWLIST = {
    "navigate": _validate_navigate,
    "rename_device": _validate_rename_device,
}

def process_command(command_name: str, params: dict):
    """Processes a remote command against the allowlist and returns the DB update payload."""
    if command_name not in COMMAND_ALLOWLIST:
        raise CommandError(f"Unknown command: '{command_name}'. Operation denied.")
    
    handler = COMMAND_ALLOWLIST[command_name]
    return handler(params)