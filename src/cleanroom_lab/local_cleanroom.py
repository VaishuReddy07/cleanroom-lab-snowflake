"""Run the clean room logic locally with DuckDB (no Snowflake account needed).

This mirrors CLEANROOM.REFRESH_DESTINATION_DEMAND and CLEANROOM.REFRESH_OVERLAP in
sql/provider/04_results_and_procedures.sql so the logic can be tested in CI.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import duckdb
import pandas as pd

from .matching import match_key

PII_COLUMNS = {"EMAIL", "FULL_NAME", "PHONE", "EMAIL_SHA256", "CUSTOMER_ID", "GUEST_ID"}


def _load(data_dir: Path, salt: str) -> dict[str, pd.DataFrame]:
    customers = pd.read_csv(data_dir / "provider_customers.csv")
    bookings = pd.read_csv(data_dir / "provider_bookings.csv", parse_dates=["BOOKING_DATE", "TRAVEL_DATE"])
    guests = pd.read_csv(data_dir / "partner_guests.csv")
    customers["EMAIL_SHA256"] = customers["EMAIL"].map(lambda e: match_key(e, salt))
    hashes = (guests.assign(EMAIL_SHA256=guests["EMAIL"].map(lambda e: match_key(e, salt)))
              [["EMAIL_SHA256", "PARTNER_SEGMENT"]].drop_duplicates())
    return {"customers": customers, "bookings": bookings, "partner_hashes": hashes}


def destination_demand(con: duckdb.DuckDBPyConnection, min_group_size: int) -> pd.DataFrame:
    return con.execute("""
        SELECT DATE_TRUNC('quarter', BOOKING_DATE)::DATE AS BOOKING_QUARTER, DESTINATION_CITY, PRODUCT,
               COUNT(*) AS BOOKINGS, COUNT(DISTINCT CUSTOMER_ID) AS CUSTOMERS,
               ROUND(SUM(AMOUNT_EUR), 2) AS REVENUE_EUR, ? AS MIN_GROUP_SIZE
          FROM bookings
         GROUP BY 1, 2, 3
        HAVING COUNT(DISTINCT CUSTOMER_ID) >= ?
         ORDER BY 1, 2, 3
    """, [min_group_size, min_group_size]).df()


def overlap_all_groups(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.execute("""
        WITH partner AS (
            SELECT EMAIL_SHA256, MIN(PARTNER_SEGMENT) AS PARTNER_SEGMENT
              FROM partner_hashes GROUP BY EMAIL_SHA256
        ),
        matched AS (
            SELECT c.CUSTOMER_ID, c.REGION, c.LOYALTY_TIER, p.PARTNER_SEGMENT
              FROM customers c JOIN partner p ON c.EMAIL_SHA256 = p.EMAIL_SHA256
        ),
        per_customer AS (
            SELECT m.CUSTOMER_ID, m.REGION, m.LOYALTY_TIER, m.PARTNER_SEGMENT,
                   COUNT(b.BOOKING_ID) AS N_BOOKINGS, COALESCE(SUM(b.AMOUNT_EUR), 0) AS SPEND
              FROM matched m LEFT JOIN bookings b ON b.CUSTOMER_ID = m.CUSTOMER_ID
             GROUP BY 1, 2, 3, 4
        )
        SELECT REGION, LOYALTY_TIER, PARTNER_SEGMENT, COUNT(*) AS OVERLAP_CUSTOMERS,
               ROUND(AVG(N_BOOKINGS), 2) AS AVG_BOOKINGS, ROUND(AVG(SPEND), 2) AS AVG_SPEND_EUR
          FROM per_customer
         GROUP BY 1, 2, 3
         ORDER BY OVERLAP_CUSTOMERS DESC, 1, 2, 3
    """).df()


def run(data_dir: str | Path, salt: str, partner_id: str, min_group_size: int) -> dict[str, pd.DataFrame]:
    if min_group_size < 2:
        raise ValueError("min_group_size must be at least 2")
    frames = _load(Path(data_dir), salt)
    con = duckdb.connect()
    for name, df in frames.items():
        con.register(name, df)
    demand = destination_demand(con, min_group_size)
    groups = overlap_all_groups(con)
    released = groups[groups["OVERLAP_CUSTOMERS"] >= min_group_size].copy()
    released.insert(0, "PARTNER_ID", partner_id)
    released["MIN_GROUP_SIZE"] = min_group_size
    total_matched = int(groups["OVERLAP_CUSTOMERS"].sum())
    summary = pd.DataFrame([{
        "partner_id": partner_id,
        "min_group_size": min_group_size,
        "partner_list_size": len(frames["partner_hashes"]["EMAIL_SHA256"].unique()),
        "total_matched": total_matched,
        "groups_total": len(groups),
        "groups_released": len(released),
        "groups_suppressed": len(groups) - len(released),
        "customers_in_released_groups": int(released["OVERLAP_CUSTOMERS"].sum()),
    }])
    con.close()
    return {"destination_demand": demand, "overlap_summary": released.reset_index(drop=True),
            "run_summary": summary}


def main() -> None:
    p = argparse.ArgumentParser(description="Run the clean room locally with DuckDB")
    p.add_argument("--data", default="data")
    p.add_argument("--out", default="outputs")
    p.add_argument("--salt", default="local-demo-salt-0001")
    p.add_argument("--partner-id", default="HOTEL_PARTNER_01")
    p.add_argument("--min-group-size", type=int, default=25)
    a = p.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    results = run(a.data, a.salt, a.partner_id, a.min_group_size)
    for name, df in results.items():
        df.to_csv(out / f"{name}.csv", index=False)
    print(results["run_summary"].T.to_string(header=False))


if __name__ == "__main__":
    main()
