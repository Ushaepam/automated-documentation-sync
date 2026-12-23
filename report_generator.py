"""Render and write Markdown documentation synchronization reports."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit, urlunsplit

from change_detection_engine import ChangeSet
from documentation_mapper import MappingResult
from documentation_sync_engine import SyncPlan
from documentation_validator import DocumentationValidationReport

HumanApprovalStatus = Literal[
    "pending",
    "approved",
    "rejected",
    "not_required",
]

_SECRET_PATTERNS = (
    re.compile(
        r"(?i)\b([A-Z0-9_]*(?:api[_-]?key|access[_-]?key|access[_-]?token|"
        r"auth[_-]?token|client[_-]?secret|password|passwd|private[_-]?key|"
        r"secret[_-]?access[_-]?key|secret|token)\s*[:=]\s*)"
        r"(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"
    ),
    re.compile(
        r"(?i)\b(?:authorization\s*:\s*(?:bearer|basic|token)|"
        r"(?:bearer|basic))\s+[^\s,;]+"
    ),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
)
_PRIVATE_KEY_PATTERN = re.compile(
    r"-----BEGIN ([A-Z0-9 ]*PRIVATE KEY)-----.*?"
    r"-----END \1-----",
    re.IGNORECASE | re.DOTALL,
)
_URL_PATTERN = re.compile(r"(?i)\b(?:https?|ssh|git)://[^\s<>]+")


@dataclass(frozen=True)
class RepositoryDetails:
    """Repository identity and revision information for a report."""

    name: str
    path: str
    revision: str | None = None
    branch: str | None = None
    remote_url: str | None = None


@dataclass(frozen=True)
class ReportError:
    """An error that occurred during a synchronization run."""

    component: str
    message: str


@dataclass(frozen=True)
class SynchronizationReportData:
    """Typed results required to render a synchronization report."""

    repository: RepositoryDetails
    changes: ChangeSet | None
    mappings: MappingResult | None
    sync_plan: SyncPlan | None
    validation: DocumentationValidationReport | None = None
    errors: tuple[ReportError, ...] = ()
    approval_status: HumanApprovalStatus = "pending"


@dataclass(frozen=True)
class ReportGenerationResult:
    """Report file location and successful write status."""

    path: Path
    written: bool


class ReportGenerationError(RuntimeError):
    """Raised when a synchronization report cannot be written."""


class ReportGenerator:
    """Generate a sanitized Markdown report without publishing changes."""

    def render(self, data: SynchronizationReportData) -> str:
        """Return the sanitized Markdown representation of *data*."""
        self._validate_approval_status(data.approval_status)
        lines = [
            "# Automated Documentation Synchronization Report",
            "",
            "## Repository details",
            "",
            f"- **Name:** {_markdown_text(data.repository.name)}",
            f"- **Path:** {_markdown_text(data.repository.path)}",
        ]
        if data.repository.branch:
            lines.append(
                f"- **Branch:** {_markdown_text(data.repository.branch)}"
            )
        if data.repository.revision:
            lines.append(
                f"- **Revision:** {_markdown_text(data.repository.revision)}"
            )
        if data.repository.remote_url:
            lines.append(
                f"- **Remote:** {_markdown_text(data.repository.remote_url)}"
            )
        if (
            data.changes is not None
            and data.changes.base_revision is not None
        ):
            lines.append(
                "- **Compared from:** "
                f"{_markdown_text(data.changes.base_revision)}"
            )
        lines.extend(
            [
                (
                    f"- **Compared to:** "
                    f"{_markdown_text(data.changes.target_revision)}"
                    if data.changes is not None
                    else "- **Compared to:** Not available"
                ),
                "",
                "## Changed source files",
                "",
            ]
        )
        if data.changes is None:
            lines.extend(
                ["Change detection did not complete; file changes are unknown.", ""]
            )
        else:
            for label, paths in (
                ("Added", data.changes.added),
                ("Modified", data.changes.modified),
                ("Deleted", data.changes.deleted),
            ):
                lines.append(f"### {label}")
                lines.append("")
                lines.extend(_markdown_list(paths))
                lines.append("")

        lines.extend(["## Affected documentation", ""])
        if data.mappings is None:
            lines.extend(
                ["Mapping did not complete; affected documentation is unknown.", ""]
            )
        elif data.mappings.associations:
            lines.extend(
                [
                    "| Source | Documentation |",
                    "|---|---|",
                ]
            )
            for association in data.mappings.associations:
                lines.append(
                    f"| {_markdown_text(association.source_path)} "
                    f"| {_markdown_text(association.documentation_path)} |"
                )
            lines.append("")
        else:
            lines.extend(["None identified.", ""])
        if data.sync_plan is not None and data.sync_plan.conflicts:
            lines.append("Potential shared-document conflicts:")
            for conflict in data.sync_plan.conflicts:
                sources = ", ".join(
                    _markdown_text(path) for path in conflict.source_paths
                )
                lines.append(
                    f"- {_markdown_text(conflict.documentation_path)} "
                    f"is associated with changes in: {sources}."
                )
            lines.append("")

        lines.extend(["## Missing documentation", ""])
        if data.mappings is None:
            lines.append("Not available because mapping did not complete.")
        else:
            missing_items = [
                f"No documentation mapping for changed source: {source}"
                for source in data.mappings.unmapped_sources
            ]
            missing_items.extend(
                f"Mapped documentation file does not exist: {path}"
                for path in data.mappings.missing_documentation_files
            )
            lines.extend(_markdown_list(missing_items))
        lines.append("")

        lines.extend(
            [
                "## Suggested updates",
                "",
                (
                    "Recommendations are guidance only; no documentation "
                    "content was generated or changed."
                ),
                "",
            ]
        )
        if data.sync_plan is None:
            lines.append("Not available because sync planning did not complete.")
        elif data.sync_plan.recommendations:
            for recommendation in data.sync_plan.recommendations:
                target = (
                    recommendation.documentation_path
                    if recommendation.documentation_path is not None
                    else "No mapped document"
                )
                lines.append(
                    f"- **{_markdown_text(recommendation.source_path)}** "
                    f"({recommendation.change_type}; "
                    f"{_markdown_text(recommendation.kind)}; "
                    f"target: {_markdown_text(target)}): "
                    f"{_markdown_text(recommendation.action)} "
                    f"Rationale: {_markdown_text(recommendation.rationale)}"
                )
        else:
            lines.append("None.")
        lines.append("")

        lines.extend(["## Validation results", ""])
        if data.validation is None:
            lines.extend(["Not run.", ""])
        else:
            lines.append(
                f"**Overall:** {'Passed' if data.validation.passed else 'Failed'}"
            )
            lines.append("")
            if not data.validation.documents:
                lines.append("No affected documents were validated.")
                lines.append("")
            for document in data.validation.documents:
                label = (
                    document.document_path
                    if document.document_path is not None
                    else "No documentation path"
                )
                lines.append(
                    f"- **{_markdown_text(label)}** — "
                    f"{'Passed' if document.passed else 'Failed'}"
                )
                for finding in document.findings:
                    location = (
                        f", line {finding.line_number}"
                        if finding.line_number is not None
                        else ""
                    )
                    lines.append(
                        f"  - [{_markdown_text(finding.severity)}] "
                        f"{_markdown_text(finding.code)}{location}: "
                        f"{_markdown_text(finding.message)}"
                    )
            lines.append("")

        lines.extend(["## Errors", ""])
        if data.errors:
            for error in data.errors:
                lines.append(
                    f"- **{_markdown_text(error.component)}:** "
                    f"{_markdown_text(error.message)}"
                )
        else:
            lines.append("None.")
        lines.extend(
            [
                "",
                "## Human approval status",
                "",
                f"**Status:** {_markdown_text(data.approval_status.replace('_', ' ').title())}",
                "",
                "**Publication:** No changes were published by the report generator.",
                "",
            ]
        )
        return "\n".join(lines)

    def generate(
        self,
        data: SynchronizationReportData,
        output_path: str | Path,
    ) -> ReportGenerationResult:
        """Render and write a Markdown report at *output_path*."""
        content = self.render(data)
        path = Path(output_path)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        except OSError as exc:
            raise ReportGenerationError(
                f"Unable to write synchronization report: {path}"
            ) from exc
        return ReportGenerationResult(path=path, written=True)

    @staticmethod
    def _validate_approval_status(status: str) -> None:
        if status not in {"pending", "approved", "rejected", "not_required"}:
            raise ValueError(f"Invalid human approval status: {status}")


def _markdown_list(items: tuple[str, ...] | list[str]) -> list[str]:
    if not items:
        return ["- None"]
    return [f"- {_markdown_text(item)}" for item in items]


def _markdown_text(value: str) -> str:
    text = _redact_sensitive_text(str(value))
    text = " ".join(text.replace("\r", " ").replace("\n", " ").split())
    text = html.escape(text, quote=False)
    for character in ("\\", "`", "*", "_", "[", "]", "|", "#"):
        text = text.replace(character, f"\\{character}")
    return text


def _redact_sensitive_text(value: str) -> str:
    text = _PRIVATE_KEY_PATTERN.sub("[REDACTED PRIVATE KEY]", value)
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return _URL_PATTERN.sub(_sanitize_url, text)


def redact_sensitive_text(value: str) -> str:
    """Redact credential-like values before exposing text outside the report."""
    return _redact_sensitive_text(value)


def _sanitize_url(match: re.Match[str]) -> str:
    raw_url = match.group(0)
    trailing = ""
    while raw_url and raw_url[-1] in ".,;":
        trailing = raw_url[-1] + trailing
        raw_url = raw_url[:-1]
    try:
        parsed = urlsplit(raw_url)
        hostname = parsed.hostname
        if hostname is None:
            return "[REDACTED URL]" + trailing
        if ":" in hostname and not hostname.startswith("["):
            hostname = f"[{hostname}]"
        port = parsed.port
        netloc = f"{hostname}:{port}" if port is not None else hostname
        sanitized = urlunsplit(
            (parsed.scheme, netloc, parsed.path, "", "")
        )
    except ValueError:
        return "[REDACTED URL]" + trailing
    return sanitized + trailing
