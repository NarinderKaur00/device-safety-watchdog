"""
Tools the agents can call (genuine LLM function-calling).

Each tool has a SCHEMA (what the LLM sees) and a Python implementation (what
actually runs). The Investigator agent is given these tools and the LLM itself
decides which to call and with what arguments.
"""
from __future__ import annotations

from typing import Any

SEARCH_RECALLS_SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_recalls",
        "description": "Search the FDA recall database for recalls relevant to a device. "
                       "Call this with a focused query such as the device name and manufacturer.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "what to search for, e.g. 'Baxter infusion pump'"},
            },
            "required": ["query"],
        },
    },
}

ADVERSE_EVENTS_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_adverse_event_trend",
        "description": "Get the recent trend of FDA adverse-event (injury/malfunction) reports "
                       "for a device, to see if problems are rising.",
        "parameters": {
            "type": "object",
            "properties": {
                "device_name": {"type": "string"},
                "manufacturer": {"type": "string"},
            },
            "required": ["device_name", "manufacturer"],
        },
    },
}


def get_adverse_event_trend(device_name: str, manufacturer: str, model: str = "") -> dict[str, Any]:
    """Tool impl: return the ML early-warning summary for a device."""
    from src.ml.early_warning import predict_device
    res = predict_device({"device_name": device_name, "manufacturer": manufacturer, "model": model})
    return {
        "trend_status": res["status"],
        "early_warning_score": res["early_warning_score"],
        "total_reports": res["total_reports"],
        "recent_change_pct": res["recent_change_pct"],
    }
