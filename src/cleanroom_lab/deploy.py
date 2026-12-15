"""Deploy CleanRoom Lab to two Snowflake accounts (provider and consumer).

    python -m cleanroom_lab.deploy all        # everything, in the right order
    python -m cleanroom_lab.deploy provider-setup | consumer-setup | provider-overlap | verify
    python -m cleanroom_lab.deploy render --out build/sql   # rendered SQL for Snowsight, no connection

Connection settings come from environment variables (see .env.example).
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

from .config import ConfigError, Settings, quote_user, render_file
from .matching import match_key

LOG = logging.getLogger("cleanroom_lab")
ROOT = Path(__file__).resolve().parents[2]
SQL = ROOT / "sql"
DATA = ROOT / "data"

PROVIDER_STEPS_BEFORE_LOAD = ["provider/01_account_setup.sql", "provider/02_schema_and_tables.sql"]
PROVIDER_STEPS_AFTER_LOAD = ["provider/03_prepare_and_policies.sql",
                             "provider/04_results_and_procedures.sql",
                             "provider/05_share_to_consumer.sql"]
CONSUMER_STEPS_BEFORE_LOAD = ["consumer/01_account_setup.sql", "consumer/02_tables.sql"]
CONSUMER_STEPS_AFTER_LOAD = ["consumer/03_hashes_and_share_back.sql", "consumer/04_mount_provider_share.sql"]


class CheckFailed(RuntimeError):
    """An automated post-deployment check returned failures."""


def _connect_kwargs(side: str) -> dict:
    """Read <SIDE>_ACCOUNT_ID, <SIDE>_USER and a password or private key file."""
    p = side.upper()
    account = os.environ.get(f"{p}_ACCOUNT_ID")
    user = os.environ.get(f"{p}_USER")
    if not account or not user:
        raise ConfigError(f"set {p}_ACCOUNT_ID and {p}_USER")
    kwargs = {"account": account, "user": user, "role": "ACCOUNTADMIN",
              "session_parameters": {"QUERY_TAG": "cleanroom_lab"}}
    key_path = os.environ.get(f"{p}_PRIVATE_KEY_PATH")
    password = os.environ.get(f"{p}_PASSWORD")
    authenticator = os.environ.get(f"{p}_AUTHENTICATOR")
    if key_path:
        kwargs["private_key_file"] = key_path
        if os.environ.get(f"{p}_PRIVATE_KEY_PASSPHRASE"):
            kwargs["private_key_file_pwd"] = os.environ[f"{p}_PRIVATE_KEY_PASSPHRASE"]
    elif authenticator:
        kwargs["authenticator"] = authenticator
    elif password:
        kwargs["password"] = password
    else:
        raise ConfigError(f"set {p}_PRIVATE_KEY_PATH, {p}_AUTHENTICATOR or {p}_PASSWORD")
    return kwargs


@contextmanager
def connect(side: str):
    import snowflake.connector  # imported lazily so render/tests work without the driver

    conn = snowflake.connector.connect(**_connect_kwargs(side))
    try:
        yield conn
    finally:
        conn.close()


def _session_settings(conn, settings: Settings, side: str) -> Settings:
    """Add values that must come from the live session: exact user name and account locator."""
    s = Settings(dict(settings.values))
    cur = conn.cursor()
    user, locator = cur.execute("SELECT CURRENT_USER(), CURRENT_ACCOUNT()").fetchone()
    s.set("DEPLOY_USER", quote_user(user))
    s.set(f"{side.upper()}_ACCOUNT_LOCATOR", locator)
    return s


def run_sql_file(conn, relative: str, settings: Settings) -> list[list[tuple]]:
    sql = render_file(SQL / relative, settings)
    LOG.info("running %s", relative)
    results = []
    for cur in conn.execute_string(sql, remove_comments=True):
        if cur.description:
            results.append(cur.fetchall())
    return results


def _load(conn, df: pd.DataFrame, database: str, schema: str, table: str, role: str, warehouse: str) -> None:
    from snowflake.connector.pandas_tools import write_pandas

    cur = conn.cursor()
    cur.execute(f"USE ROLE {role}")
    cur.execute(f"USE WAREHOUSE {warehouse}")
    cur.execute(f"TRUNCATE TABLE IF EXISTS {database}.{schema}.{table}")
    ok, _, nrows, _ = write_pandas(conn, df, table_name=table, database=database, schema=schema,
                                   quote_identifiers=False, auto_create_table=False)
    if not ok or nrows != len(df):
        raise RuntimeError(f"load into {table} failed ({nrows} of {len(df)} rows)")
    LOG.info("loaded %s rows into %s.%s.%s", nrows, database, schema, table)


def _as_dates(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    for c in cols:
        df[c] = pd.to_datetime(df[c]).dt.date
    return df


def _ensure_consumer_locator(settings: Settings) -> Settings:
    """The provider's row access policy needs the consumer's account locator."""
    if "CONSUMER_ACCOUNT_LOCATOR" in settings.values:
        return settings
    with connect("consumer") as conn:
        locator = conn.cursor().execute("SELECT CURRENT_ACCOUNT()").fetchone()[0]
    s = Settings(dict(settings.values))
    s.set("CONSUMER_ACCOUNT_LOCATOR", locator)
    return s


def provider_setup(settings: Settings) -> None:
    settings = _ensure_consumer_locator(settings)
    with connect("provider") as conn:
        s = _session_settings(conn, settings, "provider")
        for f in PROVIDER_STEPS_BEFORE_LOAD:
            run_sql_file(conn, f, s)
        customers = _as_dates(pd.read_csv(DATA / "provider_customers.csv"), ["SIGNUP_DATE"])
        customers["EMAIL_SHA256"] = customers["EMAIL"].map(lambda e: match_key(e, s.values["MATCH_SALT"]))
        bookings = _as_dates(pd.read_csv(DATA / "provider_bookings.csv"), ["BOOKING_DATE", "TRAVEL_DATE"])
        _load(conn, customers, "TRAVEL_PROVIDER_DB", "RAW", "CUSTOMERS", "CR_PROVIDER_ADMIN", "CR_PROVIDER_WH")
        _load(conn, bookings, "TRAVEL_PROVIDER_DB", "RAW", "BOOKINGS", "CR_PROVIDER_ADMIN", "CR_PROVIDER_WH")
        for f in PROVIDER_STEPS_AFTER_LOAD:
            run_sql_file(conn, f, s)


def consumer_setup(settings: Settings) -> None:
    with connect("consumer") as conn:
        s = _session_settings(conn, settings, "consumer")
        for f in CONSUMER_STEPS_BEFORE_LOAD:
            run_sql_file(conn, f, s)
        guests = pd.read_csv(DATA / "partner_guests.csv")
        _load(conn, guests, "PARTNER_DB", "RAW", "GUESTS", "CR_PARTNER_ADMIN", "CR_PARTNER_WH")
        for f in CONSUMER_STEPS_AFTER_LOAD:
            run_sql_file(conn, f, s)


def provider_overlap(settings: Settings) -> None:
    with connect("provider") as conn:
        s = _session_settings(conn, settings, "provider")
        for rows in run_sql_file(conn, "provider/06_run_overlap.sql", s):
            for row in rows:
                LOG.info("%s", row)


def _run_checks(side: str, relative: str, settings: Settings) -> list[tuple[str, int]]:
    with connect(side) as conn:
        s = _session_settings(conn, settings, side)
        checks = []
        for rows in run_sql_file(conn, relative, s):
            for row in rows:
                if len(row) == 2 and isinstance(row[0], str):
                    checks.append((row[0], int(row[1])))
        return checks


def verify(settings: Settings) -> None:
    checks = _run_checks("provider", "checks/provider_checks.sql", settings)
    checks += _run_checks("consumer", "checks/consumer_checks.sql", settings)
    failed = [c for c in checks if c[1] > 0]
    for name, failures in checks:
        LOG.info("%-55s %s", name, "PASS" if failures == 0 else f"FAIL ({failures})")
    if failed:
        raise CheckFailed(f"{len(failed)} check(s) failed")


def render_all(settings: Settings, out_dir: Path) -> list[Path]:
    """Write fully rendered SQL for running by hand in Snowsight (no connection needed)."""
    s = Settings(dict(settings.values))
    s.values.setdefault("DEPLOY_USER", '"<YOUR_USER_NAME>"')
    s.values.setdefault("PROVIDER_ACCOUNT_LOCATOR", "<PROVIDER_LOCATOR>")
    s.values.setdefault("CONSUMER_ACCOUNT_LOCATOR", "<CONSUMER_LOCATOR>")
    written = []
    for path in sorted(SQL.rglob("*.sql")):
        rel = path.relative_to(SQL)
        target = out_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render_file(path, s), encoding="utf-8")
        written.append(target)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["all", "provider-setup", "consumer-setup", "provider-overlap",
                                            "verify", "render"])
    parser.add_argument("--out", default="build/sql", help="output folder for 'render'")
    parser.add_argument("--env-file", default=".env", help="file with settings (optional)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if Path(args.env_file).exists():
        from dotenv import load_dotenv
        load_dotenv(args.env_file)
    try:
        settings = Settings.from_env()
        if args.command == "render":
            for p in render_all(settings, Path(args.out)):
                print(p)
            return 0
        steps = {
            "provider-setup": [provider_setup],
            "consumer-setup": [consumer_setup],
            "provider-overlap": [provider_overlap],
            "verify": [verify],
            "all": [provider_setup, consumer_setup, provider_overlap, verify],
        }[args.command]
        for step in steps:
            LOG.info("=== %s ===", step.__name__)
            step(settings)
        LOG.info("done")
        return 0
    except ConfigError as exc:
        LOG.error("%s", exc)
        LOG.error("copy .env.example to .env and fill in your values (or pass --env-file)")
        return 2
    except CheckFailed as exc:
        LOG.error("%s", exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
