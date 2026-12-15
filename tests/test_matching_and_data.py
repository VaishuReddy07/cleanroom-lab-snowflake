import hashlib

import pandas as pd

from cleanroom_lab.generate_data import generate
from cleanroom_lab.matching import match_key, normalise_email


def test_normalisation_trims_spaces_and_lowercases():
    assert normalise_email("  Alex.Martin@Example.COM ") == "alex.martin@example.com"


def test_match_key_equals_snowflake_sha2_rule():
    # Snowflake: SHA2(LOWER(TRIM(EMAIL)) || salt, 256) returns lowercase hex
    expected = hashlib.sha256(b"alex@example.com" + b"salt-0000000000000").hexdigest()
    assert match_key(" ALEX@example.com ", "salt-0000000000000") == expected


def test_salt_changes_the_key():
    assert match_key("a@b.com", "salt-aaaaaaaaaaaaaaa") != match_key("a@b.com", "salt-bbbbbbbbbbbbbbb")


def test_generator_is_deterministic_and_consistent():
    a, b = generate(seed=1), generate(seed=1)
    for name in a:
        pd.testing.assert_frame_equal(a[name], b[name])
    c = a["provider_customers"]
    assert c["CUSTOMER_ID"].is_unique and c["EMAIL"].is_unique
    assert set(a["provider_bookings"]["CUSTOMER_ID"]) <= set(c["CUSTOMER_ID"])
    assert a["partner_guests"]["GUEST_ID"].is_unique


def test_generator_overlap_matches_request():
    d = generate(n_guests=1000, overlap_rate=0.3, seed=3)
    provider = set(d["provider_customers"]["EMAIL"].map(normalise_email))
    partner = set(d["partner_guests"]["EMAIL"].map(normalise_email))
    assert len(provider & partner) == 300
