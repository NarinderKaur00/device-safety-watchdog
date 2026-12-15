"""
Fetch FDA ADVERSE-EVENT reports over time (the data the ML layer learns from).

A "recall" is the FDA officially declaring a device dangerous — that is the PAST.
"Adverse events" are the individual injury/malfunction reports hospitals and
makers file — these pile up BEFORE a recall. If those reports are trending up for
a device, that is an early warning sign. This module pulls those reports as a
monthly time-series so the ML layer can spot a rising trend.

Source: openFDA device event endpoint (MAUDE). Public, no key needed for light use.
"""
from __future__ import annotations

import time
from typing import Any

import requests

import config


def _fetch_counts(term: str, field: str) -> list[dict[str, Any]]:
    """
    Ask openFDA for a histogram of report counts over time for a search term.
    Returns a list like [{"time": "20200115", "count": 3}, ...] (daily).
    """
    params = {"search": f'{field}:"{term}"', "count": "date_received"}
    if config.OPENFDA_API_KEY:                       # optional higher rate limit
        params["api_key"] = config.OPENFDA_API_KEY
    for attempt in range(1, 4):
        try:
            resp = requests.get(config.EVENT_ENDPOINT, params=params, timeout=30)
            if resp.status_code == 404:  # no matches
                return []
            resp.raise_for_status()
            return resp.json().get("results", [])
        except requests.RequestException:
            if attempt == 3:
                return []
            time.sleep(2 * attempt)
    return []


def fetch_monthly_events(device: dict[str, str]) -> list[dict[str, Any]]:
    """
    Get a MONTHLY time-series of adverse-event reports for one device.

    We try the most specific identifier first (model/brand), then the generic
    device name, then the manufacturer — whichever returns data.

    Returns: [{"month": "2020-01", "count": 12}, ...] sorted by month.
    """
    attempts = [
        (device.get("model"), "device.brand_name"),
        (device.get("device_name"), "device.generic_name"),
        (device.get("manufacturer"), "device.manufacturer_d_name"),
    ]

    daily: list[dict[str, Any]] = []
    for term, field in attempts:
        if not term:
            continue
        daily = _fetch_counts(term, field)
        if daily:
            break

    # Aggregate daily counts (YYYYMMDD) into months (YYYY-MM).
    monthly: dict[str, int] = {}
    for item in daily:
        t = str(item.get("time", ""))
        if len(t) >= 6:
            ym = f"{t[:4]}-{t[4:6]}"
            monthly[ym] = monthly.get(ym, 0) + int(item.get("count", 0))

    return [{"month": m, "count": c} for m, c in sorted(monthly.items())]


if __name__ == "__main__":
    sample = {"device_name": "Infusion Pump", "manufacturer": "Baxter",
              "model": "Sigma Spectrum"}
    series = fetch_monthly_events(sample)
    print(f"Months of data: {len(series)}")
    for row in series[-6:]:
        print(f"  {row['month']}: {row['count']} reports")
