from pathlib import Path

import pytest

from cleanroom_lab.config import PATTERNS, ConfigError, Settings, placeholders, render_file
from cleanroom_lab.deploy import (CONSUMER_STEPS_AFTER_LOAD, CONSUMER_STEPS_BEFORE_LOAD,
                                  PROVIDER_STEPS_AFTER_LOAD, PROVIDER_STEPS_BEFORE_LOAD, main,
                                  render_all)

from .conftest import ROOT, SAMPLE_ENV

SQL_FILES = sorted((ROOT / "sql").rglob("*.sql"))


def test_every_deploy_step_exists():
    for rel in [*PROVIDER_STEPS_BEFORE_LOAD, *PROVIDER_STEPS_AFTER_LOAD,
                *CONSUMER_STEPS_BEFORE_LOAD, *CONSUMER_STEPS_AFTER_LOAD,
                "provider/06_run_overlap.sql", "checks/provider_checks.sql", "checks/consumer_checks.sql"]:
        assert (ROOT / "sql" / rel).exists(), rel


@pytest.mark.parametrize("path", SQL_FILES, ids=lambda p: str(p.relative_to(ROOT)))
def test_sql_placeholders_are_known_and_render(path, settings):
    assert placeholders(path.read_text()) <= set(PATTERNS)
    rendered = render_file(path, settings)
    assert "${" not in rendered


@pytest.mark.parametrize("path", SQL_FILES, ids=lambda p: str(p.relative_to(ROOT)))
def test_sql_splits_into_complete_statements(path, settings):
    split_statements = pytest.importorskip("snowflake.connector.util_text").split_statements
    from io import StringIO

    rendered = render_file(path, settings)
    assert rendered.count("$$") % 2 == 0
    statements = [s for s, _ in split_statements(StringIO(rendered), remove_comments=True) if s.strip()]
    assert statements, "file has no statements"
    for stmt in statements:
        if stmt.lstrip().upper().startswith("CREATE OR REPLACE PROCEDURE"):
            assert stmt.count("$$") == 2, "procedure body was split apart"


def test_injection_in_settings_is_rejected():
    env = dict(SAMPLE_ENV, MATCH_SALT="abc'; DROP TABLE X; --1234567")
    with pytest.raises(ConfigError):
        Settings.from_env(env)
    with pytest.raises(ConfigError):
        Settings.from_env(dict(SAMPLE_ENV, PARTNER_ID="p1 OR 1=1"))


def test_min_group_size_of_one_is_rejected():
    with pytest.raises(ConfigError, match="at least 2"):
        Settings.from_env(dict(SAMPLE_ENV, MIN_GROUP_SIZE="1"))


def test_missing_setting_is_reported(settings):
    s = Settings({k: v for k, v in settings.values.items() if k != "MATCH_SALT"})
    with pytest.raises(ConfigError, match="MATCH_SALT"):
        render_file(ROOT / "sql/consumer/03_hashes_and_share_back.sql", s)


def test_render_all_writes_every_file(settings, tmp_path):
    written = render_all(settings, tmp_path)
    assert len(written) == len(SQL_FILES)


def test_cli_render(monkeypatch, tmp_path):
    for k, v in SAMPLE_ENV.items():
        monkeypatch.setenv(k, v)
    assert main(["render", "--out", str(tmp_path), "--env-file", str(tmp_path / "none.env")]) == 0
    assert (tmp_path / "provider" / "04_results_and_procedures.sql").exists()
