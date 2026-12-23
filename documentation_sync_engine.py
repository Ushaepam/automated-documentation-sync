"""Create non-mutating documentation synchronization recommendations."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Literal

from change_detection_engine import ChangeSet
from documentation_mapper import DocumentationMapper, MappingResult

SourceChangeType = Literal["added", "modified", "deleted"]
RecommendationKind = Literal[
    "review_documentation",
    "create_documentation",
    "create_mapped_documentation",
]


@dataclass(frozen=True)
class DocumentationRecommendation:
    """An actionable recommendation, not generated documentation content."""

    source_path: str
    change_type: SourceChangeType
    kind: RecommendationKind
    documentation_path: str | None
    action: str
    rationale: str

    def __post_init__(self) -> None:
        _validate_relative_path(self.source_path, "source path")
        if self.change_type not in {"added", "modified", "deleted"}:
            raise ValueError(f"Unsupported source change type: {self.change_type}")
        if self.kind not in {
            "review_documentation",
            "create_documentation",
            "create_mapped_documentation",
        }:
            raise ValueError(f"Unsupported recommendation kind: {self.kind}")
        if self.documentation_path is not None:
            _validate_relative_path(
                self.documentation_path,
                "documentation path",
            )
        if not isinstance(self.action, str) or not self.action.strip():
            raise ValueError("Recommendation action must not be empty")
        if not isinstance(self.rationale, str) or not self.rationale.strip():
            raise ValueError("Recommendation rationale must not be empty")
        if self.kind == "create_documentation" and self.documentation_path:
            raise ValueError(
                "Unmapped-source recommendations cannot have a documentation path"
            )
        if (
            self.kind in {"review_documentation", "create_mapped_documentation"}
            and self.documentation_path is None
        ):
            raise ValueError(
                f"{self.kind} recommendations require a documentation path"
            )


@dataclass(frozen=True)
class DocumentationConflict:
    """Changed sources that independently recommend updating one document."""

    documentation_path: str
    source_paths: tuple[str, ...]

    def __post_init__(self) -> None:
        _validate_relative_path(
            self.documentation_path,
            "documentation path",
        )
        if len(set(self.source_paths)) < 2:
            raise ValueError("A documentation conflict needs multiple sources")
        for source_path in self.source_paths:
            _validate_relative_path(source_path, "source path")


@dataclass(frozen=True)
class SyncPlan:
    """Recommendations and conflict findings for one change set."""

    changed_sources: tuple[str, ...]
    recommendations: tuple[DocumentationRecommendation, ...]
    conflicts: tuple[DocumentationConflict, ...]


class DocumentationSyncEngine:
    """Map source changes to recommendations without editing or publishing."""

    def __init__(
        self,
        mapper: DocumentationMapper | None = None,
    ) -> None:
        self._mapper = mapper if mapper is not None else DocumentationMapper()

    def synchronize(
        self,
        repository_path: str | os.PathLike[str],
        changes: ChangeSet,
        *,
        mapping_result: MappingResult | None = None,
    ) -> SyncPlan:
        """Return a structured recommendation plan for committed source changes."""
        source_change_types = self._source_change_types(changes)
        changed_sources = tuple(sorted(source_change_types))
        if not changed_sources:
            return SyncPlan((), (), ())

        if mapping_result is None:
            mapping_result = self._mapper.map_sources(
                repository_path,
                changed_sources,
            )
        associations = {
            association.source_path: association.documentation_path
            for association in mapping_result.associations
        }
        missing_documentation = set(
            mapping_result.missing_documentation_files
        )
        unmapped_sources = set(mapping_result.unmapped_sources)

        recommendations: list[DocumentationRecommendation] = []
        sources_by_document: dict[str, list[str]] = {}
        for source_path in changed_sources:
            change_type = source_change_types[source_path]
            documentation_path = associations.get(source_path)
            if source_path in unmapped_sources:
                recommendations.append(
                    DocumentationRecommendation(
                        source_path=source_path,
                        change_type=change_type,
                        kind="create_documentation",
                        documentation_path=None,
                        action=(
                            f"Create or configure documentation for "
                            f"{source_path}."
                        ),
                        rationale=(
                            "The changed source has no documentation mapping."
                        ),
                    )
                )
                continue

            if documentation_path is None:
                raise ValueError(
                    f"Mapping result omitted changed source: {source_path}"
                )
            sources_by_document.setdefault(documentation_path, []).append(
                source_path
            )
            if documentation_path in missing_documentation:
                recommendations.append(
                    DocumentationRecommendation(
                        source_path=source_path,
                        change_type=change_type,
                        kind="create_mapped_documentation",
                        documentation_path=documentation_path,
                        action=(
                            f"Create {documentation_path} and document "
                            f"the changes to {source_path}."
                        ),
                        rationale=(
                            "The configured documentation target does not exist."
                        ),
                    )
                )
            else:
                recommendations.append(
                    DocumentationRecommendation(
                        source_path=source_path,
                        change_type=change_type,
                        kind="review_documentation",
                        documentation_path=documentation_path,
                        action=(
                            f"Review {documentation_path} for changes to "
                            f"{source_path}."
                        ),
                        rationale=(
                            "A source change may make the mapped documentation "
                            "outdated."
                        ),
                    )
                )

        conflicts = tuple(
            DocumentationConflict(
                documentation_path=documentation_path,
                source_paths=tuple(sorted(source_paths)),
            )
            for documentation_path, source_paths in sorted(
                sources_by_document.items()
            )
            if len(source_paths) > 1
        )
        return SyncPlan(
            changed_sources=changed_sources,
            recommendations=tuple(recommendations),
            conflicts=conflicts,
        )

    @staticmethod
    def _source_change_types(changes: ChangeSet) -> dict[str, SourceChangeType]:
        categorized_paths: dict[str, SourceChangeType] = {}

        def record(
            source_paths: tuple[str, ...],
            change_type: SourceChangeType,
        ) -> None:
            for source_path in source_paths:
                if source_path in categorized_paths:
                    raise ValueError(
                        f"Source path has multiple change types: {source_path}"
                    )
                categorized_paths[source_path] = change_type

        record(changes.added, "added")
        record(changes.modified, "modified")
        record(changes.deleted, "deleted")
        return categorized_paths


def _validate_relative_path(path: str, description: str) -> None:
    if not isinstance(path, str) or not path:
        raise ValueError(f"{description} must be a non-empty path")
    parsed_path = PurePosixPath(path)
    if (
        "\\" in path
        or "\x00" in path
        or ":" in path
        or parsed_path.is_absolute()
        or not parsed_path.parts
        or path != parsed_path.as_posix()
        or any(part in {".", ".."} for part in parsed_path.parts)
    ):
        raise ValueError(f"{description} must be repository-relative")
