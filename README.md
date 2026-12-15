# CleanRoom Lab - Privacy-Safe Data Collaboration Prototype on Snowflake

A travel agency (provider) and a hotel group (consumer) measure how many customers they share and
what those customers are worth, **without either side seeing the other's personal data and without
copying data**. Built with Snowflake Secure Data Sharing, role-based access control, masking
policies, row access policies and SQL stored procedures.

```mermaid
flowchart LR
  subgraph P[Provider account - travel agency]
    RC[RAW.CUSTOMERS<br/>PII masked] --> OV[REFRESH_OVERLAP<br/>min group size]
    RB[RAW.BOOKINGS<br/>row access by region] --> OV
    RB --> DD[REFRESH_DESTINATION_DEMAND]
    OV --> OS[CLEANROOM.OVERLAP_SUMMARY<br/>row access by consumer]
    DD --> DT[CLEANROOM.DESTINATION_DEMAND]
    OS --> SV[SHARED secure views]
    DT --> SV
  end
  subgraph C[Consumer account - hotel group]
    G[RAW.GUESTS] --> H[CLEANROOM_INPUT.CUSTOMER_HASHES<br/>salted SHA-256 + segment]
    R[TRAVEL_CLEANROOM<br/>read-only]
  end
  H -- PARTNER_HASH_SHARE --> OV
  SV -- TRAVEL_CLEANROOM_SHARE --> R
```

## What is in the box

| Path | Purpose |
|---|---|
| `sql/provider/01-06` | Roles and warehouse, tables, masking + row access policies, procedures and secure views, share, overlap run + daily task |
| `sql/consumer/01-05` | Partner roles and tables, hashing and share back, mounting the provider share, analysis queries |
| `sql/checks/` | Post-deployment checks (each returns `FAILURES`; deploy fails on any non-zero) |
| `src/cleanroom_lab/deploy.py` | Runs everything against two accounts in the right order, loads data, verifies |
| `src/cleanroom_lab/local_cleanroom.py` | Same clean room logic on DuckDB, so it can be tested without Snowflake |
| `src/cleanroom_lab/generate_data.py` | Reproducible fictional travel booking dataset |
| `docs/value_proposition.md` | One-page value proposition |
| `docs/requirements.md` | User stories, acceptance criteria, priorities |
| `outputs/` | Results of the local run on the sample data |

## Governance built in

| Control | Object | Effect |
|---|---|---|
| RBAC | `CR_PROVIDER_ADMIN`, `CR_PROVIDER_ANALYST`, `CR_PII_ADMIN`, `CR_PARTNER_*` | Least privilege per persona |
| Masking | `PII_STRING_MASK`, `EMAIL_MASK`, `MATCH_KEY_MASK` | Analysts see `***MASKED***` / email domain only |
| Row access | `BOOKINGS_REGION_RAP` | Analysts see only entitled regions (mapping table) |
| Row access | `CONSUMER_RESULTS_RAP` | Each consumer account sees only its own partner rows |
| Aggregation threshold | `MIN_GROUP_SIZE` (default 25) | Smaller groups are never written; suppressions are logged |
| Secure views | `SHARED.*_V` | Only objects in the share; definitions hidden from consumers |
| Audit | `CLEANROOM.AUDIT_LOG` | Every refresh: rows written, groups suppressed, role |

## Quick start - local (no Snowflake needed)

```bash
make install            # pip install -e ".[dev]"
make test               # 44 tests
make local              # sample data -> outputs/overlap_summary.csv, destination_demand.csv, run_summary.csv
```

Local result on the sample data (min group size 25): 1,200 of 1,200 true overlaps matched, including
emails with different case and spaces; 17 of 36 groups released (971 customers); 19 suppressed.

## Deploy to Snowflake

You need two Snowflake accounts **in the same cloud region** (two free trial accounts work) and a
user with ACCOUNTADMIN in each for the first run.

```bash
cp .env.example .env        # fill in both accounts, PARTNER_ID and a long random MATCH_SALT
make deploy                 # provider-setup -> consumer-setup -> provider-overlap -> verify
```

Or step by step: `cleanroom-deploy provider-setup`, `consumer-setup`, `provider-overlap`, `verify`.
The order matters because each side mounts the other's share.

**Prefer Snowsight worksheets?** `make render` writes fully filled-in SQL to `build/sql/`. Run the
files in this order: provider 01, 02, load `data/provider_*.csv` (add `EMAIL_SHA256` as described
in `matching.py`), provider 03, 04, 05; consumer 01, 02, load `data/partner_guests.csv`,
consumer 03, 04; provider 06; then consumer 05 to explore. Replace `<YOUR_USER_NAME>` and the
account locators (`SELECT CURRENT_ACCOUNT();`) before running.

All scripts are safe to re-run.

## Settings (`.env`)

| Setting | Example | Notes |
|---|---|---|
| `PROVIDER_ACCOUNT_ID`, `CONSUMER_ACCOUNT_ID` | `myorg-provider_acct` | Used to connect |
| `PROVIDER_ACCOUNT`, `CONSUMER_ACCOUNT` | `MYORG.PROVIDER_ACCT` | Used in shares |
| `*_PASSWORD` / `*_PRIVATE_KEY_PATH` / `*_AUTHENTICATOR` | | Key-pair auth recommended |
| `PARTNER_ID` | `HOTEL_PARTNER_01` | Upper case, letters/digits/underscore |
| `MIN_GROUP_SIZE` | `25` | Must be 2 or more |
| `MATCH_SALT` | 16-128 chars | Same value on both sides; never committed |

Every setting is validated against a strict pattern before it is placed in SQL, so settings cannot
inject SQL.

## Clean up

```sql
-- provider
DROP SHARE IF EXISTS TRAVEL_CLEANROOM_SHARE; DROP DATABASE IF EXISTS PARTNER_HASHES_DB;
DROP DATABASE IF EXISTS TRAVEL_PROVIDER_DB;  DROP WAREHOUSE IF EXISTS CR_PROVIDER_WH;
-- consumer
DROP DATABASE IF EXISTS TRAVEL_CLEANROOM; DROP SHARE IF EXISTS PARTNER_HASH_SHARE;
DROP DATABASE IF EXISTS PARTNER_DB;       DROP WAREHOUSE IF EXISTS CR_PARTNER_WH;
```

## Limitations

See `docs/requirements.md` section 5: the provider sees the partner's salted hashes (pseudonymous,
not anonymous), and there is no protection yet against differencing attacks across aggregates.
The data is entirely fictional.
