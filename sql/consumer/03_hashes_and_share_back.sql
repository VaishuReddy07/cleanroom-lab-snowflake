-- =====================================================================
-- CleanRoom Lab | CONSUMER | 03 - hash the guest list and share it back
-- Run after RAW.GUESTS is loaded. Only hashes + segment leave the account.
-- =====================================================================
USE ROLE CR_PARTNER_ADMIN;
USE WAREHOUSE CR_PARTNER_WH;
USE DATABASE PARTNER_DB;

-- Same normalisation and salt as the provider: SHA-256(lower(trim(email)) || salt)
CREATE OR REPLACE TABLE CLEANROOM_INPUT.CUSTOMER_HASHES
  COMMENT = 'Salted email hashes for clean room matching'
AS
SELECT DISTINCT
       SHA2(LOWER(TRIM(EMAIL)) || '${MATCH_SALT}', 256) AS EMAIL_SHA256,
       PARTNER_SEGMENT
  FROM RAW.GUESTS;

CREATE SHARE IF NOT EXISTS PARTNER_HASH_SHARE COMMENT = 'Partner hashed guest list for overlap analysis';
GRANT USAGE ON DATABASE PARTNER_DB                          TO SHARE PARTNER_HASH_SHARE;
GRANT USAGE ON SCHEMA PARTNER_DB.CLEANROOM_INPUT            TO SHARE PARTNER_HASH_SHARE;
GRANT SELECT ON TABLE PARTNER_DB.CLEANROOM_INPUT.CUSTOMER_HASHES TO SHARE PARTNER_HASH_SHARE;
ALTER SHARE PARTNER_HASH_SHARE SET ACCOUNTS = ${PROVIDER_ACCOUNT};

SELECT COUNT(*) AS HASHED_GUESTS FROM CLEANROOM_INPUT.CUSTOMER_HASHES;
