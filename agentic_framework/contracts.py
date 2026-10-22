"""Closed, deliberately narrow Agentic Contract Profile 0.1 evaluator."""

from __future__ import annotations

from collections.abc import Mapping
import datetime as dt
import json
from pathlib import Path
import re
from typing import Any

from .diagnostics import Diagnostic, FrameworkError
from .paths import validate_repo_relative_path


PROFILE_ID = "agentic-contract/v0.1"
TOP_LEVEL_KEYS = {"contract", "artifact_format", "root"}
RULE_KEYS = {
    "kind",
    "required",
    "fields",
    "allow_unknown",
    "items",
    "allowed",
    "equals",
    "min_length",
    "max_length",
    "min_items",
    "max_items",
    "unique",
    "min_value",
    "max_value",
    "semantic",
}
KINDS = {"object", "array", "string", "integer", "boolean"}
SEMANTICS = {
    "artifact-id",
    "rfc3339-offset",
    "repo-relative-path",
    "skill-name",
}

_ARTIFACT_ID = re.compile(r"^[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*$")
_RFC3339_OFFSET = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)
_SKILL_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _contract_error(location: str, message: str) -> FrameworkError:
    return FrameworkError("CONTRACT_DEFINITION", f"{location}: {message}")


def _validate_rule_definition(
    rule: Any, location: str, *, required_allowed: bool = False
) -> None:
    if not isinstance(rule, dict):
        raise _contract_error(location, "rule must be an object")
    unknown = set(rule) - RULE_KEYS
    if unknown:
        raise _contract_error(location, f"unsupported keys: {', '.join(sorted(unknown))}")

    kind = rule.get("kind")
    if kind not in KINDS:
        raise _contract_error(location, f"kind must be one of {', '.join(sorted(KINDS))}")
    if "required" in rule and type(rule["required"]) is not bool:
        raise _contract_error(location, "required must be a boolean")
    if "required" in rule and not required_allowed:
        raise _contract_error(location, "required is allowed only on object fields")
    if "allow_unknown" in rule and type(rule["allow_unknown"]) is not bool:
        raise _contract_error(location, "allow_unknown must be a boolean")
    if "unique" in rule and type(rule["unique"]) is not bool:
        raise _contract_error(location, "unique must be a boolean")

    for key in (
        "min_length",
        "max_length",
        "min_items",
        "max_items",
        "min_value",
        "max_value",
    ):
        if key in rule and type(rule[key]) is not int:
            raise _contract_error(location, f"{key} must be an integer")
        if key in rule and rule[key] < 0 and key.startswith(("min_length", "max_length", "min_items", "max_items")):
            raise _contract_error(location, f"{key} must not be negative")

    if "allowed" in rule and not isinstance(rule["allowed"], list):
        raise _contract_error(location, "allowed must be an array")
    if "allowed" in rule and "equals" in rule:
        raise _contract_error(location, "allowed and equals are mutually exclusive")
    if "allowed" in rule:
        rendered = [json.dumps(item, sort_keys=True) for item in rule["allowed"]]
        if len(rendered) != len(set(rendered)):
            raise _contract_error(location, "allowed values must be unique")
        if any(not _type_matches(item, kind) for item in rule["allowed"]):
            raise _contract_error(location, "allowed values must match kind")
    if "equals" in rule and not _type_matches(rule["equals"], kind):
        raise _contract_error(location, "equals value must match kind")
    if "semantic" in rule and rule["semantic"] not in SEMANTICS:
        raise _contract_error(location, f"unsupported semantic: {rule['semantic']!r}")
    if "semantic" in rule and kind != "string":
        raise _contract_error(location, "semantic requires kind=string")

    if kind != "string" and ({"min_length", "max_length"} & set(rule)):
        raise _contract_error(location, "min_length and max_length require kind=string")
    if kind != "integer" and ({"min_value", "max_value"} & set(rule)):
        raise _contract_error(location, "min_value and max_value require kind=integer")
    if "min_length" in rule and "max_length" in rule:
        if rule["min_length"] > rule["max_length"]:
            raise _contract_error(location, "min_length must not exceed max_length")
    if "min_value" in rule and "max_value" in rule:
        if rule["min_value"] > rule["max_value"]:
            raise _contract_error(location, "min_value must not exceed max_value")

    if kind == "object":
        fields = rule.get("fields", {})
        if not isinstance(fields, dict):
            raise _contract_error(location, "fields must be an object")
        for name, child in fields.items():
            if not isinstance(name, str) or not name:
                raise _contract_error(location, "field names must be non-empty strings")
            _validate_rule_definition(
                child,
                f"{location}.fields.{name}",
                required_allowed=True,
            )
    elif "fields" in rule or "allow_unknown" in rule:
        raise _contract_error(location, "fields and allow_unknown require kind=object")

    if kind == "array":
        if "items" not in rule:
            raise _contract_error(location, "array rules require items")
        _validate_rule_definition(rule["items"], f"{location}.items")
    elif "items" in rule or "unique" in rule:
        raise _contract_error(location, "items and unique require kind=array")
    if kind != "array" and ({"min_items", "max_items"} & set(rule)):
        raise _contract_error(location, "min_items and max_items require kind=array")
    if "min_items" in rule and "max_items" in rule:
        if rule["min_items"] > rule["max_items"]:
            raise _contract_error(location, "min_items must not exceed max_items")


def load_contract(path: Path) -> dict[str, Any]:
    def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise FrameworkError(
                    "CONTRACT_DEFINITION", f"duplicate JSON key: {key}"
                )
            result[key] = value
        return result

    try:
        contract = json.loads(
            path.read_text(encoding="utf-8"),
            object_pairs_hook=reject_duplicate_keys,
        )
    except FrameworkError:
        raise
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise FrameworkError("CONTRACT_READ", f"{path}: {exc}") from exc
    if not isinstance(contract, dict):
        raise FrameworkError("CONTRACT_DEFINITION", "contract root must be an object")
    unknown = set(contract) - TOP_LEVEL_KEYS
    missing = TOP_LEVEL_KEYS - set(contract)
    if unknown:
        raise FrameworkError(
            "CONTRACT_DEFINITION",
            f"unsupported top-level keys: {', '.join(sorted(unknown))}",
        )
    if missing:
        raise FrameworkError(
            "CONTRACT_DEFINITION",
            f"missing top-level keys: {', '.join(sorted(missing))}",
        )
    if contract["contract"] != PROFILE_ID:
        raise FrameworkError(
            "CONTRACT_PROFILE", f"unsupported contract profile: {contract['contract']!r}"
        )
    if not isinstance(contract["artifact_format"], str):
        raise FrameworkError("CONTRACT_DEFINITION", "artifact_format must be a string")
    _validate_rule_definition(contract["root"], "root")
    root = contract["root"]
    format_rule = root.get("fields", {}).get("format") if root["kind"] == "object" else None
    if (
        not isinstance(format_rule, dict)
        or format_rule.get("kind") != "string"
        or not format_rule.get("required", False)
        or format_rule.get("equals") != contract["artifact_format"]
    ):
        raise FrameworkError(
            "CONTRACT_DEFINITION",
            "artifact_format must match a required root.fields.format string equality",
        )
    return contract


def _type_matches(value: Any, kind: str) -> bool:
    if kind == "object":
        return isinstance(value, Mapping)
    if kind == "array":
        return isinstance(value, list)
    if kind == "string":
        return isinstance(value, str)
    if kind == "integer":
        return type(value) is int
    if kind == "boolean":
        return type(value) is bool
    return False


def _semantic_error(value: str, semantic: str) -> str | None:
    if semantic == "artifact-id" and not _ARTIFACT_ID.fullmatch(value):
        return "must be an uppercase hyphenated artifact ID"
    if semantic == "skill-name" and not _SKILL_NAME.fullmatch(value):
        return "must be a lowercase hyphenated name"
    if semantic == "rfc3339-offset":
        if not _RFC3339_OFFSET.fullmatch(value):
            return "must be an RFC 3339 timestamp with an explicit offset"
        try:
            dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return "must be a real RFC 3339 date and time"
    if semantic == "repo-relative-path":
        try:
            validate_repo_relative_path(value)
        except FrameworkError as exc:
            return exc.message
    return None


def evaluate_contract(
    value: Any,
    contract: Mapping[str, Any],
    *,
    display_path: str,
) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []

    def add(location: str, code: str, message: str) -> None:
        diagnostics.append(Diagnostic(display_path, code, message, location))

    def visit(current: Any, rule: Mapping[str, Any], location: str) -> None:
        kind = rule["kind"]
        if not _type_matches(current, kind):
            add(location, "FIELD_TYPE", f"expected {kind}, got {type(current).__name__}")
            return

        if "equals" in rule and current != rule["equals"]:
            add(location, "FIELD_EQUALS", f"must equal {rule['equals']!r}")
        if "allowed" in rule and current not in rule["allowed"]:
            add(location, "FIELD_ALLOWED", f"value {current!r} is not allowed")

        if kind == "object":
            fields = rule.get("fields", {})
            for name, child in fields.items():
                child_location = f"{location}.{name}" if location else name
                if name not in current:
                    if child.get("required", False):
                        add(child_location, "FIELD_REQUIRED", "required field is missing")
                else:
                    visit(current[name], child, child_location)
            if not rule.get("allow_unknown", False):
                for name in sorted(set(current) - set(fields)):
                    child_location = f"{location}.{name}" if location else name
                    add(child_location, "FIELD_UNKNOWN", "unknown framework field")

        if kind == "array":
            if "min_items" in rule and len(current) < rule["min_items"]:
                add(location, "FIELD_MIN_ITEMS", f"requires at least {rule['min_items']} items")
            if "max_items" in rule and len(current) > rule["max_items"]:
                add(location, "FIELD_MAX_ITEMS", f"allows at most {rule['max_items']} items")
            if rule.get("unique", False):
                rendered = [json.dumps(item, sort_keys=True) for item in current]
                if len(rendered) != len(set(rendered)):
                    add(location, "FIELD_UNIQUE", "array items must be unique")
            for index, child in enumerate(current):
                visit(child, rule["items"], f"{location}[{index}]")

        if kind == "string":
            if "min_length" in rule and len(current) < rule["min_length"]:
                add(location, "FIELD_MIN_LENGTH", f"requires at least {rule['min_length']} characters")
            if "max_length" in rule and len(current) > rule["max_length"]:
                add(location, "FIELD_MAX_LENGTH", f"allows at most {rule['max_length']} characters")
            if "semantic" in rule:
                message = _semantic_error(current, rule["semantic"])
                if message:
                    add(location, "FIELD_SEMANTIC", message)

        if kind == "integer":
            if "min_value" in rule and current < rule["min_value"]:
                add(location, "FIELD_MIN_VALUE", f"must be at least {rule['min_value']}")
            if "max_value" in rule and current > rule["max_value"]:
                add(location, "FIELD_MAX_VALUE", f"must be at most {rule['max_value']}")

    visit(value, contract["root"], "")
    return sorted(diagnostics, key=Diagnostic.sort_key)
