"""
openFDA client — fetches REAL medical-device recall data from the FDA.

Docs: https://open.fda.gov/apis/device/enforcement/

This module has no AI in it. Its only job is to reliably pull real recall
records from the FDA and hand back clean Python dictionaries that the rest of
the system (RAG + agents) can use.
"""
from __future__ import annotations

import time
from typing import Any

import requests

import config


class OpenFDAError(RuntimeError):
    """Raised when the FDA API cannot be reached or returns an error."""


def _get(url: str, params: dict[str, Any], retries: int = 3) -> dict[str, Any]:
    """Call the FDA API with simple retry/backoff and return parsed JSON."""
    if config.OPENFDA_API_KEY:                       # optional higher rate limit
        params = {**params, "api_key": config.OPENFDA_API_KEY}
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, params=params, timeout=30)
            # 404 = no matches; 4xx (e.g. 400 from odd characters in a firm name)
            # = a query that can't return results — treat both as "nothing found".
            if 400 <= resp.status_code < 500:
                return {"results": [], "meta": {"results": {"total": 0}}}
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as exc:
            if attempt == retries:
                raise OpenFDAError(f"FDA API request failed: {exc}") from exc
            time.sleep(2 * attempt)  # back off, then retry
    return {"results": []}


def _simplify(record: dict[str, Any]) -> dict[str, Any]:
    """Keep only the fields we care about, with safe defaults."""
    return {
        "recall_number": record.get("recall_number", ""),
        "product": record.get("product_description", "").strip(),
        "firm": record.get("recalling_firm", "").strip(),
        "reason": record.get("reason_for_recall", "").strip(),
        # Classification: "Class I" (most serious) ... "Class III" (least).
        "classification": record.get("classification", ""),
        "status": record.get("status", ""),
        "recall_date": record.get("recall_initiation_date", ""),
        "distribution": record.get("distribution_pattern", "").strip(),
        "code_info": record.get("code_info", "").strip(),  # lot/serial numbers
    }


def search_recalls(
    term: str,
    field: str = "product_description",
    limit: int = config.MAX_RECORDS_PER_REQUEST,
) -> list[dict[str, Any]]:
    """
    Search FDA device recalls.

    Args:
        term:  what to look for, e.g. "drill" or "Stryker".
        field: which field to search — "product_description" or "recalling_firm".
        limit: max records to return (openFDA allows up to 1000 w/o a key).

    Returns:
        A list of simplified recall dicts (possibly empty).
    """
    # openFDA search syntax, e.g.  product_description:"drill"
    params = {"search": f'{field}:"{term}"', "limit": min(limit, 1000)}
    data = _get(config.RECALL_ENDPOINT, params)
    return [_simplify(r) for r in data.get("results", [])]


def fetch_recent_recalls(limit: int = config.MAX_RECORDS_PER_REQUEST) -> list[dict[str, Any]]:
    """Fetch the most recent device recalls overall (no search term)."""
    params = {"sort": "recall_initiation_date:desc", "limit": min(limit, 1000)}
    data = _get(config.RECALL_ENDPOINT, params)
    return [_simplify(r) for r in data.get("results", [])]


if __name__ == "__main__":
    # Quick manual check: print a couple of recent recalls.
    print("Fetching 3 recent FDA device recalls as a connectivity test...\n")
    for rec in fetch_recent_recalls(limit=3):
        print(f"- [{rec['classification']}] {rec['product'][:70]}")
        print(f"    firm: {rec['firm']}  date: {rec['recall_date']}")
