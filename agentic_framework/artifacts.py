"""Validation of the five canonical v0.1 project records."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any

from .contracts import evaluate_contract, load_contract
from .diagnostics import Diagnostic, FrameworkError
from .frontmatter import ParsedMarkdown, parse_markdown
from .paths import resolve_repo_path


@dataclass(frozen=True, slots=True)
class ArtifactSpec:
    contract_file: str
    headings: tuple[str, ...]


SPECS = {
    "project": ArtifactSpec(
        "project.contract.json",
        (
            "Purpose and success criteria",
            "Boundaries and non-goals",
            "Canonical sources",
            "Constraints",
        ),
    ),
    "instructions": ArtifactSpec(
        "instructions.contract.json",
        ("Universal rules", "Project conventions", "Approval boundaries"),
    ),
    "commands": ArtifactSpec(
        "commands.contract.json", ("Usage", "Command policy")
    ),
    "task": ArtifactSpec(
        "task.contract.json",
        (
            "Goal",
            "Scope",
            "Non-goals",
            "Acceptance criteria",
            "Constraints and context",
            "Plan",
            "Verification",
            "Approvals and unknowns",
            "Progress",
        ),
    ),
    "handoff": ArtifactSpec(
        "handoff.contract.json",
        (
            "Summary",
            "Changed paths",
            "Verification",
            "Uncertainty",
            "Blockers",
            "Approvals",
            "Next action",
        ),
    ),
}

_ACCEPTANCE_LINE = re.compile(r"^- (AC-\d{3}):\s+\S.*$")
_COMMAND_VERIFICATION_LINE = re.compile(
    r"^- (AC-\d{3}) -> command:([a-z0-9]+(?:-[a-z0-9]+)*)$"
)
_MANUAL_VERIFICATION_LINE = re.compile(r"^- (AC-\d{3}) -> manual:(\S.*)$")


def _sections(
    body: str, required: tuple[str, ...], display_path: str
) -> tuple[dict[str, list[str]], list[Diagnostic]]:
    diagnostics: list[Diagnostic] = []
    found: dict[str, list[str]] = {}
    current: str | None = None
    fence_marker: tuple[str, int] | None = None

    for line_number, raw_line in enumerate(body.splitlines(), start=1):
        fence_match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", raw_line)
        if fence_match:
            run = fence_match.group(1)
            remainder = fence_match.group(2)
            if fence_marker is None:
                fence_marker = (run[0], len(run))
            elif (
                run[0] == fence_marker[0]
                and len(run) >= fence_marker[1]
                and not remainder.strip()
            ):
                fence_marker = None
            if current is not None:
                found[current].append(raw_line)
            continue

        if fence_marker is None and raw_line.startswith("## "):
            heading = raw_line[3:]
            if heading in required:
                if heading in found:
                    diagnostics.append(
                        Diagnostic(
                            display_path,
                            "BODY_HEADING_DUPLICATE",
                            f"required heading appears more than once: {heading}",
                            f"line {line_number}",
                        )
                    )
                else:
                    found[heading] = []
                current = heading
            else:
                current = None
            continue

        if current is not None:
            found[current].append(raw_line)

    for heading in required:
        if heading not in found:
            diagnostics.append(
                Diagnostic(
                    display_path,
                    "BODY_HEADING_MISSING",
                    f"required H2 heading is missing: {heading}",
                )
            )
        elif not any(line.strip() for line in found[heading]):
            diagnostics.append(
                Diagnostic(
                    display_path,
                    "BODY_SECTION_EMPTY",
                    f"required section is empty: {heading}",
                )
            )

    return found, diagnostics


def _read_artifact(
    root: Path,
    raw_path: str,
    spec: ArtifactSpec,
    contract_directory: Path,
) -> tuple[ParsedMarkdown | None, list[Diagnostic], Path | None]:
    diagnostics: list[Diagnostic] = []
    display_path = raw_path.replace("\\", "/")
    try:
        resolved = resolve_repo_path(
            root,
            raw_path,
            require_exists=True,
            require_regular_file=True,
        )
    except FrameworkError as exc:
        return None, [Diagnostic(display_path, exc.code, exc.message)], None

    try:
        parsed = parse_markdown(resolved)
    except FrameworkError as exc:
        return None, [Diagnostic(display_path, exc.code, exc.message)], resolved

    contract = load_contract(contract_directory / spec.contract_file)
    diagnostics.extend(
        evaluate_contract(parsed.metadata, contract, display_path=display_path)
    )
    _, body_diagnostics = _sections(parsed.body, spec.headings, display_path)
    diagnostics.extend(body_diagnostics)
    return parsed, diagnostics, resolved


def _validate_task_body(
    sections: dict[str, list[str]],
    command_ids: set[str],
    display_path: str,
) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    criteria: list[str] = []
    for line in sections.get("Acceptance criteria", []):
        if not line.strip():
            continue
        match = _ACCEPTANCE_LINE.fullmatch(line)
        if not match:
            diagnostics.append(
                Diagnostic(
                    display_path,
                    "TASK_ACCEPTANCE_LINE",
                    "acceptance criteria must use '- AC-NNN: description'",
                    "Acceptance criteria",
                )
            )
            continue
        criteria.append(match.group(1))

    if not criteria:
        diagnostics.append(
            Diagnostic(
                display_path,
                "TASK_ACCEPTANCE_EMPTY",
                "at least one acceptance criterion is required",
                "Acceptance criteria",
            )
        )
    if len(criteria) != len(set(criteria)):
        diagnostics.append(
            Diagnostic(
                display_path,
                "TASK_ACCEPTANCE_DUPLICATE",
                "acceptance criterion IDs must be unique",
                "Acceptance criteria",
            )
        )

    mapped: list[str] = []
    for line in sections.get("Verification", []):
        if not line.strip():
            continue
        command_match = _COMMAND_VERIFICATION_LINE.fullmatch(line)
        manual_match = _MANUAL_VERIFICATION_LINE.fullmatch(line)
        if not command_match and not manual_match:
            diagnostics.append(
                Diagnostic(
                    display_path,
                    "TASK_VERIFICATION_LINE",
                    "verification must use command:command-id or manual:procedure",
                    "Verification",
                )
            )
            continue
        if manual_match:
            criterion_id = manual_match.group(1)
            mapped.append(criterion_id)
            if criterion_id not in criteria:
                diagnostics.append(
                    Diagnostic(
                        display_path,
                        "TASK_VERIFICATION_UNKNOWN_AC",
                        f"verification refers to unknown criterion {criterion_id}",
                        "Verification",
                    )
                )
            continue
        assert command_match is not None
        criterion_id, command_id = command_match.groups()
        mapped.append(criterion_id)
        if criterion_id not in criteria:
            diagnostics.append(
                Diagnostic(
                    display_path,
                    "TASK_VERIFICATION_UNKNOWN_AC",
                    f"verification refers to unknown criterion {criterion_id}",
                    "Verification",
                )
            )
        if command_id not in command_ids:
            diagnostics.append(
                Diagnostic(
                    display_path,
                    "TASK_VERIFICATION_UNKNOWN_COMMAND",
                    f"verification refers to unknown command {command_id}",
                    "Verification",
                )
            )

    for criterion_id in sorted(set(criteria) - set(mapped)):
        diagnostics.append(
            Diagnostic(
                display_path,
                "TASK_VERIFICATION_MISSING",
                f"no verification mapping for {criterion_id}",
                "Verification",
            )
        )
    return diagnostics


def validate_repository(root: Path) -> list[Diagnostic]:
    """Validate the singleton v0.1 project graph rooted at ``root``."""

    root = root.resolve()
    contract_directory = Path(__file__).resolve().parent.parent / "contracts"
    diagnostics: list[Diagnostic] = []
    parsed: dict[str, ParsedMarkdown] = {}
    resolved_paths: dict[str, Path] = {}

    project, project_diagnostics, project_path = _read_artifact(
        root,
        ".agentic/project.md",
        SPECS["project"],
        contract_directory,
    )
    diagnostics.extend(project_diagnostics)
    if project is None:
        return sorted(diagnostics, key=Diagnostic.sort_key)
    parsed["project"] = project
    if project_path is not None:
        resolved_paths["project"] = project_path

    artifact_paths = project.metadata.get("artifacts")
    if not isinstance(artifact_paths, dict):
        return sorted(diagnostics, key=Diagnostic.sort_key)

    for name in ("instructions", "commands", "task", "handoff"):
        raw_path = artifact_paths.get(name)
        if not isinstance(raw_path, str):
            continue
        artifact, artifact_diagnostics, resolved = _read_artifact(
            root, raw_path, SPECS[name], contract_directory
        )
        diagnostics.extend(artifact_diagnostics)
        if artifact is not None:
            parsed[name] = artifact
        if resolved is not None:
            resolved_paths[name] = resolved

    seen_paths: dict[str, str] = {}
    for name, path in resolved_paths.items():
        key = str(path).casefold()
        if key in seen_paths:
            diagnostics.append(
                Diagnostic(
                    ".agentic/project.md",
                    "PROJECT_ARTIFACT_DUPLICATE",
                    f"{name} resolves to the same file as {seen_paths[key]}",
                    f"artifacts.{name}",
                )
            )
        else:
            seen_paths[key] = name

    commands = parsed.get("commands")
    command_ids: list[str] = []
    if commands is not None and isinstance(commands.metadata.get("commands"), list):
        command_ids = [
            item.get("id")
            for item in commands.metadata["commands"]
            if isinstance(item, dict) and isinstance(item.get("id"), str)
        ]
        if len(command_ids) != len(set(command_ids)):
            diagnostics.append(
                Diagnostic(
                    artifact_paths.get("commands", ".agentic/commands.md"),
                    "COMMAND_ID_DUPLICATE",
                    "command IDs must be unique",
                    "commands",
                )
            )
        for index, item in enumerate(commands.metadata["commands"]):
            if not isinstance(item, dict) or not isinstance(item.get("cwd"), str):
                continue
            try:
                cwd = resolve_repo_path(root, item["cwd"], require_exists=True)
                if not cwd.is_dir():
                    raise FrameworkError("PATH_NOT_DIRECTORY", "path must resolve to a directory")
            except FrameworkError as exc:
                diagnostics.append(
                    Diagnostic(
                        artifact_paths.get("commands", ".agentic/commands.md"),
                        exc.code,
                        exc.message,
                        f"commands[{index}].cwd",
                    )
                )

    task = parsed.get("task")
    if task is not None:
        task_display = artifact_paths.get("task", ".agentic/task.md")
        sections, _ = _sections(task.body, SPECS["task"].headings, task_display)
        diagnostics.extend(
            _validate_task_body(sections, set(command_ids), task_display)
        )
        if task.metadata.get("project_revision") != project.metadata.get("revision"):
            diagnostics.append(
                Diagnostic(
                    task_display,
                    "TASK_PROJECT_REVISION",
                    "project_revision must equal the current project revision",
                    "project_revision",
                )
            )
        context = task.metadata.get("context", [])
        if not isinstance(context, list):
            context = []
        for index, raw_path in enumerate(context):
            if not isinstance(raw_path, str):
                continue
            try:
                resolve_repo_path(
                    root,
                    raw_path,
                    require_exists=True,
                    require_regular_file=True,
                )
            except FrameworkError as exc:
                diagnostics.append(
                    Diagnostic(
                        task_display,
                        exc.code,
                        exc.message,
                        f"context[{index}]",
                    )
                )

        risk_yes = task.metadata.get("risk_yes")
        risk_unknown = task.metadata.get("risk_unknown")
        if isinstance(risk_yes, list) and isinstance(risk_unknown, list):
            overlap = sorted(
                {item for item in risk_yes if isinstance(item, str)}
                & {item for item in risk_unknown if isinstance(item, str)}
            )
            for risk_id in overlap:
                diagnostics.append(
                    Diagnostic(
                        task_display,
                        "TASK_RISK_CONFLICT",
                        f"risk cannot be both yes and unknown: {risk_id}",
                        "risk_unknown",
                    )
                )

    handoff = parsed.get("handoff")
    if task is not None and handoff is not None:
        handoff_display = artifact_paths.get("handoff", ".agentic/handoff.md")
        comparisons = (
            ("task_id", "id"),
            ("task_revision", "revision"),
            ("task_state", "state"),
        )
        for handoff_key, task_key in comparisons:
            if handoff.metadata.get(handoff_key) != task.metadata.get(task_key):
                diagnostics.append(
                    Diagnostic(
                        handoff_display,
                        "HANDOFF_TASK_MISMATCH",
                        f"{handoff_key} must match task.{task_key}",
                        handoff_key,
                    )
                )

    return sorted(diagnostics, key=Diagnostic.sort_key)
