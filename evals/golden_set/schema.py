"""Pydantic schema for synthetic golden set fixtures and manifest."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from lfai_schema import CASE_SCHEMA_VERSION, CaseCard


class SyntheticDocumentInput(BaseModel):
    """Synthetic document text input for golden set evaluation."""

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    file_name: str = Field(min_length=1)
    doc_kind: Literal["contract", "act", "waybill", "invoice", "correspondence"]
    text: str = Field(min_length=1)


class GoldenCaseFixture(BaseModel):
    """Single synthetic golden set case with expected CaseCard ground truth."""

    model_config = ConfigDict(extra="forbid")

    case_key: str = Field(min_length=1)
    is_synthetic: Literal[True]
    category: Literal["supply", "rent", "services", "contractor", "stop_factor"]
    documents: list[SyntheticDocumentInput] = Field(min_length=1)
    expected_stop_factors: list[str] = Field(default_factory=list)
    expected_case_card: CaseCard


class GoldenSetManifest(BaseModel):
    """Manifest tracking all golden set fixtures (empty in Phase 0)."""

    model_config = ConfigDict(extra="forbid")

    version: str = Field(default="0.1.0")
    case_schema_version: str = Field(default=CASE_SCHEMA_VERSION)
    target_case_count: int = Field(default=50, ge=1)
    case_paths: list[str] = Field(default_factory=list, alias="cases")
