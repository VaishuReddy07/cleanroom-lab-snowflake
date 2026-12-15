# CleanRoom Lab

This is a small data clean room I built on Snowflake. I wanted to see how two companies could compare their customers without either of them seeing the other's personal data.

The example is a travel agency and a hotel group. They want to know how many customers they have in common and how much those people spend. Usually one side would just send a customer file to the other. In this project nobody sends a file. The data stays in each company's own Snowflake account and only counts and averages are shared.

## How it works

The hotel group hashes each guest's email (SHA-256 with a secret salt that both companies agree on) inside its own account. It shares only those hashes and a rough segment like leisure, business or family.

The travel agency matches the hashes against its own customers and counts the overlap by region, loyalty tier and segment. Any group with fewer than 25 people is removed before anything goes out, so nobody can be picked out of a small group. Each run also writes a line to an audit log saying how many groups were held back.

The hotel group then reads the results through a Snowflake share. Nothing gets copied or exported.

Inside the travel agency, analysts only see masked names, phone numbers and emails, and only the booking regions they're allowed to see. A privacy officer role can see the real values. Each partner can only see its own results, and creating a role with the same name as one of the agency's roles doesn't get around that.

## Results with the sample data

I generated 5,000 travel customers and 3,000 hotel guests, with 1,200 people in both. Some of those emails had different capital letters or extra spaces, and all 1,200 were still matched. With the limit set to 25 people, 17 of the 36 groups were released (971 people) and the 19 smaller ones were held back. All the data is made up.

## Repo layout

The SQL is in `sql/`. There's a folder for the provider side (travel agency), one for the consumer side (hotel group), and one with checks that run after deployment. The Python code in `src/cleanroom_lab/` deploys everything, generates the sample data, and has a local version of the matching logic that runs on DuckDB. `docs/` has a one-page value proposition and the requirements, and `outputs/` has the results of a local run.

## Trying it without Snowflake

```bash
make install
make test
make local
```

`make local` creates the sample data and runs the same matching and minimum-group logic on DuckDB, then writes the results to `outputs/`. The tests use this version too, so they don't need a Snowflake account.

## Deploying to Snowflake

You'll need two Snowflake accounts in the same cloud region (two free trials are fine) and ACCOUNTADMIN on both for the first run. Copy `.env.example` to `.env`, fill in both accounts, a partner ID and a long random salt, then run:

```bash
make deploy
```

That sets up the travel agency, then the hotel group, runs the overlap, and finishes with the checks. The order matters because each side reads the other's share. You can also run the steps one by one with `cleanroom-deploy provider-setup`, `consumer-setup`, `provider-overlap` and `verify`.

If you'd rather paste SQL into Snowsight yourself, `make render` writes the filled-in scripts to `build/sql/`. Run provider 01 and 02 first, load the provider CSV files, then provider 03 to 05. After that run consumer 01 and 02, load the guest file, run consumer 03 and 04, then provider 06. Consumer 05 has some queries to look at the results. All the scripts are safe to run more than once.

A note on the `.env` settings: the minimum group size defaults to 25 and can't go below 2, and the salt has to be 16 to 128 characters. The deploy script checks every value before putting it into SQL. Don't commit your real `.env` (it's already in `.gitignore`).

## Removing everything

```sql
-- travel agency account
DROP SHARE IF EXISTS TRAVEL_CLEANROOM_SHARE; DROP DATABASE IF EXISTS PARTNER_HASHES_DB;
DROP DATABASE IF EXISTS TRAVEL_PROVIDER_DB;  DROP WAREHOUSE IF EXISTS CR_PROVIDER_WH;
-- hotel group account
DROP DATABASE IF EXISTS TRAVEL_CLEANROOM; DROP SHARE IF EXISTS PARTNER_HASH_SHARE;
DROP DATABASE IF EXISTS PARTNER_DB;       DROP WAREHOUSE IF EXISTS CR_PARTNER_WH;
```

## What it doesn't do yet

It's a prototype, so there are gaps. The travel agency does the matching, so it can see the hotel group's hashed emails. Salted hashes still count as personal data under GDPR, which is why the managed clean room products keep both sides' inputs hidden. Someone could also take two published totals, subtract them, and work out a group that was held back. I've listed that as future work in `docs/requirements.md`. And right now it only handles one partner at a time.
