# CleanRoom Lab

A small data clean room I built on Snowflake to see how two companies can compare customers without either one seeing the other's personal data.

The scenario: a travel agency (the provider) and a hotel group (the consumer) want to know how many customers they have in common and what those customers are worth. Normally someone would send a customer file to the other side. Here nobody sends a file. The data stays in each company's own Snowflake account, and only aggregated results are shared.

## How it works

```mermaid
flowchart LR
  subgraph P[Provider account - travel agency]
    RC[Customers<br/>personal data masked] --> OV[Overlap procedure<br/>minimum group size]
    RB[Bookings<br/>rows limited by region] --> OV
    RB --> DD[Demand procedure]
    OV --> OS[Overlap results<br/>each partner sees only its own]
    DD --> DT[Demand results]
    OS --> SV[Secure views]
    DT --> SV
  end
  subgraph C[Consumer account - hotel group]
    G[Guests] --> H[Salted email hashes<br/>+ segment]
    R[Results database<br/>read-only]
  end
  H -- share --> OV
  SV -- share --> R
```

1. The hotel group turns each guest email into a salted SHA-256 hash inside its own account, and shares only those hashes and a broad segment (leisure, business or family).
2. The travel agency matches the hashes against its own customers and counts the overlap by region, loyalty tier and segment.
3. Any group with fewer than 25 people is dropped before anything is shared, and every refresh writes to an audit log how many groups were held back.
4. The hotel group reads the results through a share. Nothing is copied or exported.

On the travel agency's side, internal analysts only see masked names, phones and emails, and only the booking regions they're allowed to see. A privacy officer role can see the real values. Each partner account can only see its own results, even if it creates a role with the same name as one of the provider's roles.

## Results on the sample data

The sample has 5,000 travel customers and 3,000 hotel guests, with 1,200 people in both. Some of those emails differ only in capital letters or extra spaces, and all 1,200 were still matched. With a minimum group size of 25, 17 of the 36 groups were released (971 people) and 19 smaller groups were held back. The data is completely made up.

## What's in the repo

```
sql/provider/       roles, tables, masking and row access policies, procedures, secure views, the share, the daily task
sql/consumer/       the partner's setup, hashing, sharing back, reading the results, example queries
sql/checks/         checks that run after deployment and fail if anything is wrong
src/cleanroom_lab/  the deploy script, a local version that runs on DuckDB, and the sample data generator
docs/               a one-page value proposition and the requirements (user stories, acceptance criteria, priorities)
outputs/            the results of a local run
```

## Trying it locally (no Snowflake account needed)

```bash
make install   # pip install -e ".[dev]"
make test
make local     # generates the sample data and writes the results to outputs/
```

The local version runs the same matching and threshold logic on DuckDB, which is how the tests check it without a Snowflake account.

## Deploying to Snowflake

You need two Snowflake accounts in the same cloud region (two free trials work) and ACCOUNTADMIN in both for the first run.

```bash
cp .env.example .env   # fill in both accounts, a partner ID and a long random salt
make deploy            # provider setup, consumer setup, overlap run, then the checks
```

You can also run one step at a time with `cleanroom-deploy provider-setup`, `consumer-setup`, `provider-overlap` and `verify`. The order matters because each side reads the other's share.

If you'd rather paste SQL into Snowsight worksheets, run `make render`. It writes the filled-in SQL to `build/sql/`. Run them in this order:

1. Provider 01 and 02.
2. Load `data/provider_*.csv`, adding the email hash as described in `matching.py`.
3. Provider 03, 04 and 05.
4. Consumer 01 and 02.
5. Load `data/partner_guests.csv`.
6. Consumer 03 and 04.
7. Provider 06.
8. Consumer 05, to explore the results.

Every script can be run again without breaking anything.

## Settings

The `.env` file needs:

- the connection details for both accounts (a password, a key-pair file or SSO)
- each account's sharing name, written as ORG.ACCOUNT
- a partner ID, like HOTEL_PARTNER_01
- the minimum group size (25 by default, never less than 2)
- a matching salt of 16 to 128 characters that both companies agree on privately

The deploy script checks every value against a strict pattern before putting it into SQL, so a setting can't be used to inject SQL. Never commit your real `.env`; `.gitignore` already excludes it.

## Cleaning up

```sql
-- provider account
DROP SHARE IF EXISTS TRAVEL_CLEANROOM_SHARE; DROP DATABASE IF EXISTS PARTNER_HASHES_DB;
DROP DATABASE IF EXISTS TRAVEL_PROVIDER_DB;  DROP WAREHOUSE IF EXISTS CR_PROVIDER_WH;
-- consumer account
DROP DATABASE IF EXISTS TRAVEL_CLEANROOM; DROP SHARE IF EXISTS PARTNER_HASH_SHARE;
DROP DATABASE IF EXISTS PARTNER_DB;       DROP WAREHOUSE IF EXISTS CR_PARTNER_WH;
```

## Limitations

This is a prototype, so a few things are deliberately simple:

- The travel agency does the matching, which means it can see the hotel group's hashed emails. Salted hashes count as pseudonymous data under GDPR, not anonymous. Managed clean room products hide both sides' inputs.
- Someone could still subtract two published totals to work out a group that was held back. Fixing that would need extra suppression or added noise, which is listed as future work in `docs/requirements.md`.
- It handles one partner per deployment.
