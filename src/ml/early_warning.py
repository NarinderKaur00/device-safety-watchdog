"""
The EARLY-WARNING ML layer.

Goal: predict that a device is becoming dangerous BEFORE an official recall, by
learning from the trend in its FDA adverse-event reports.

Two machine-learning techniques (both scikit-learn):
  1. Linear Regression  -> is the number of reports trending UP over time?
  2. Isolation Forest    -> which months are unusual spikes (anomalies)?

We combine them into an "early-warning score" (0-100) and a status
(Rising / Stable / Falling), plus the data needed to plot a chart.
"""
from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LinearRegression


def analyze_trend(series: list[dict[str, Any]], recent_window: int = 12) -> dict[str, Any]:
    """
    Run the ML trend + anomaly analysis on a monthly adverse-event series.

    series: [{"month": "2020-01", "count": 12}, ...]
    """
    months = [r["month"] for r in series]
    counts = np.array([float(r["count"]) for r in series])

    if len(counts) < 6:
        return {
            "status": "Insufficient data",
            "early_warning_score": 0,
            "relative_trend": 0.0,
            "recent_change_pct": 0.0,
            "anomaly_months": [],
            "months": months,
            "counts": counts.tolist(),
            "total_reports": int(counts.sum()),
        }

    # --- 1. Trend via Linear Regression (on the most recent window) ---
    recent = counts[-recent_window:]
    x = np.arange(len(recent)).reshape(-1, 1)
    reg = LinearRegression().fit(x, recent)
    slope = float(reg.coef_[0])                     # reports gained per month
    baseline = recent.mean() if recent.mean() > 0 else 1.0
    relative_trend = slope / baseline               # growth relative to its own level

    # Recent 3 months vs the months before them (percentage change).
    if len(counts) >= 6:
        last3 = counts[-3:].mean()
        prev = counts[-recent_window:-3].mean() if len(counts) > 3 else counts[:-3].mean()
        recent_change = (last3 - prev) / (prev if prev > 0 else 1.0)
    else:
        recent_change = 0.0

    # --- 2. Anomaly detection via Isolation Forest ---
    iso = IsolationForest(contamination=0.15, random_state=0)
    flags = iso.fit_predict(counts.reshape(-1, 1))  # -1 = anomaly
    anomaly_months = [
        months[i] for i in range(len(counts))
        if flags[i] == -1 and counts[i] > baseline   # only HIGH anomalies matter
    ]

    # --- Combine into a 0-100 early-warning score ---
    # Rising trend and recent spikes push the score up.
    score = 50 + 300 * relative_trend + 25 * recent_change
    if months and anomaly_months and months[-1] in anomaly_months:
        score += 15                                  # most recent month is a spike
    score = int(max(0, min(100, round(score))))

    if relative_trend > 0.05 or recent_change > 0.3:
        status = "Rising"
    elif relative_trend < -0.05:
        status = "Falling"
    else:
        status = "Stable"

    return {
        "status": status,
        "early_warning_score": score,
        "slope": round(slope, 2),
        "relative_trend": round(relative_trend, 3),
        "recent_change_pct": round(recent_change * 100, 1),
        "anomaly_months": anomaly_months,
        "months": months,
        "counts": counts.tolist(),
        "total_reports": int(counts.sum()),
    }


def predict_device(device: dict[str, str]) -> dict[str, Any]:
    """Fetch adverse events for a device and run the ML analysis. One call."""
    from src.data.adverse_events import fetch_monthly_events
    series = fetch_monthly_events(device)
    result = analyze_trend(series)
    result["device_id"] = device.get("device_id")
    result["device_name"] = device.get("device_name")
    return result


if __name__ == "__main__":
    sample = {"device_id": "DEV-002", "device_name": "Infusion Pump",
              "manufacturer": "Baxter", "model": "Sigma Spectrum"}
    out = predict_device(sample)
    print(f"Status: {out['status']}  |  Early-warning score: {out['early_warning_score']}/100")
    print(f"Total reports: {out['total_reports']}  |  recent change: {out['recent_change_pct']}%")
    print(f"Anomaly months: {out['anomaly_months'][-5:]}")
