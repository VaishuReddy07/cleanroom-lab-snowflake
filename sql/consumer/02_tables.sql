-- =====================================================================
-- CleanRoom Lab | CONSUMER | 02 - partner guest table
-- =====================================================================
USE ROLE CR_PARTNER_ADMIN;
USE WAREHOUSE CR_PARTNER_WH;
USE DATABASE PARTNER_DB;

CREATE SCHEMA IF NOT EXISTS RAW            COMMENT = 'Partner first-party data, never shared';
CREATE SCHEMA IF NOT EXISTS CLEANROOM_INPUT COMMENT = 'Only salted hashes and a coarse segment, shared with the provider';

CREATE TABLE IF NOT EXISTS RAW.GUESTS (
    GUEST_ID        NUMBER  NOT NULL PRIMARY KEY,
    FULL_NAME       VARCHAR NOT NULL,
    EMAIL           VARCHAR NOT NULL,
    PARTNER_SEGMENT VARCHAR NOT NULL
);
