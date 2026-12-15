-- =====================================================================
-- CleanRoom Lab | CONSUMER | automated checks (run in the consumer account)
-- =====================================================================
USE ROLE CR_PARTNER_ANALYST;
USE WAREHOUSE CR_PARTNER_WH;

SELECT 'consumer sees only its own partner rows' AS CHECK_NAME, COUNT(*) AS FAILURES
  FROM TRAVEL_CLEANROOM.SHARED.OVERLAP_SUMMARY_V WHERE PARTNER_ID <> '${PARTNER_ID}';

SELECT 'consumer receives overlap results' AS CHECK_NAME, IFF(COUNT(*) = 0, 1, 0) AS FAILURES
  FROM TRAVEL_CLEANROOM.SHARED.OVERLAP_SUMMARY_V;

SELECT 'no group below the minimum size reaches the consumer' AS CHECK_NAME, COUNT(*) AS FAILURES
  FROM TRAVEL_CLEANROOM.SHARED.OVERLAP_SUMMARY_V WHERE OVERLAP_CUSTOMERS < MIN_GROUP_SIZE;
