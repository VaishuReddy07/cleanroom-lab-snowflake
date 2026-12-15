# Clean Room Capability - One-Page Value Proposition

## The problem
A travel company and its partners (hotels, airlines, card issuers) want to answer questions such as
*"How many of our customers are also your guests, and what do they spend?"*. Today that means sending
customer files to each other or to a third party. Files leave the owner's control, take weeks to
approve legally, and are out of date by the time they arrive.

## Who it is for
| Customer | Job to be done |
|---|---|
| Partnerships / marketing lead at the data provider | Prove the value of a partnership with numbers before signing |
| Partner analyst (consumer) | Size a joint campaign audience without receiving anyone's personal data |
| Privacy / DPO office | Approve collaborations quickly because no personal data is exchanged |

## What the capability does
1. **Shares without copying.** Results are delivered through Secure Data Sharing; nothing is exported.
2. **Matches without revealing.** Both sides convert emails to salted SHA-256 keys inside their own
   account; only keys and a coarse segment are compared.
3. **Releases only safe aggregates.** Every result group must contain at least `MIN_GROUP_SIZE`
   customers (25 by default); smaller groups are suppressed and counted in an audit log.
4. **Governs by policy, not by trust.** Masking policies hide PII from internal analysts, row access
   policies limit regions, and each partner sees only its own results.

## Value
| For | Before | With the clean room |
|---|---|---|
| Time to first insight | Weeks of file transfer and legal review | Same day once both accounts are connected |
| Privacy risk | Raw files at a partner or agency | No personal data leaves either account |
| Freshness | One-off snapshot | Daily refresh by a scheduled task |
| Cost | Custom pipelines per partner | Reusable SQL procedures; consumer pays its own query compute |

## Proof from the prototype (sample data)
5,000 provider customers and 3,000 partner guests, 1,200 real overlaps (with mixed case and stray
spaces in emails) were all matched. At a minimum group size of 25, 17 of 36 segment groups were
released (971 customers) and 19 small groups were suppressed, with no group under 25 reaching
the partner.

## What success looks like
* A new partner can be onboarded in under one day.
* Zero rows with personal data in any shared object (checked automatically after every deployment).
* At least three partner use cases (overlap, demand by destination, campaign sizing) on one platform.

## Out of scope for the prototype
Differential privacy noise, query templates approved by both sides, multi-party (3+) collaborations
and activation to ad platforms. These are covered by managed products (Snowflake Data Clean Rooms,
Databricks Clean Rooms, AWS Clean Rooms) and are listed as later priorities in the requirements.
