"""Tests for the Phase 0 empty golden set scaffold."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from evals.golden_set.loader import load_golden_set
from evals.golden_set.schema import GoldenCaseFixture
from lfai_schema import CASE_SCHEMA_VERSION


def test_empty_golden_set_manifest_loads() -> None:
    manifest, fixtures = load_golden_set()
    assert manifest.case_schema_version == CASE_SCHEMA_VERSION
    assert manifest.target_case_count == 50
    assert fixtures == []


def test_golden_set_rejects_non_synthetic_fixture() -> None:
    with pytest.raises(ValidationError):
        GoldenCaseFixture.model_validate(
            {
                "case_key": "invalid-real-case",
                "is_synthetic": False,
                "category": "supply",
                "documents": [
                    {
                        "document_id": "d1",
                        "file_name": "doc.txt",
                        "doc_kind": "contract",
                        "text": "sample",
                    }
                ],
                "expected_case_card": {},
            }
        )
