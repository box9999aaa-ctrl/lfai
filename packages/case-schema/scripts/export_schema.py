"""Export CaseCard JSON Schema and deterministic TypeScript contract."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from lfai_schema.case_card import (
    CASE_SCHEMA_VERSION,
    CASE_STATUS_TO_CLIENT_STAGE,
    DEFAULT_CONFIDENCE_THRESHOLD,
    CaseCard,
    CaseStatus,
    ClientTimelineStage,
)

GENERATED_DIR = Path(__file__).resolve().parent.parent / "generated"
SCHEMA_PATH = GENERATED_DIR / "case-card.schema.json"
TS_PATH = GENERATED_DIR / "case-card.ts"


def _sanitize_ts_name(raw: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", raw)


def _ts_type_from_schema(schema: dict[str, Any], defs: dict[str, Any]) -> str:
    if "$ref" in schema:
        ref_name = schema["$ref"].split("/")[-1]
        if ref_name.startswith("ExtractedField_") and ref_name in defs:
            value_schema = defs[ref_name].get("properties", {}).get("value", {})
            value_type = _non_null_ts_type(value_schema, defs)
            return f"ExtractedField<{value_type}>"
        if ref_name.startswith("CalculatedValue_") and ref_name in defs:
            value_schema = defs[ref_name].get("properties", {}).get("value", {})
            value_type = _ts_type_from_schema(value_schema, defs)
            return f"CalculatedValue<{value_type}>"
        return _sanitize_ts_name(ref_name)

    if "enum" in schema:
        return " | ".join(json.dumps(val) for val in schema["enum"])

    if "const" in schema:
        return json.dumps(schema["const"])

    if "anyOf" in schema:
        parts = [_ts_type_from_schema(option, defs) for option in schema["anyOf"]]
        deduped = list(dict.fromkeys(parts))
        return " | ".join(deduped)

    schema_type = schema.get("type")
    if schema_type == "string":
        return "string"
    if schema_type in ("integer", "number"):
        return "number"
    if schema_type == "boolean":
        return "boolean"
    if schema_type == "null":
        return "null"
    if schema_type == "array":
        item_type = _ts_type_from_schema(schema.get("items", {}), defs)
        return f"Array<{item_type}>"
    if schema_type == "object":
        return "Record<string, unknown>"

    return "unknown"


def _non_null_ts_type(schema: dict[str, Any], defs: dict[str, Any]) -> str:
    if "anyOf" in schema:
        non_null = [opt for opt in schema["anyOf"] if opt.get("type") != "null"]
        if non_null:
            parts = [_ts_type_from_schema(opt, defs) for opt in non_null]
            return " | ".join(dict.fromkeys(parts))
    return _ts_type_from_schema(schema, defs)


def _render_interface(name: str, obj_schema: dict[str, Any], defs: dict[str, Any]) -> list[str]:
    required = set(obj_schema.get("required", []))
    props: dict[str, Any] = obj_schema.get("properties", {})
    out = [f"export interface {name} {{"]
    for prop_name, prop_schema in props.items():
        optional = "" if prop_name in required else "?"
        ts_type = _ts_type_from_schema(prop_schema, defs)
        out.append(f"  {prop_name}{optional}: {ts_type};")
    out.append("}")
    out.append("")
    return out


def _render_ts(json_schema: dict[str, Any]) -> str:
    lines: list[str] = [
        "/* eslint-disable */",
        "// AUTO-GENERATED from packages/case-schema/src/lfai_schema/case_card.py.",
        "// Do not edit manually; run `make schema-sync` after schema changes.",
        "",
        f"export const CASE_SCHEMA_VERSION = {json.dumps(CASE_SCHEMA_VERSION)} as const;",
        f"export const DEFAULT_CONFIDENCE_THRESHOLD = {DEFAULT_CONFIDENCE_THRESHOLD} as const;",
        "",
        "export interface ExtractedField<T> {",
        "  value?: T | null;",
        "  source?: FieldSource | null;",
        "  confidence?: number;",
        "}",
        "",
        "export interface CalculatedValue<T> {",
        "  value: T;",
        "  formula: string;",
        "  source_refs?: Array<FieldSource>;",
        "}",
        "",
    ]

    defs: dict[str, Any] = json_schema.get("$defs", {})
    for def_name, def_schema in sorted(defs.items()):
        if def_name.startswith(("ExtractedField_", "CalculatedValue_")):
            continue
        ts_name = _sanitize_ts_name(def_name)
        if "enum" in def_schema:
            union = " | ".join(json.dumps(v) for v in def_schema["enum"])
            lines.append(f"export type {ts_name} = {union};")
            lines.append("")
        elif def_schema.get("type") == "object":
            lines.extend(_render_interface(ts_name, def_schema, defs))
        else:
            lines.append(f"export type {ts_name} = {_ts_type_from_schema(def_schema, defs)};")
            lines.append("")

    stage_union = " | ".join(json.dumps(s.value) for s in ClientTimelineStage)
    lines.append(f"export type ClientTimelineStage = {stage_union};")
    lines.append("")
    lines.append(
        "export const CASE_STATUS_TO_CLIENT_STAGE: Record<CaseStatus, ClientTimelineStage> = {"
    )
    for status in CaseStatus:
        stage = CASE_STATUS_TO_CLIENT_STAGE[status]
        lines.append(f"  {json.dumps(status.value)}: {json.dumps(stage.value)},")
    lines.append("};")
    lines.append("")

    lines.extend(_render_interface("CaseCard", json_schema, defs))
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify generated schema files are up to date without overwriting.",
    )
    args = parser.parse_args()

    json_schema = CaseCard.model_json_schema()
    schema_text = json.dumps(json_schema, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    ts_text = _render_ts(json_schema)

    if args.check:
        errors: list[str] = []
        if not SCHEMA_PATH.exists() or SCHEMA_PATH.read_text(encoding="utf-8") != schema_text:
            errors.append(f"Out-of-date JSON schema: {SCHEMA_PATH}")
        if not TS_PATH.exists() or TS_PATH.read_text(encoding="utf-8") != ts_text:
            errors.append(f"Out-of-date TypeScript schema: {TS_PATH}")
        if errors:
            for err in errors:
                print(err, file=sys.stderr)
            print("Run `make schema-sync` to regenerate.", file=sys.stderr)
            return 1
        print("CaseCard schema artifacts are in sync.")
        return 0

    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    SCHEMA_PATH.write_text(schema_text, encoding="utf-8", newline="\n")
    TS_PATH.write_text(ts_text, encoding="utf-8", newline="\n")
    print(f"Generated {SCHEMA_PATH} and {TS_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
