-- =====================================================================
-- CleanRoom Lab | PROVIDER | 06 - mount the partner's hashed list and run the overlap
-- Run after the consumer has executed consumer/03_hashes_and_share_back.sql.
-- =====================================================================
USE ROLE CR_PROVIDER_ADMIN;
USE WAREHOUSE CR_PROVIDER_WH;

CREATE DATABASE IF NOT EXISTS PARTNER_HASHES_DB FROM SHARE ${CONSUMER_ACCOUNT}.PARTNER_HASH_SHARE
  COMMENT = 'Read-only: partner salted email hashes and segment, shared by the partner';

USE DATABASE TRAVEL_PROVIDER_DB;
CALL CLEANROOM.REFRESH_OVERLAP('${PARTNER_ID}', 'PARTNER_HASHES_DB.CLEANROOM_INPUT.CUSTOMER_HASHES', ${MIN_GROUP_SIZE});

-- Keep results fresh: daily refresh at 06:00 Paris time
CREATE OR REPLACE TASK CLEANROOM.DAILY_CLEANROOM_REFRESH
  WAREHOUSE = CR_PROVIDER_WH
  SCHEDULE = 'USING CRON 0 6 * * * Europe/Paris'
  COMMENT = 'Refreshes shared aggregates for the clean room'
AS
  CALL CLEANROOM.REFRESH_ALL('${PARTNER_ID}', 'PARTNER_HASHES_DB.CLEANROOM_INPUT.CUSTOMER_HASHES', ${MIN_GROUP_SIZE});

ALTER TASK CLEANROOM.DAILY_CLEANROOM_REFRESH RESUME;

SELECT * FROM CLEANROOM.AUDIT_LOG ORDER BY RUN_AT DESC LIMIT 10;
