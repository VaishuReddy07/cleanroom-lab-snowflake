"""Settings and SQL rendering.

SQL files use ${NAME} placeholders. Every value is validated against a strict pattern
before it is substituted, so a setting can never inject SQL.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

PLACEHOLDER = re.compile(r"\$\{([A-Z_][A-Z0-9_]*)\}")

PATTERNS = {
    "PROVIDER_ACCOUNT": r"^[A-Za-z0-9_]+\.[A-Za-z0-9_]+$",          # ORGNAME.ACCOUNTNAME
    "CONSUMER_ACCOUNT": r"^[A-Za-z0-9_]+\.[A-Za-z0-9_]+$",
    "PROVIDER_ACCOUNT_LOCATOR": r"^[A-Za-z0-9]+$",                   # e.g. AB12345
    "CONSUMER_ACCOUNT_LOCATOR": r"^[A-Za-z0-9]+$",
    "PARTNER_ID": r"^[A-Z][A-Z0-9_]{1,63}$",
    "MATCH_SALT": r"^[A-Za-z0-9_\-]{16,128}$",
    "MIN_GROUP_SIZE": r"^[0-9]{1,6}$",
    "DEPLOY_USER": r'^"[^"]{1,255}"$',                               # quoted exact user name
}


class ConfigError(ValueError):
    """A setting is missing or does not match its expected format."""


@dataclass
class Settings:
    values: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Settings":
        env = dict(os.environ if env is None else env)
        keys = [k for k in PATTERNS if k != "DEPLOY_USER"]
        values = {k: env[k].strip() for k in keys if env.get(k, "").strip()}
        values.setdefault("MIN_GROUP_SIZE", "25")
        s = cls(values)
        s.validate_present()
        return s

    def validate_present(self) -> None:
        for key, value in self.values.items():
            self._check(key, value)
        if "MIN_GROUP_SIZE" in self.values and int(self.values["MIN_GROUP_SIZE"]) < 2:
            raise ConfigError("MIN_GROUP_SIZE must be at least 2 (a group of 1 identifies a person)")

    @staticmethod
    def _check(key: str, value: str) -> None:
        pattern = PATTERNS.get(key)
        if pattern is None:
            raise ConfigError(f"unknown setting {key}")
        if not re.fullmatch(pattern, value):
            raise ConfigError(f"{key}={value!r} does not match the expected format {pattern}")

    def set(self, key: str, value: str) -> None:
        self._check(key, value)
        self.values[key] = value


def quote_user(name: str) -> str:
    if '"' in name:
        raise ConfigError("user names containing double quotes are not supported")
    return f'"{name}"'


def placeholders(sql: str) -> set[str]:
    return set(PLACEHOLDER.findall(sql))


def render(sql: str, settings: Settings) -> str:
    missing = sorted(placeholders(sql) - settings.values.keys())
    if missing:
        raise ConfigError(f"missing settings for placeholders: {', '.join(missing)}")
    return PLACEHOLDER.sub(lambda m: settings.values[m.group(1)], sql)


def render_file(path: str | Path, settings: Settings) -> str:
    return render(Path(path).read_text(encoding="utf-8"), settings)
