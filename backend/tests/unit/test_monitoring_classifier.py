"""Unit tests for ActivityClassifier rules, AppStore integration, and domain normalization."""

from __future__ import annotations

from pathlib import Path

import pytest

from infinity.automation.app_registry import AppEntry
from infinity.automation.app_store import AppStore
from infinity.database.engine import DatabaseManager
from infinity.monitoring.classifier import ActivityClassifier, normalize_domain
from infinity.monitoring.repository import ActivityRepository

pytestmark = pytest.mark.unit


def test_normalize_domain_strips_scheme_www_port_and_path() -> None:
    assert normalize_domain("https://www.GitHub.com/user/repo?tab=1") == "github.com"
    assert normalize_domain("docs.python.org:443/3/library") == "docs.python.org"
    assert normalize_domain("chrome://extensions") == ""
    assert normalize_domain("not a domain!") == ""


def test_classifier_precedence_user_rule_then_app_store_then_defaults(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "cls.db")
    repo = ActivityRepository(db)
    app_store = AppStore(tmp_path / "apps.toml")
    app_store.upsert_app(
        AppEntry(
            name="Custom Reader",
            aliases=["reader"],
            category="learning",
            launch_type="exe",
            target=r"C:\Apps\reader.exe",
        )
    )

    classifier = ActivityClassifier(app_store, repo)

    assert classifier.classify("app", "reader.exe", subject="Custom Reader") == "learning"
    assert classifier.classify("app", "code.exe", subject="VS Code") == "productive"
    assert classifier.classify("website", "gist.github.com") == "productive"
    assert classifier.classify("website", "youtube.com") == "entertainment"
    assert classifier.classify("website", "unknown-example-site.test") == "unknown"

    repo.upsert_rule(kind="domain", pattern="youtube.com", category="learning")
    classifier.reload_rules()
    assert classifier.classify("website", "www.youtube.com") == "learning"
    db.dispose()
