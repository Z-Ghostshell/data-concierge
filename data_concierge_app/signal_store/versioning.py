"""Semver helpers for signal data versions (major.minor.patch, numeric components)."""

from __future__ import annotations

import re

VERSION_PATTERN = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")

DEFAULT_SIGNAL_VERSION = "0.0.0"
DEFAULT_NEXT_SIGNAL_VERSION = "0.0.1"


def validate_version(version: str) -> str:
    match = VERSION_PATTERN.match(version.strip())
    if not match:
        raise ValueError(f"invalid signal version {version!r}; expected major.minor.patch with numeric components")
    return f"{int(match.group(1))}.{int(match.group(2))}.{int(match.group(3))}"


def parse_version(version: str) -> tuple[int, int, int]:
    normalized = validate_version(version)
    major, minor, patch = normalized.split(".")
    return int(major), int(minor), int(patch)


def bump_patch(version: str) -> str:
    major, minor, patch = parse_version(version)
    return f"{major}.{minor}.{patch + 1}"
