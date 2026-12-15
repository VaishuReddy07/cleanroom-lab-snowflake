import pandas as pd
import pytest

from cleanroom_lab.local_cleanroom import PII_COLUMNS, run
from cleanroom_lab.matching import normalise_email

SALT = "test-salt-0123456789"


def test_overlap_counts_match_an_independent_calculation(data_dir):
    res = run(data_dir, SALT, "P1", 2)
    customers = pd.read_csv(data_dir / "provider_customers.csv")
    guests = pd.read_csv(data_dir / "partner_guests.csv")
    expected = len(set(customers["EMAIL"].map(normalise_email)) & set(guests["EMAIL"].map(normalise_email)))
    assert int(res["run_summary"].loc[0, "total_matched"]) == expected == 1200


@pytest.mark.parametrize("k", [2, 25, 60])
def test_no_released_group_is_below_the_minimum(data_dir, k):
    res = run(data_dir, SALT, "P1", k)
    assert (res["overlap_summary"]["OVERLAP_CUSTOMERS"] >= k).all()
    assert (res["destination_demand"]["CUSTOMERS"] >= k).all()


def test_higher_threshold_suppresses_more(data_dir):
    low = run(data_dir, SALT, "P1", 5)["run_summary"].loc[0]
    high = run(data_dir, SALT, "P1", 60)["run_summary"].loc[0]
    assert high["groups_suppressed"] > low["groups_suppressed"]
    assert low["groups_released"] + low["groups_suppressed"] == low["groups_total"]


def test_outputs_carry_no_personal_columns(data_dir):
    res = run(data_dir, SALT, "P1", 25)
    for df in res.values():
        assert not PII_COLUMNS & set(df.columns)


def test_group_of_one_is_refused(data_dir):
    with pytest.raises(ValueError):
        run(data_dir, SALT, "P1", 1)
