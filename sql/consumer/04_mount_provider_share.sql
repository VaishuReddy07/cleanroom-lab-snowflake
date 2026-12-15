-- =====================================================================
-- CleanRoom Lab | CONSUMER | 04 - read the provider's results (no data copied)
-- =====================================================================
USE ROLE CR_PARTNER_ADMIN;

CREATE DATABASE IF NOT EXISTS TRAVEL_CLEANROOM FROM SHARE ${PROVIDER_ACCOUNT}.TRAVEL_CLEANROOM_SHARE
  COMMENT = 'Read-only aggregated results from the travel provider';
GRANT IMPORTED PRIVILEGES ON DATABASE TRAVEL_CLEANROOM TO ROLE CR_PARTNER_ANALYST;
