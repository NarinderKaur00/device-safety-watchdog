"""
MCP server — exposes the Device Safety Watchdog as tools any AI assistant can call.

This turns your project into a tool in the AI ecosystem: connect it to Claude
Desktop (or any MCP client) and the assistant can look up medical-device recalls,
run safety checks, and read the fleet status by calling these tools itself.

Run (stdio):  python mcp_server.py

Claude Desktop config (claude_desktop_config.json):
{
  "mcpServers": {
    "device-safety-watchdog": {
      "command": "python",
      "args": ["C:/Users/HP/Downloads/msb2/device-safety-watchdog/mcp_server.py"]
    }
  }
}
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("device-safety-watchdog")


@mcp.tool()
def search_recalls(query: str) -> list[dict]:
    """Search the FDA recall database for recalls relevant to a device or query."""
    from src.rag.vector_store import search
    hits = search(query, limit=5)
    return [{"recall_number": r.get("recall_number"), "product": r.get("product", "")[:90],
             "manufacturer": r.get("firm", ""), "classification": r.get("classification"),
             "status": r.get("status"), "reason": r.get("reason", "")[:200]} for r in hits]


@mcp.tool()
def check_device(device_name: str, manufacturer: str, model: str = "") -> dict:
    """Run a full safety check for a device and return the verdict with cited evidence."""
    from src.eval.benchmark import quick_state
    state = quick_state({"device_name": device_name, "manufacturer": manufacturer, "model": model})
    return {"action": state["decision"]["action"], "alert": state["decision"]["alert"],
            "risk_level": state["risk"]["level"], "reason": state["risk"]["reason"],
            "citations": state["decision"]["citations"]}


@mcp.tool()
def get_fleet_status() -> dict:
    """Return the hospital's overall device safety status (counts of alert/monitor/clear)."""
    from src import db
    fleet = db.fleet_latest()
    alert = sum(1 for v in fleet.values() if v.get("alert"))
    monitor = sum(1 for v in fleet.values() if v.get("action") == "Monitor")
    return {"total_devices": len(fleet), "alerts": alert, "monitor": monitor,
            "clear": len(fleet) - alert - monitor}


@mcp.tool()
def get_adverse_event_trend(device_name: str, manufacturer: str) -> dict:
    """Get the ML early-warning trend of FDA injury reports for a device."""
    from src.ml.early_warning import predict_device
    res = predict_device({"device_name": device_name, "manufacturer": manufacturer})
    return {"trend_status": res["status"], "early_warning_score": res["early_warning_score"],
            "total_reports": res["total_reports"], "recent_change_pct": res["recent_change_pct"]}


if __name__ == "__main__":
    mcp.run()
