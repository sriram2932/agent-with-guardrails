"""Shared fixtures: build a fresh sample DB and docs in a temp dir."""

import os
import shutil
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from scripts.build_sample_db import build  # noqa: E402


@pytest.fixture()
def sample_db(tmp_path):
    db_path = str(tmp_path / "sample.db")
    count = build(
        os.path.join(REPO_ROOT, "data", "sample_boq.csv"),
        db_path,
    )
    assert count == 14
    return db_path


@pytest.fixture()
def docs_dir():
    return os.path.join(REPO_ROOT, "data", "docs")


@pytest.fixture()
def log_path(tmp_path):
    return str(tmp_path / "tool_calls.jsonl")


@pytest.fixture()
def tmp_docs(tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    (folder / "a.md").write_text(
        "# Concrete notes\nCuring keeps concrete damp for 7 days.\n", encoding="utf-8"
    )
    (folder / "b.md").write_text(
        "# Safety notes\nWear a helmet on site at all times.\n", encoding="utf-8"
    )
    return str(folder)
