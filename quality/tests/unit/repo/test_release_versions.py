"""VERSION, pyproject.toml and the newest dated CHANGELOG heading name the same release."""

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def test_version_files_agree():
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    dated = re.search(r"^## (\d{4}\.\d{1,2}\.\d{1,2}(?:\.\d+)?) ", (ROOT / "changelog" / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
    assert version == project
    assert dated and dated.group(1) == version, "the newest dated CHANGELOG heading should be the VERSION release"
