"""Validate documentation files referenced by a synchronization plan."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Literal
from urllib.parse import unquote, urlsplit

from documentation_sync_engine import SyncPlan

ValidationSeverity = Literal["error", "warning"]

_HEADING_PATTERN = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$")
_FENCE_PATTERN = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_INLINE_LINK_PATTERN = re.compile(
    r"!?\[[^\]]*\]\(\s*(?:<([^>]+)>|([^\s)]+))(?:\s+[^)]*)?\s*\)"
)
_REFERENCE_DEFINITION_PATTERN = re.compile(
    r"^\s{0,3}\[([^\]]+)\]:\s*(?:<([^>]+)>|(\S+))"
)
_REFERENCE_USE_PATTERN = re.compile(r"!?\[([^\]]+)\]\[([^\]]*)\]")
_PLACEHOLDER_PATTERNS = (
    re.compile(r"\b(?:TODO|TBD|FIXME|XXX|PLACEHOLDER)\b", re.IGNORECASE),
    re.compile(r"\{\{\s*[^{}]+\s*\}\}"),
    re.compile(r"\[(?:insert|replace|your)\b[^\]]*\]", re.IGNORECASE),
    re.compile(r"<(?:insert|replace|your)\b[^>]*>", re.IGNORECASE),
)
_SECRET_PATTERNS = (
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(
        r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:api[_-]?key|secret|password|access[_-]?token)\b"
        r"\s*[:=]\s*['\"]?(?!your\b|example\b|placeholder\b|<)"
        r"[A-Za-z0-9/+_=-]{16,}",
        re.IGNORECASE,
    ),
)


class DocumentationValidationError(RuntimeError):
    """Raised when validation cannot be completed reliably."""


@dataclass(frozen=True)
class ValidationFinding:
    """A single validation outcome with safe, structured detail."""

    code: str
    severity: ValidationSeverity
    message: str
    document_path: str | None
    source_paths: tuple[str, ...] = ()
    line_number: int | None = None


@dataclass(frozen=True)
class DocumentValidationResult:
    """Validation results for one documentation target."""

    document_path: str | None
    source_paths: tuple[str, ...]
    findings: tuple[ValidationFinding, ...]

    @property
    def passed(self) -> bool:
        """Return whether this document has no error-level findings."""
        return not any(finding.severity == "error" for finding in self.findings)


@dataclass(frozen=True)
class DocumentationValidationReport:
    """Aggregate results for every affected documentation target."""

    documents: tuple[DocumentValidationResult, ...]

    @property
    def passed(self) -> bool:
        """Return whether all document validations passed."""
        return all(document.passed for document in self.documents)

    @property
    def findings(self) -> tuple[ValidationFinding, ...]:
        """Return all findings in deterministic document order."""
        return tuple(
            finding
            for document in self.documents
            for finding in document.findings
        )


class DocumentationValidator:
    """Validate existence, content, Markdown, placeholders, and secrets."""

    def __init__(
        self,
        *,
        required_headings: Mapping[str, Sequence[str]] | None = None,
    ) -> None:
        self._required_headings = self._normalize_required_headings(
            required_headings or {}
        )

    def validate(
        self,
        repository_path: str | Path,
        sync_plan: SyncPlan,
    ) -> DocumentationValidationReport:
        """Validate all documentation targets in *sync_plan* without edits."""
        root = Path(repository_path)
        if not root.exists():
            raise FileNotFoundError(f"Repository path does not exist: {root}")
        if not root.is_dir():
            raise NotADirectoryError(
                f"Repository path is not a directory: {root}"
            )
        try:
            root = root.resolve(strict=True)
        except OSError as exc:
            raise DocumentationValidationError(
                f"Unable to resolve repository path: {root}"
            ) from exc

        source_paths_by_document: dict[str | None, set[str]] = {}
        for recommendation in sync_plan.recommendations:
            source_paths_by_document.setdefault(
                recommendation.documentation_path,
                set(),
            ).add(recommendation.source_path)

        results: list[DocumentValidationResult] = []
        for document_path, source_paths in sorted(
            source_paths_by_document.items(),
            key=lambda item: item[0] or "",
        ):
            sources = tuple(sorted(source_paths))
            if document_path is None:
                finding = ValidationFinding(
                    code="MISSING_DOCUMENTATION_MAPPING",
                    severity="error",
                    message=(
                        "No documentation path is configured for the changed "
                        "source."
                    ),
                    document_path=None,
                    source_paths=sources,
                )
                results.append(
                    DocumentValidationResult(None, sources, (finding,))
                )
            else:
                results.append(
                    self._validate_document(
                        root,
                        document_path,
                        sources,
                    )
                )
        return DocumentationValidationReport(tuple(results))

    def _validate_document(
        self,
        repository_root: Path,
        document_path: str,
        source_paths: tuple[str, ...],
    ) -> DocumentValidationResult:
        findings: list[ValidationFinding] = []
        try:
            relative_path = _validate_relative_path(document_path)
            path = repository_root.joinpath(
                *PurePosixPath(relative_path).parts
            )
            resolved_path = path.resolve(strict=False)
        except (OSError, ValueError):
            findings.append(
                self._finding(
                    "INVALID_DOCUMENTATION_PATH",
                    "Documentation path is invalid or cannot be resolved.",
                    document_path,
                    source_paths,
                )
            )
            return DocumentValidationResult(
                document_path,
                source_paths,
                tuple(findings),
            )

        if not resolved_path.is_relative_to(repository_root):
            findings.append(
                self._finding(
                    "UNSAFE_DOCUMENTATION_PATH",
                    "Documentation path resolves outside the repository.",
                    document_path,
                    source_paths,
                )
            )
            return DocumentValidationResult(
                document_path,
                source_paths,
                tuple(findings),
            )

        try:
            if not path.is_file():
                findings.append(
                    self._finding(
                        "DOCUMENT_NOT_FOUND",
                        "Mapped documentation file does not exist.",
                        document_path,
                        source_paths,
                    )
                )
                return DocumentValidationResult(
                    document_path,
                    source_paths,
                    tuple(findings),
                )
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise DocumentationValidationError(
                f"Unable to read documentation file: {document_path}"
            ) from exc

        if not content.strip():
            findings.append(
                self._finding(
                    "EMPTY_DOCUMENT",
                    "Documentation file has no non-whitespace content.",
                    document_path,
                    source_paths,
                )
            )
            return DocumentValidationResult(
                document_path,
                source_paths,
                tuple(findings),
            )

        markdown_content = _without_fenced_code(content)
        for line_number, line in enumerate(content.splitlines(), start=1):
            for pattern in _SECRET_PATTERNS:
                if pattern.search(line):
                    findings.append(
                        self._finding(
                            "POTENTIAL_SECRET_EXPOSURE",
                            "Potential secret pattern detected; the value is "
                            "omitted from this finding.",
                            document_path,
                            source_paths,
                            line_number,
                        )
                    )
                    break
        for line_number, line in enumerate(
            markdown_content.splitlines(),
            start=1,
        ):
            for pattern in _PLACEHOLDER_PATTERNS:
                if pattern.search(line):
                    findings.append(
                        self._finding(
                            "UNRESOLVED_PLACEHOLDER",
                            "Unresolved placeholder text was detected.",
                            document_path,
                            source_paths,
                            line_number,
                        )
                    )
                    break

        if PurePosixPath(document_path).suffix.lower() == ".md":
            findings.extend(
                self._validate_headings(
                    document_path,
                    source_paths,
                    markdown_content,
                )
            )
            findings.extend(
                self._validate_markdown_references(
                    repository_root,
                    document_path,
                    source_paths,
                    markdown_content,
                )
            )

        return DocumentValidationResult(
            document_path,
            source_paths,
            tuple(findings),
        )

    def _validate_headings(
        self,
        document_path: str,
        source_paths: tuple[str, ...],
        content: str,
    ) -> list[ValidationFinding]:
        required = self._required_headings.get(document_path, ())
        if not required:
            return []
        present = {
            _normalize_heading(match.group(1))
            for line in content.splitlines()
            if (match := _HEADING_PATTERN.match(line))
        }
        return [
            self._finding(
                "MISSING_REQUIRED_HEADING",
                f"Required Markdown heading is missing: {heading}",
                document_path,
                source_paths,
            )
            for heading in required
            if _normalize_heading(heading) not in present
        ]

    def _validate_markdown_references(
        self,
        repository_root: Path,
        document_path: str,
        source_paths: tuple[str, ...],
        content: str,
    ) -> list[ValidationFinding]:
        findings: list[ValidationFinding] = []
        reference_definitions: dict[str, tuple[str, int]] = {}
        reference_uses: list[tuple[str, int]] = []
        link_targets: list[tuple[str, int]] = []

        for line_number, line in enumerate(content.splitlines(), start=1):
            definition = _REFERENCE_DEFINITION_PATTERN.match(line)
            if definition:
                label = _normalize_reference_label(definition.group(1))
                target = definition.group(2) or definition.group(3)
                if label not in reference_definitions:
                    reference_definitions[label] = (target, line_number)
                link_targets.append((target, line_number))
                continue

            link_targets.extend(
                (match.group(1) or match.group(2), line_number)
                for match in _INLINE_LINK_PATTERN.finditer(line)
            )
            reference_uses.extend(
                (
                    _normalize_reference_label(
                        match.group(2) or match.group(1)
                    ),
                    line_number,
                )
                for match in _REFERENCE_USE_PATTERN.finditer(line)
            )

        for label, line_number in reference_uses:
            definition = reference_definitions.get(label)
            if definition is None:
                findings.append(
                    self._finding(
                        "UNRESOLVED_MARKDOWN_REFERENCE",
                        f"Markdown reference is not defined: {label}",
                        document_path,
                        source_paths,
                        line_number,
                    )
                )

        for target, line_number in link_targets:
            finding = self._validate_link_target(
                repository_root,
                document_path,
                source_paths,
                target,
                line_number,
            )
            if finding is not None:
                findings.append(finding)
        return findings

    def _validate_link_target(
        self,
        repository_root: Path,
        current_document: str,
        source_paths: tuple[str, ...],
        target: str,
        line_number: int,
    ) -> ValidationFinding | None:
        parsed = urlsplit(unquote(target.strip()))
        if parsed.netloc:
            return None
        if parsed.scheme:
            if parsed.scheme.lower() in {"ftp", "http", "https", "mailto", "tel"}:
                return None
            return self._finding(
                "UNSUPPORTED_MARKDOWN_SCHEME",
                "Markdown reference uses an unsupported URL scheme.",
                current_document,
                source_paths,
                line_number,
            )

        target_path = unquote(parsed.path)
        if not target_path or target_path.startswith("/"):
            candidate = (
                repository_root / target_path.lstrip("/")
                if target_path.startswith("/")
                else repository_root / current_document
            )
        else:
            candidate = (
                repository_root
                / PurePosixPath(current_document).parent
                / target_path
            )
        try:
            resolved = candidate.resolve(strict=False)
        except OSError:
            return self._finding(
                "INVALID_MARKDOWN_REFERENCE",
                "Markdown reference target cannot be resolved.",
                current_document,
                source_paths,
                line_number,
            )
        if not resolved.is_relative_to(repository_root):
            return self._finding(
                "UNSAFE_MARKDOWN_REFERENCE",
                "Markdown reference resolves outside the repository.",
                current_document,
                source_paths,
                line_number,
            )
        try:
            if not candidate.is_file():
                return self._finding(
                    "BROKEN_MARKDOWN_REFERENCE",
                    f"Markdown reference target does not exist: {parsed.path}",
                    current_document,
                    source_paths,
                    line_number,
                )
        except OSError as exc:
            raise DocumentationValidationError(
                f"Unable to inspect Markdown reference in {current_document}"
            ) from exc

        if parsed.fragment and PurePosixPath(resolved).suffix.lower() == ".md":
            try:
                target_content = candidate.read_text(encoding="utf-8")
            except (OSError, UnicodeError) as exc:
                raise DocumentationValidationError(
                    f"Unable to read Markdown reference target: {parsed.path}"
                ) from exc
            anchors = _markdown_anchors(
                _without_fenced_code(target_content)
            )
            if _slug(unquote(parsed.fragment)) not in anchors:
                return self._finding(
                    "BROKEN_MARKDOWN_REFERENCE",
                    f"Markdown heading reference does not exist: "
                    f"{parsed.fragment}",
                    current_document,
                    source_paths,
                    line_number,
                )
        return None

    @staticmethod
    def _finding(
        code: str,
        message: str,
        document_path: str | None,
        source_paths: tuple[str, ...],
        line_number: int | None = None,
    ) -> ValidationFinding:
        return ValidationFinding(
            code=code,
            severity="error",
            message=message,
            document_path=document_path,
            source_paths=source_paths,
            line_number=line_number,
        )

    @staticmethod
    def _normalize_required_headings(
        required_headings: Mapping[str, Sequence[str]],
    ) -> dict[str, tuple[str, ...]]:
        normalized: dict[str, tuple[str, ...]] = {}
        for document_path, headings in required_headings.items():
            try:
                relative_path = _validate_relative_path(document_path)
            except ValueError as exc:
                raise ValueError(
                    f"Invalid required-heading document path: {document_path}"
                ) from exc
            if not isinstance(headings, Sequence) or isinstance(
                headings,
                (str, bytes),
            ):
                raise TypeError(
                    f"Required headings for {document_path} must be a sequence"
                )
            if any(not isinstance(heading, str) or not heading.strip() for heading in headings):
                raise ValueError(
                    f"Required headings for {document_path} must be non-empty strings"
                )
            normalized[relative_path] = tuple(headings)
        return normalized


def _validate_relative_path(path: str) -> str:
    if not isinstance(path, str) or not path:
        raise ValueError("Path must be a non-empty string")
    parsed = PurePosixPath(path)
    if (
        "\\" in path
        or "\x00" in path
        or ":" in path
        or parsed.is_absolute()
        or not parsed.parts
        or path != parsed.as_posix()
        or any(part in {".", ".."} for part in parsed.parts)
    ):
        raise ValueError(f"Path is not a normalized relative path: {path}")
    return parsed.as_posix()


def _without_fenced_code(content: str) -> str:
    output: list[str] = []
    fence_character: str | None = None
    fence_length = 0
    for line in content.splitlines(keepends=True):
        match = _FENCE_PATTERN.match(line)
        if fence_character is None and match:
            fence = match.group(1)
            fence_character = fence[0]
            fence_length = len(fence)
            output.append("".join("\n" if char == "\n" else " " for char in line))
        elif fence_character is not None:
            output.append("".join("\n" if char == "\n" else " " for char in line))
            if (
                match
                and match.group(1)[0] == fence_character
                and len(match.group(1)) >= fence_length
            ):
                fence_character = None
                fence_length = 0
        else:
            output.append(line)
    return "".join(output)


def _normalize_heading(heading: str) -> str:
    without_code = re.sub(r"`([^`]*)`", r"\1", heading)
    return " ".join(without_code.split()).casefold()


def _normalize_reference_label(label: str) -> str:
    return " ".join(label.split()).casefold()


def _slug(heading: str) -> str:
    heading = re.sub(r"`([^`]*)`", r"\1", heading)
    heading = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", heading)
    heading = re.sub(r"<[^>]+>", "", heading)
    heading = heading.casefold()
    heading = re.sub(r"[^\w -]", "", heading)
    return re.sub(r"\s+", "-", heading.strip())


def _markdown_anchors(content: str) -> set[str]:
    anchors: set[str] = set()
    slug_counts: dict[str, int] = {}
    for line in content.splitlines():
        match = _HEADING_PATTERN.match(line)
        if not match:
            continue
        base_slug = _slug(match.group(1))
        occurrence = slug_counts.get(base_slug, 0)
        slug_counts[base_slug] = occurrence + 1
        anchors.add(base_slug if occurrence == 0 else f"{base_slug}-{occurrence}")
    return anchors
