import os
import json
from business.settings_service import settings # adjust if your settings file is elsewhere


def load_usage():
    """Load guest usage data from JSON file."""
    if not os.path.exists(settings.USAGE_FILE):
        return {}

    with open(settings.USAGE_FILE, "r") as f:
        return json.load(f)


def save_usage(data):
    """Save guest usage data to JSON file."""
    with open(settings.USAGE_FILE, "w") as f:
        json.dump(data, f, indent=4)


def check_limit(email):
    """
    Check how many times a guest email has used the system.
    Example limit = 5.
    """
    usage_data = load_usage()

    if email not in usage_data:
        usage_data[email] = 0

    if usage_data[email] >= 5:
        return {"allowed": False, "message": "Guest usage limit reached."}

    usage_data[email] += 1
    save_usage(usage_data)

    return {"allowed": True, "usage": usage_data[email]}