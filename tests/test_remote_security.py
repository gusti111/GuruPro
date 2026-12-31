import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from backend.remote_command_handler import process_command, CommandError

class RemoteSecurityTests(unittest.TestCase):

    def test_valid_navigate_command(self):
        """GROUP E/F: Test a valid 'navigate' command is processed correctly."""
        result = process_command("navigate", {"index": 0})
        self.assertEqual(result, "buka_dashboard")
        
        result = process_command("navigate", {"index": 1})
        self.assertEqual(result, "buka_kelas")

    def test_unknown_command_is_rejected(self):
        """GROUP E/F: Test that a command not in the allowlist is rejected."""
        with self.assertRaisesRegex(CommandError, "Unknown command: 'delete_everything'"):
            process_command("delete_everything", {})

    def test_navigate_with_invalid_parameter_type(self):
        """GROUP E/F: Test that a command with wrong parameter type is rejected."""
        with self.assertRaisesRegex(CommandError, "Invalid navigation index: abc"):
            process_command("navigate", {"index": "abc"})

    def test_navigate_with_out_of_bounds_index(self):
        """GROUP E/F: Test that a command with out-of-bounds parameter is rejected."""
        with self.assertRaisesRegex(CommandError, "Navigation to index 99 is not supported"):
            process_command("navigate", {"index": 99})

    def test_command_with_missing_parameters(self):
        """GROUP E/F: Test that a command with missing required parameters is rejected."""
        with self.assertRaisesRegex(CommandError, "Parameter 'index' is required"):
            process_command("navigate", {})

    def test_valid_rename_device_command(self):
        """GROUP E/F: Test a valid 'rename_device' command."""
        result = process_command("rename_device", {"name": "My Phone"})
        self.assertEqual(result, {"custom_name": "My Phone"})

    def test_rename_device_with_empty_name(self):
        """GROUP E/F: Test that renaming to an empty string is rejected."""
        with self.assertRaisesRegex(CommandError, "must be a non-empty string"):
            process_command("rename_device", {"name": ""})

    def test_rename_device_with_oversized_name(self):
        """GROUP F: Test that oversized input is rejected by validation."""
        long_name = "a" * 51
        with self.assertRaisesRegex(CommandError, "must be a non-empty string up to 50 characters"):
            process_command("rename_device", {"name": long_name})

    def test_command_injection_attempt_in_parameter(self):
        """GROUP E/F: Test that malicious-looking strings are handled by validation."""
        # Our current validation for 'name' is a simple length check, which is sufficient
        # as the name is never executed. This test confirms it passes validation but
        # would be caught by other layers if it were used unsafely.
        result = process_command("rename_device", {"name": "My Phone; rm -rf /"})
        self.assertEqual(result, {"custom_name": "My Phone; rm -rf /"})

if __name__ == "__main__":
    unittest.main()