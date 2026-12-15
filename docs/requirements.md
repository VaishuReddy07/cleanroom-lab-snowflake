# Clean Room Platform Capability - Requirements

**Status:** prototype complete (CleanRoom Lab) | **Priority scale:** MoSCoW (Must, Should, Could, Won't now)

## 1. Goal
Let a data provider and a partner analyse their overlapping customers together without either party
seeing the other's personal data, using Snowflake Secure Data Sharing and governance policies.

## 2. Personas
* **Provider admin** - owns the data, the policies and the share.
* **Provider analyst** - internal user who must not see raw personal data.
* **Privacy officer** - may see unmasked PII for audits.
* **Partner analyst** - consumer account user who reads aggregated results.

## 3. User stories and acceptance criteria

| ID | Priority | User story | Acceptance criteria | Prototype |
|---|---|---|---|---|
| CR-01 | Must | As a provider admin, I want to share results with a partner account without copying data, so that I keep control and can revoke access instantly. | Results reach the consumer through a share; removing the account from the share removes access at once; no export or stage is used. | Done - `05_share_to_consumer.sql` |
| CR-02 | Must | As a provider analyst, I want personal fields masked, so that I can work without seeing PII. | Analyst sees `***MASKED***` for name and phone and only the domain of the email; privacy officer sees real values. | Done - masking policies in `03` |
| CR-03 | Must | As a provider admin, I want analysts to see only the regions they are entitled to. | With entitlement EMEA, an analyst query on bookings returns only EMEA rows; changing the mapping table changes access without redeploying. | Done - `BOOKINGS_REGION_RAP` |
| CR-04 | Must | As a partner analyst, I want to know how many of my guests are provider customers, by segment, so that I can size a joint campaign. | Overlap counts by region, loyalty tier and partner segment, with average bookings and spend; counts match an independent calculation on the sample data. | Done - `REFRESH_OVERLAP`, tested locally |
| CR-05 | Must | As a privacy officer, I want every released group to contain at least N customers, so that nobody can be singled out. | No row with fewer than `MIN_GROUP_SIZE` customers exists in any shared object; N below 2 is rejected; suppressed groups are counted in `AUDIT_LOG`. | Done - procedures + automated checks |
| CR-06 | Must | As a partner, I want to match on emails without sending them. | Only salted SHA-256 keys of normalised emails (lower case, trimmed) and a coarse segment leave the partner account; the salt is never stored in a table. | Done - `consumer/03` |
| CR-07 | Must | As a provider admin, I want each partner to see only its own results. | Consumer query returns rows for its own `PARTNER_ID` only; a consumer role with the same name as a provider role gets nothing extra. | Done - `CONSUMER_RESULTS_RAP` |
| CR-08 | Should | As a provider admin, I want results refreshed automatically. | A scheduled task refreshes all results daily at 06:00 Paris time and logs each run. | Done - `DAILY_CLEANROOM_REFRESH` |
| CR-09 | Should | As an operator, I want deployment checks, so that a bad release is caught before partners see it. | `deploy.py verify` fails if any check fails (policies attached, secure views, thresholds, partner isolation). | Done - `sql/checks` |
| CR-10 | Should | As a privacy officer, I want protection against differencing attacks (subtracting two released totals to reveal a suppressed group). | Released totals per dimension cannot be combined to recover a suppressed cell (secondary suppression or noise). | Not started |
| CR-11 | Could | As a partner, I want to approve each query template before it runs. | Two-sided approval workflow; unapproved templates cannot run. | Use Snowflake DCR / Databricks Clean Rooms |
| CR-12 | Could | As a provider, I want to support three or more parties in one collaboration. | Multi-party overlap with per-party entitlements. | Not started |
| CR-13 | Won't now | Activation of matched audiences to ad platforms. | - | Out of scope |

## 4. Non-functional requirements
| Area | Requirement |
|---|---|
| Security | No personal data in shared objects; all shared views are secure views; least-privilege roles. |
| Privacy | Salt of at least 16 characters agreed out of band; default minimum group size 25. |
| Auditability | Every refresh writes procedure, partner, rows written, groups suppressed and role to `AUDIT_LOG`. |
| Re-runnability | Every SQL script can be run again without errors or duplicate data. |
| Cost | X-Small warehouses with 60-second auto-suspend; consumer pays for its own queries. |
| Performance | Overlap refresh for 5k x 3k records completes in under a minute on X-Small. |

## 5. Known limitations of the prototype
* The provider computes the overlap, so it can see the partner's hashed keys. Salted hashes are
  pseudonymous data under GDPR, not anonymous; a managed clean room keeps both inputs hidden.
* No protection yet against differencing across overlapping aggregates (CR-10).
* One partner per deployment; more partners need extra rows in `CONSUMER_ENTITLEMENTS` and a share
  per partner account.

## 6. Dependencies
Two Snowflake accounts in the same organisation (or region) with ACCOUNTADMIN for first setup;
cross-region partners need replication or listing auto-fulfilment.
