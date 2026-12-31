"""Challenge A: turn the log file into the numbers a dashboard shows, and alerts.

Plain pandas, no Streamlit here, so the tests can check every number.
app/monitor_app.py (given) draws these numbers on a page.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd


def load_logs(path) -> pd.DataFrame:
    """A1. Read a JSON-lines log file into a table. One row per "ask" line.

    Skip blank lines. Keep only rows whose event is "ask".
    Turn the ts column into real dates (pd.to_datetime), and store into whole numbers (int).
    Sort by ts, oldest first, with a fresh index.
    """
    rows = []
    with Path(path).open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("event") == "ask":
                rows.append(row)
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["ts"] = pd.to_datetime(df["ts"])
    for col in ("store", "tokens_in", "tokens_out", "latency_ms"):
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")
    return df.sort_values("ts").reset_index(drop=True)


def show(v) -> str:
    """Print a number the way people read it: 0.000089, not 8.9e-05 (Python's short form)."""
    if isinstance(v, float) and 0 < abs(v) < 0.01:
        return f"{v:.6f}".rstrip("0").rstrip(".")
    return str(v)


def p95(values) -> int:
    """Given. The 95th percentile: 95 of every 100 values are at or below it. Whole ms."""
    return int(round(float(np.percentile(list(values), 95)))) if len(values) else 0


def summary(df: pd.DataFrame) -> dict:
    """A2. The headline numbers. Return a dict with exactly these keys, in this order:

      "requests"               number of rows (int)
      "errors"                 rows with status "error" (int)
      "error_rate_pct"         errors / requests x 100, 1 decimal (float)
      "p95_ms"                 p95 of latency_ms over ALL rows, errors included (int)
      "cost_total_usd"         sum of cost_usd, 6 decimals (float)
      "cost_per_question_usd"  cost_total / requests, 6 decimals (float)
      "wrong_numbers"          rows with status "ok" and numbers_ok False (int)
    """
    requests = len(df)
    errors = int((df["status"] == "error").sum()) if requests else 0
    cost_total = float(df["cost_usd"].sum()) if requests else 0.0
    wrong = int(((df["status"] == "ok") & ~df["numbers_ok"].fillna(False).astype(bool)).sum()) if requests else 0
    return {
        "requests": int(requests),
        "errors": errors,
        "error_rate_pct": round(errors / requests * 100, 1) if requests else 0.0,
        "p95_ms": p95(df["latency_ms"]) if requests else 0,
        "cost_total_usd": round(cost_total, 6),
        "cost_per_question_usd": round(cost_total / requests, 6) if requests else 0.0,
        "wrong_numbers": wrong,
    }


def by_group(df: pd.DataFrame, col: str) -> pd.DataFrame:
    """A3. The summary numbers for each value of col (for example prompt_version, or hour).

    One row per group, sorted by the group value. Columns, in this order:
    col, requests, error_rate_pct, p95_ms, cost_per_question_usd, wrong_numbers.
    Use summary() for each group. Fresh index.
    """
    columns = [col, "requests", "error_rate_pct", "p95_ms",
               "cost_per_question_usd", "wrong_numbers"]
    if df.empty:
        return pd.DataFrame(columns=columns)
    rows = []
    for value, group in df.groupby(col, sort=True, dropna=False):
        s = summary(group)
        rows.append({
            col: value,
            "requests": s["requests"],
            "error_rate_pct": s["error_rate_pct"],
            "p95_ms": s["p95_ms"],
            "cost_per_question_usd": s["cost_per_question_usd"],
            "wrong_numbers": s["wrong_numbers"],
        })
    return pd.DataFrame(rows, columns=columns).reset_index(drop=True)


def check_alerts(summ: dict, limits: dict) -> list[str]:
    """A4. One alert line for every limit the summary goes OVER (equal is fine).

    Check the keys in this order: error_rate_pct, p95_ms, cost_per_question_usd, wrong_numbers.
    Skip a key that is not in limits. Line format, exactly:
        "ALERT <key>: <value> > <limit>"
    Example: "ALERT p95_ms: 2367 > 2000". No alerts -> empty list.
    """
    alerts = []
    for key in ("error_rate_pct", "p95_ms", "cost_per_question_usd", "wrong_numbers"):
        if key not in limits or key not in summ:
            continue
        value, limit = summ[key], limits[key]
        if value > limit:
            alerts.append(f"ALERT {key}: {show(value)} > {show(limit)}")
    return alerts


def load_limits() -> dict:
    """Given. The alert limits from config/alerts.json."""
    root = Path(__file__).resolve().parent.parent
    return json.loads((root / "config" / "alerts.json").read_text(encoding="utf-8"))
