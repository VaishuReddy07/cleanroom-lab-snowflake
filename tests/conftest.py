from pathlib import Path

import pytest

from cleanroom_lab.config import Settings
from cleanroom_lab.generate_data import write

ROOT = Path(__file__).resolve().parents[1]

SAMPLE_ENV = {
    "PROVIDER_ACCOUNT": "MYORG.PROVIDER_ACCT",
    "CONSUMER_ACCOUNT": "MYORG.CONSUMER_ACCT",
    "PROVIDER_ACCOUNT_LOCATOR": "CD67890",
    "CONSUMER_ACCOUNT_LOCATOR": "AB12345",
    "PARTNER_ID": "HOTEL_PARTNER_01",
    "MIN_GROUP_SIZE": "25",
    "MATCH_SALT": "test-salt-0123456789",
}


@pytest.fixture()
def settings():
    s = Settings.from_env(SAMPLE_ENV)
    s.set("DEPLOY_USER", '"DEPLOYER"')
    return s


@pytest.fixture(scope="session")
def data_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("data")
    write(d, seed=7)
    return d
