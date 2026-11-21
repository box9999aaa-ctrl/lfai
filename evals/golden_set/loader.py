"""Loader and validator for the golden set manifest and synthetic fixtures."""

from __future__ import annotations

import json
from pathlib import Path

from evals.golden_set.schema import GoldenCaseFixture, GoldenSetManifest

GOLDEN_SET_DIR = Path(__file__).resolve().parent
DEFAULT_MANIFEST_PATH = GOLDEN_SET_DIR / "manifest.json"


def load_golden_set(
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
) -> tuple[GoldenSetManifest, list[GoldenCaseFixture]]:
    """Load and validate the golden set manifest and all listed synthetic fixtures."""
    raw_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest = GoldenSetManifest.model_validate(raw_manifest)

    fixtures: list[GoldenCaseFixture] = []
    base_dir = manifest_path.parent
    for rel_path in manifest.case_paths:
        fixture_path = (base_dir / rel_path).resolve()
        raw_fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        fixtures.append(GoldenCaseFixture.model_validate(raw_fixture))

    return manifest, fixtures
