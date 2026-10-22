from __future__ import annotations

import errno
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from agentic_framework.artifacts import validate_repository


ROOT = Path(__file__).resolve().parents[2]


class ArtifactGraphTests(unittest.TestCase):
    def copy_starter(self, destination: Path) -> Path:
        project = destination / "project"
        shutil.copytree(ROOT / "starter", project)
        return project

    def make_symlink(self, target: str | Path, link: Path) -> None:
        try:
            os.symlink(target, link, target_is_directory=False)
        except NotImplementedError as exc:
            self.skipTest(f"host cannot create file symlinks: {exc}")
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314 or exc.errno in {
                errno.EPERM,
                errno.ENOSYS,
            }:
                self.skipTest(f"host cannot create file symlinks: {exc}")
            raise

    def test_live_repository_and_starter_are_valid(self) -> None:
        self.assertEqual([], validate_repository(ROOT))
        self.assertEqual([], validate_repository(ROOT / "starter"))

    def test_unknown_project_field_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.copy_starter(Path(temporary))
            path = project / ".agentic/project.md"
            content = path.read_text(encoding="utf-8")
            path.write_text(
                content.replace(
                    'configuration_state = "draft"\n',
                    'configuration_state = "draft"\nunexpected = true\n',
                ),
                encoding="utf-8",
            )
            diagnostics = validate_repository(project)
            self.assertIn("FIELD_UNKNOWN", {item.code for item in diagnostics})

    def test_artifact_path_escape_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            project = self.copy_starter(base)
            shutil.copy2(project / ".agentic/instructions.md", base / "outside.md")
            path = project / ".agentic/project.md"
            content = path.read_text(encoding="utf-8")
            path.write_text(
                content.replace(
                    'instructions = ".agentic/instructions.md"',
                    'instructions = "../outside.md"',
                ),
                encoding="utf-8",
            )
            diagnostics = validate_repository(project)
            self.assertIn("PATH_ESCAPE", {item.code for item in diagnostics})

    def test_task_project_revision_must_match(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.copy_starter(Path(temporary))
            path = project / ".agentic/task.md"
            content = path.read_text(encoding="utf-8")
            path.write_text(
                content.replace("project_revision = 1", "project_revision = 2"),
                encoding="utf-8",
            )
            diagnostics = validate_repository(project)
            self.assertIn("TASK_PROJECT_REVISION", {item.code for item in diagnostics})

    def test_wrong_context_type_is_a_validation_failure_not_internal_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.copy_starter(Path(temporary))
            path = project / ".agentic/task.md"
            content = path.read_text(encoding="utf-8")
            path.write_text(content.replace("context = []", "context = 7"), encoding="utf-8")
            diagnostics = validate_repository(project)
            self.assertIn("FIELD_TYPE", {item.code for item in diagnostics})

    def test_handoff_snapshot_must_match_task(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.copy_starter(Path(temporary))
            path = project / ".agentic/handoff.md"
            content = path.read_text(encoding="utf-8")
            path.write_text(
                content.replace('task_state = "draft"', 'task_state = "accepted"'),
                encoding="utf-8",
            )
            diagnostics = validate_repository(project)
            self.assertIn("HANDOFF_TASK_MISMATCH", {item.code for item in diagnostics})

    def test_missing_required_heading_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.copy_starter(Path(temporary))
            path = project / ".agentic/task.md"
            content = path.read_text(encoding="utf-8")
            path.write_text(content.replace("## Goal", "### Goal"), encoding="utf-8")
            diagnostics = validate_repository(project)
            self.assertIn("BODY_HEADING_MISSING", {item.code for item in diagnostics})

    def test_shorter_fence_does_not_close_longer_fence(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.copy_starter(Path(temporary))
            path = project / ".agentic/task.md"
            content = path.read_text(encoding="utf-8")
            fenced = "````text\n```\n## Goal\nnot a real heading\n````\n\n"
            path.write_text(
                content.replace("## Scope\n", fenced + "## Scope\n"),
                encoding="utf-8",
            )
            self.assertEqual([], validate_repository(project))

    def test_overlapping_risk_lists_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.copy_starter(Path(temporary))
            path = project / ".agentic/task.md"
            content = path.read_text(encoding="utf-8")
            content = content.replace(
                "risk_yes = []\nrisk_unknown = []",
                'risk_yes = ["external-impact"]\nrisk_unknown = ["external-impact"]',
            )
            path.write_text(content, encoding="utf-8")
            diagnostics = validate_repository(project)
            self.assertIn("TASK_RISK_CONFLICT", {item.code for item in diagnostics})

    def test_duplicate_acceptance_id_and_unknown_command_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.copy_starter(Path(temporary))
            path = project / ".agentic/task.md"
            content = path.read_text(encoding="utf-8")
            content = content.replace(
                "- AC-001: The configured project records pass deterministic validation.",
                "- AC-001: First.\n- AC-001: Duplicate.",
            ).replace("command:validate", "command:not-declared")
            path.write_text(content, encoding="utf-8")
            codes = {item.code for item in validate_repository(project)}
            self.assertIn("TASK_ACCEPTANCE_DUPLICATE", codes)
            self.assertIn("TASK_VERIFICATION_UNKNOWN_COMMAND", codes)

    def test_narrow_manual_verification_mapping_is_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.copy_starter(Path(temporary))
            path = project / ".agentic/task.md"
            content = path.read_text(encoding="utf-8")
            path.write_text(
                content.replace(
                    "- AC-001 -> command:validate",
                    "- AC-001 -> manual:Inspect the rendered result for clipping.",
                ),
                encoding="utf-8",
            )
            self.assertEqual([], validate_repository(project))

    def test_manual_mapping_must_reference_a_known_acceptance_id(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.copy_starter(Path(temporary))
            path = project / ".agentic/task.md"
            content = path.read_text(encoding="utf-8")
            path.write_text(
                content.replace(
                    "- AC-001 -> command:validate",
                    "- AC-999 -> manual:Inspect the rendered result.",
                ),
                encoding="utf-8",
            )
            diagnostics = validate_repository(project)
            self.assertIn(
                "TASK_VERIFICATION_UNKNOWN_AC", {item.code for item in diagnostics}
            )

    def test_acceptance_id_may_have_complementary_verification_methods(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.copy_starter(Path(temporary))
            path = project / ".agentic/task.md"
            content = path.read_text(encoding="utf-8")
            path.write_text(
                content.replace(
                    "- AC-001 -> command:validate",
                    "- AC-001 -> command:validate\n- AC-001 -> manual:Inspect diagnostics.",
                ),
                encoding="utf-8",
            )
            self.assertEqual([], validate_repository(project))

    def test_duplicate_command_ids_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.copy_starter(Path(temporary))
            path = project / ".agentic/commands.md"
            content = path.read_text(encoding="utf-8")
            extra = '''
[[commands]]
id = "validate"
argv = ["python", "-m", "agentic_framework", "validate", "."]
cwd = "."
timeout_seconds = 120
allowed_exit_codes = [0]
side_effects = "local"
'''
            path.write_text(
                content.replace("+++\n\n# Development commands", extra + "+++\n\n# Development commands"),
                encoding="utf-8",
            )
            diagnostics = validate_repository(project)
            self.assertIn("COMMAND_ID_DUPLICATE", {item.code for item in diagnostics})

    def test_declared_commands_are_never_executed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.copy_starter(Path(temporary))
            sentinel = project / "SENTINEL"
            path = project / ".agentic/commands.md"
            content = path.read_text(encoding="utf-8")
            extra = '''
[[commands]]
id = "danger"
argv = ["python", "-c", "open('SENTINEL','w').write('executed')"]
cwd = "."
timeout_seconds = 120
allowed_exit_codes = [0]
side_effects = "local"
'''
            path.write_text(
                content.replace("+++\n\n# Development commands", extra + "+++\n\n# Development commands"),
                encoding="utf-8",
            )
            self.assertEqual([], validate_repository(project))
            self.assertFalse(sentinel.exists())

    def test_internal_artifact_symlink_is_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.copy_starter(Path(temporary))
            link = project / ".agentic/instructions.md"
            target = project / ".agentic/instructions-real.md"
            link.replace(target)
            self.make_symlink("instructions-real.md", link)
            self.assertEqual([], validate_repository(project))

    def test_escaping_artifact_symlink_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            project = self.copy_starter(base)
            link = project / ".agentic/instructions.md"
            outside = base / "outside.md"
            link.replace(outside)
            self.make_symlink("../../outside.md", link)
            diagnostics = validate_repository(project)
            self.assertIn("PATH_ESCAPE", {item.code for item in diagnostics})

    def test_repeated_validation_is_deterministic_and_read_only(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = self.copy_starter(Path(temporary))

            def snapshot() -> dict[str, bytes]:
                return {
                    path.relative_to(project).as_posix(): path.read_bytes()
                    for path in project.rglob("*")
                    if path.is_file()
                }

            before = snapshot()
            first = [item.render() for item in validate_repository(project)]
            second = [item.render() for item in validate_repository(project)]
            self.assertEqual(first, second)
            self.assertEqual(before, snapshot())


if __name__ == "__main__":
    unittest.main()
