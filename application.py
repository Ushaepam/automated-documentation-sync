"""Application orchestration and command-line entry point."""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from change_detection_engine import (
    ChangeDetectionEngine,
    ChangeDetectionError,
    ChangeSet,
)
from documentation_mapper import (
    DocumentationMapper,
    DocumentationMappingError,
    MappingResult,
)
from documentation_sync_engine import (
    DocumentationSyncEngine,
    SyncPlan,
)
from documentation_validator import (
    DocumentationValidationError,
    DocumentationValidationReport,
    DocumentationValidator,
)
from report_generator import (
    HumanApprovalStatus,
    ReportError,
    ReportGenerationError,
    ReportGenerationResult,
    ReportGenerator,
    RepositoryDetails,
    SynchronizationReportData,
    redact_sensitive_text,
)
from repository_scanner import (
    FileInfo,
    RepositoryScanner,
    RepositoryScannerError,
)


@dataclass(frozen=True)
class ApplicationRunResult:
    """Structured results from the complete synchronization workflow."""

    repository: RepositoryDetails
    scanned_files: tuple[FileInfo, ...] | None
    changes: ChangeSet | None
    mappings: MappingResult | None
    sync_plan: SyncPlan | None
    validation: DocumentationValidationReport | None
    errors: tuple[ReportError, ...]
    report: ReportGenerationResult | None

    @property
    def status(self) -> str:
        """Return the execution status without conflating validation failure."""
        if self.errors:
            return "failed"
        if self.validation is not None and not self.validation.passed:
            return "validation_failed"
        return "completed"

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-safe, credential-redacted summary."""
        return {
            "status": self.status,
            "repository": {
                "name": _safe(self.repository.name),
                "path": _safe(self.repository.path),
                "revision": _safe(self.repository.revision),
                "branch": _safe(self.repository.branch),
            },
            "scan": (
                None
                if self.scanned_files is None
                else {
                    "file_count": len(self.scanned_files),
                    "files": [
                        {
                            "path": _safe(file_info.path),
                            "supported": file_info.supported,
                        }
                        for file_info in self.scanned_files
                    ],
                }
            ),
            "changes": (
                None
                if self.changes is None
                else {
                    "base_revision": _safe(self.changes.base_revision),
                    "target_revision": _safe(self.changes.target_revision),
                    "added": _safe_paths(self.changes.added),
                    "modified": _safe_paths(self.changes.modified),
                    "deleted": _safe_paths(self.changes.deleted),
                    "unchanged": _safe_paths(self.changes.unchanged),
                }
            ),
            "mappings": (
                None
                if self.mappings is None
                else {
                    "associations": [
                        {
                            "source": _safe(item.source_path),
                            "documentation": _safe(item.documentation_path),
                        }
                        for item in self.mappings.associations
                    ],
                    "unmapped_sources": _safe_paths(
                        self.mappings.unmapped_sources
                    ),
                    "missing_documentation_files": _safe_paths(
                        self.mappings.missing_documentation_files
                    ),
                }
            ),
            "sync_plan": (
                None
                if self.sync_plan is None
                else {
                    "changed_sources": _safe_paths(
                        self.sync_plan.changed_sources
                    ),
                    "recommendations": [
                        {
                            "source": _safe(item.source_path),
                            "change_type": _safe(item.change_type),
                            "kind": _safe(item.kind),
                            "documentation": _safe(item.documentation_path),
                            "action": _safe(item.action),
                            "rationale": _safe(item.rationale),
                        }
                        for item in self.sync_plan.recommendations
                    ],
                    "conflicts": [
                        {
                            "documentation": _safe(item.documentation_path),
                            "sources": _safe_paths(item.source_paths),
                        }
                        for item in self.sync_plan.conflicts
                    ],
                }
            ),
            "validation": _validation_to_dict(self.validation),
            "errors": [
                {
                    "component": _safe(error.component),
                    "message": _safe(error.message),
                }
                for error in self.errors
            ],
            "report": (
                None
                if self.report is None
                else {
                    "path": _safe(str(self.report.path)),
                    "written": self.report.written,
                }
            ),
        }


class DocumentationSyncApplication:
    """Coordinate the six application components in dependency order."""

    def __init__(
        self,
        *,
        repository_scanner: RepositoryScanner | None = None,
        change_detector: ChangeDetectionEngine | None = None,
        documentation_mapper: DocumentationMapper | None = None,
        sync_engine: DocumentationSyncEngine | None = None,
        validator: DocumentationValidator | None = None,
        report_generator: ReportGenerator | None = None,
    ) -> None:
        self._scanner = (
            repository_scanner
            if repository_scanner is not None
            else RepositoryScanner()
        )
        self._change_detector = (
            change_detector
            if change_detector is not None
            else ChangeDetectionEngine()
        )
        self._mapper = (
            documentation_mapper
            if documentation_mapper is not None
            else DocumentationMapper()
        )
        self._sync_engine = (
            sync_engine
            if sync_engine is not None
            else DocumentationSyncEngine(self._mapper)
        )
        self._validator = (
            validator if validator is not None else DocumentationValidator()
        )
        self._report_generator = (
            report_generator
            if report_generator is not None
            else ReportGenerator()
        )

    def run(
        self,
        repository_path: str | os.PathLike[str],
        *,
        report_path: str | os.PathLike[str],
        base_revision: str | None = None,
        target_revision: str = "HEAD",
        approval_status: HumanApprovalStatus = "pending",
    ) -> ApplicationRunResult:
        """Run scan, detect, map, plan, validate, and write a report.

        A failed stage prevents dependent stages from running. Any results
        already collected and the error are retained in the final report.
        """
        root = Path(repository_path)
        repository = RepositoryDetails(
            name=root.name or str(root),
            path=redact_sensitive_text(str(root)),
            revision=redact_sensitive_text(target_revision),
        )
        scanned_files: tuple[FileInfo, ...] | None = None
        changes: ChangeSet | None = None
        mappings: MappingResult | None = None
        sync_plan: SyncPlan | None = None
        validation: DocumentationValidationReport | None = None
        errors: list[ReportError] = []

        try:
            scanned_files = tuple(self._scanner.scan(root))
        except RepositoryScannerError as exc:
            errors.append(_report_error("repository_scanner", exc))

        if scanned_files is not None:
            try:
                changes = self._change_detector.detect_changes(
                    root,
                    base_revision=base_revision,
                    target_revision=target_revision,
                )
                repository = RepositoryDetails(
                    name=repository.name,
                    path=repository.path,
                    revision=redact_sensitive_text(changes.target_revision),
                )
            except ChangeDetectionError as exc:
                errors.append(_report_error("change_detector", exc))

        if changes is not None:
            changed_sources = (
                changes.added + changes.modified + changes.deleted
            )
            if changed_sources:
                try:
                    mappings = self._mapper.map_sources(
                        root,
                        changed_sources,
                    )
                except DocumentationMappingError as exc:
                    errors.append(_report_error("documentation_mapper", exc))
            else:
                mappings = MappingResult((), (), ())

        if changes is not None and mappings is not None:
            try:
                sync_plan = self._sync_engine.synchronize(
                    root,
                    changes,
                    mapping_result=mappings,
                )
            except ValueError as exc:
                errors.append(_report_error("documentation_sync_engine", exc))

        if sync_plan is not None:
            try:
                validation = self._validator.validate(root, sync_plan)
            except (
                DocumentationValidationError,
                OSError,
                ValueError,
            ) as exc:
                errors.append(_report_error("documentation_validator", exc))

        report_data = SynchronizationReportData(
            repository=repository,
            changes=changes,
            mappings=mappings,
            sync_plan=sync_plan,
            validation=validation,
            errors=tuple(errors),
            approval_status=approval_status,
        )
        report: ReportGenerationResult | None = None
        try:
            report = self._report_generator.generate(
                report_data,
                report_path,
            )
        except (ReportGenerationError, ValueError) as exc:
            errors.append(_report_error("report_generator", exc))

        return ApplicationRunResult(
            repository=repository,
            scanned_files=scanned_files,
            changes=changes,
            mappings=mappings,
            sync_plan=sync_plan,
            validation=validation,
            errors=tuple(errors),
            report=report,
        )


def main(argv: Sequence[str] | None = None) -> int:
    """Run the application from the command line and print JSON results."""
    parser = argparse.ArgumentParser(
        description="Scan a Git repository and report documentation sync suggestions."
    )
    parser.add_argument("repository", type=Path)
    parser.add_argument(
        "--report",
        type=Path,
        help="Markdown report destination (defaults to the repository root).",
    )
    parser.add_argument("--base-revision")
    parser.add_argument("--target-revision", default="HEAD")
    parser.add_argument(
        "--approval-status",
        choices=("pending", "approved", "rejected", "not_required"),
        default="pending",
    )
    arguments = parser.parse_args(argv)
    report_path = arguments.report
    if report_path is None:
        if arguments.repository.is_dir():
            report_path = arguments.repository / "documentation-sync-report.md"
        else:
            report_path = Path.cwd() / "documentation-sync-report.md"

    result = DocumentationSyncApplication().run(
        arguments.repository,
        report_path=report_path,
        base_revision=arguments.base_revision,
        target_revision=arguments.target_revision,
        approval_status=arguments.approval_status,
    )
    print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    return 0 if result.status == "completed" else 1


def _report_error(component: str, error: Exception) -> ReportError:
    message = redact_sensitive_text(f"{type(error).__name__}: {error}")
    return ReportError(component=component, message=message)


def _safe(value: object) -> str | None:
    return None if value is None else redact_sensitive_text(str(value))


def _safe_paths(paths: tuple[str, ...]) -> list[str]:
    return [redact_sensitive_text(path) for path in paths]


def _validation_to_dict(
    validation: DocumentationValidationReport | None,
) -> dict[str, object] | None:
    if validation is None:
        return None
    return {
        "passed": validation.passed,
        "documents": [
            {
                "path": _safe(document.document_path),
                "source_paths": _safe_paths(document.source_paths),
                "passed": document.passed,
                "findings": [
                    {
                        "code": _safe(finding.code),
                        "severity": _safe(finding.severity),
                        "message": _safe(finding.message),
                        "line_number": finding.line_number,
                    }
                    for finding in document.findings
                ],
            }
            for document in validation.documents
        ],
    }


if __name__ == "__main__":
    raise SystemExit(main())
