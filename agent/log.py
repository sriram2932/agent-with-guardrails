"""Append-only log for every tool call, allowed or blocked."""

import json
import os
from datetime import datetime, timezone


def log_tool_call(log_path, tool, arguments, allowed, reason=None):
    """Append one JSON line for a tool call. Creates the folder if needed."""
    folder = os.path.dirname(os.path.abspath(log_path))
    os.makedirs(folder, exist_ok=True)
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "tool": tool,
        "arguments": arguments,
        "allowed": allowed,
        "reason": reason,
    }
    with open(log_path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry) + "\n")
    return entry
