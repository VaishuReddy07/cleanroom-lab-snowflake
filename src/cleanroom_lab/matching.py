"""Match-key rule shared by provider and partner.

Must stay identical to the Snowflake expression used in SQL:
    SHA2(LOWER(TRIM(EMAIL)) || '<salt>', 256)
TRIM in Snowflake removes leading/trailing spaces, so we strip spaces only.
"""
from __future__ import annotations

import hashlib


def normalise_email(email: str) -> str:
    return email.strip(" ").lower()


def match_key(email: str, salt: str) -> str:
    return hashlib.sha256((normalise_email(email) + salt).encode("utf-8")).hexdigest()
