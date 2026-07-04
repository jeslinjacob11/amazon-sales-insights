# anomaly_checks.py

import sqlite3
import pandas as pd
from datetime import timedelta

def check_anomalies(orders: pd.DataFrame) -> list[str]:
    """Takes the orders DataFrame (already loaded, order_date already
    parsed to datetime) and returns a list of alert message strings.
    An empty list means nothing unusual was found."""

    alerts = []
    if orders.empty:
        return alerts

    now = orders["order_date"].max()

    # --- Check 1: cancellation rate spike in the last hour ---
    overall_cancel_rate = (orders["status"] == "Cancelled").mean()
    # .mean() on a True/False column gives the fraction that's True —
    # a fast, idiomatic way to compute a rate without manual counting.

    recent = orders[orders["order_date"] >= now - timedelta(hours=1)]
    if len(recent) >= 5:
        # Only check once we have enough recent orders — a spike
        # calculated from 1-2 orders would be statistical noise, not
        # a real signal. This guard is itself a real analyst
        # instinct: don't alert on small sample sizes.
        recent_cancel_rate = (recent["status"] == "Cancelled").mean()
        if recent_cancel_rate > overall_cancel_rate * 1.5 and recent_cancel_rate > 0.10:
            alerts.append(
                f"Cancellation rate in the last hour is "
                f"{recent_cancel_rate:.0%}, vs {overall_cancel_rate:.0%} overall"
            )
            # The threshold logic here is deliberately two-part: the
            # rate must be BOTH 1.5x the normal rate AND above an
            # absolute 10% floor. Without the absolute floor, a tiny
            # baseline (e.g. going from 1% to 2%) would trigger a
            # "150% increase" alert that's actually meaningless in
            # practice — a common false-alarm trap worth knowing to
            # avoid.

    # --- Check 2: order volume drop in the last 10 minutes ---
    last_10min = orders[orders["order_date"] >= now - timedelta(minutes=10)]
    prior_10min = orders[
        (orders["order_date"] >= now - timedelta(minutes=20)) &
        (orders["order_date"] < now - timedelta(minutes=10))
    ]
    if len(prior_10min) >= 3 and len(last_10min) < len(prior_10min) * 0.4:
        alerts.append(
            f"Order volume dropped: {len(last_10min)} orders in the last "
            f"10 min, vs {len(prior_10min)} in the previous 10 min"
        )
        # Comparing two adjacent time windows, rather than to some
        # fixed number, is what makes this work regardless of what
        # "normal" volume looks like for this specific data — it
        # adapts to the actual pace instead of a hardcoded guess.

    return alerts

if __name__ == "__main__":
    conn = sqlite3.connect("amazon_sales.db")
    orders = pd.read_sql("SELECT * FROM orders", conn)
    orders["order_date"] = pd.to_datetime(orders["order_date"], format="mixed", utc=True)
    conn.close()

    found = check_anomalies(orders)
    if found:
        for a in found:
            print(f"ALERT: {a}")
    else:
        print("No anomalies detected.")