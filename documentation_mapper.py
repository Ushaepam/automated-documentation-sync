"""Map changed Python source paths to configured documentation files."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

import yaml
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode
from yaml.resolver import BaseResolver


class DocumentationMappingError(Exception):
    """Base exception for documentation mapping failures."""


class RepositoryPathNotFoundError(DocumentationMappingError, FileNotFoundError):
    """Raised when the repository path does not exist."""


class RepositoryPathNotDirectoryError(
    DocumentationMappingError,
    NotADirectoryError,
):
    """Raised when the repository path is not a directory."""


class MappingConfigurationNotFoundError(
    DocumentationMappingError,
    FileNotFoundError,
):
    """Raised when the mapping configuration file does not exist."""


class MappingConfigurationReadError(DocumentationMappingError, OSError):
    """Raised when the mapping configuration cannot be read."""


class InvalidMappingConfigurationError(
    DocumentationMappingError,
    ValueError,
):
    """Raised when the mapping configuration is malformed or invalid."""


class InvalidSourcePathError(DocumentationMappingError, ValueError):
    """Raised when a requested source path is not a supported relative path."""


@dataclass(frozen=True)
class DocumentationAssociation:
    """An association between one source file and one documentation file."""

    source_path: str
    documentation_path: str


@dataclass(frozen=True)
class MappingResult:
    """Mappings and missing-documentation findings for requested sources."""

    associations: tuple[DocumentationAssociation, ...]
    unmapped_sources: tuple[str, ...]
    missing_documentation_files: tuple[str, ...]


class _UniqueKeySafeLoader(yaml.SafeLoader):
    """Safe YAML loader that rejects duplicate keys instead of overwriting."""


def _construct_unique_mapping(
    loader: _UniqueKeySafeLoader,
    node: MappingNode,
    deep: bool = False,
) -> dict[Any, Any]:
    if not isinstance(node, MappingNode):
        raise ConstructorError(
            None,
            None,
            "expected a mapping node",
            node.start_mark,
        )

    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            is_duplicate = key in mapping
        except TypeError as exc:
            raise ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                "found an unhashable key",
                key_node.start_mark,
            ) from exc
        if is_duplicate:
            raise ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                f"found duplicate key {key!r}",
                key_node.start_mark,
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_UniqueKeySafeLoader.add_constructor(
    BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_unique_mapping,
)


class DocumentationMapper:
    """Apply explicit mappings from ``config/documentation-map.yaml``.

    The YAML schema is versioned and uses one record per source path. Multiple
    source paths may refer to the same documentation path.
    """

    def __init__(self, config_path: str | Path | None = None) -> None:
        self.config_path = Path(config_path) if config_path is not None else None

    def map_sources(
        self,
        repository_path: str | Path,
        source_paths: Iterable[str],
    ) -> MappingResult:
        """Map requested source paths using the repository's YAML config."""
        root = Path(repository_path)
        if not root.exists():
            raise RepositoryPathNotFoundError(
                f"Repository path does not exist: {root}"
            )
        if not root.is_dir():
            raise RepositoryPathNotDirectoryError(
                f"Repository path is not a directory: {root}"
            )
        root = root.resolve(strict=True)

        config_path = self.config_path
        if config_path is None:
            config_path = root / "config" / "documentation-map.yaml"
        elif not config_path.is_absolute():
            config_path = root / config_path

        mappings = self._load_mappings(root, config_path)
        requested_sources = tuple(
            sorted(
                {
                    self._validate_path(
                        source,
                        "source path",
                        require_python=True,
                        error_type=InvalidSourcePathError,
                    )
                    for source in source_paths
                }
            )
        )

        associations = tuple(
            DocumentationAssociation(source, mappings[source])
            for source in requested_sources
            if source in mappings
        )
        unmapped_sources = tuple(
            source for source in requested_sources if source not in mappings
        )
        missing_documentation_files = tuple(
            sorted(
                {
                    association.documentation_path
                    for association in associations
                    if not self._repository_file_exists(
                        root,
                        association.documentation_path,
                    )
                }
            )
        )
        return MappingResult(
            associations=associations,
            unmapped_sources=unmapped_sources,
            missing_documentation_files=missing_documentation_files,
        )

    def _load_mappings(
        self,
        repository_root: Path,
        config_path: Path,
    ) -> dict[str, str]:
        try:
            config_text = config_path.read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise MappingConfigurationNotFoundError(
                f"Mapping configuration not found: {config_path}"
            ) from exc
        except (OSError, UnicodeError) as exc:
            raise MappingConfigurationReadError(
                f"Unable to read mapping configuration: {config_path}"
            ) from exc

        try:
            config = yaml.load(config_text, Loader=_UniqueKeySafeLoader)
        except yaml.YAMLError as exc:
            raise InvalidMappingConfigurationError(
                f"Invalid YAML mapping configuration: {config_path}"
            ) from exc

        if not isinstance(config, dict):
            raise InvalidMappingConfigurationError(
                "Mapping configuration must be a YAML object"
            )
        if set(config) != {"version", "mappings"}:
            raise InvalidMappingConfigurationError(
                "Mapping configuration must contain only 'version' and 'mappings'"
            )
        if type(config["version"]) is not int or config["version"] != 1:
            raise InvalidMappingConfigurationError(
                "Mapping configuration version must be integer 1"
            )
        entries = config["mappings"]
        if not isinstance(entries, list):
            raise InvalidMappingConfigurationError(
                "'mappings' must be a list"
            )

        mappings: dict[str, str] = {}
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict) or set(entry) != {
                "source",
                "documentation",
            }:
                raise InvalidMappingConfigurationError(
                    f"Mapping entry {index} must contain only 'source' and "
                    "'documentation'"
                )
            source = self._validate_path(
                entry["source"],
                f"mapping entry {index} source",
                require_python=True,
            )
            documentation = self._validate_path(
                entry["documentation"],
                f"mapping entry {index} documentation",
            )
            if source in mappings:
                raise InvalidMappingConfigurationError(
                    f"Duplicate mapping for source path: {source}"
                )
            self._ensure_within_repository(repository_root, source)
            self._ensure_within_repository(repository_root, documentation)
            mappings[source] = documentation

        return mappings

    @staticmethod
    def _validate_path(
        value: Any,
        description: str,
        *,
        require_python: bool = False,
        error_type: type[DocumentationMappingError] = (
            InvalidMappingConfigurationError
        ),
    ) -> str:
        if not isinstance(value, str) or not value:
            raise error_type(
                f"{description} must be a non-empty string"
            )
        path = PurePosixPath(value)
        if (
            "\\" in value
            or "\x00" in value
            or ":" in value
            or path.is_absolute()
            or not path.parts
            or value != path.as_posix()
            or any(part in {".", ".."} for part in path.parts)
        ):
            raise error_type(
                f"{description} must be a normalized repository-relative path"
            )
        if require_python and path.suffix.lower() != ".py":
            raise error_type(
                f"{description} must identify a Python source file"
            )
        return path.as_posix()

    @staticmethod
    def _ensure_within_repository(
        repository_root: Path,
        relative_path: str,
    ) -> None:
        candidate = repository_root.joinpath(*PurePosixPath(relative_path).parts)
        try:
            resolved_path = candidate.resolve(strict=False)
        except OSError as exc:
            raise InvalidMappingConfigurationError(
                f"Unable to resolve configured path: {relative_path}"
            ) from exc
        if not resolved_path.is_relative_to(repository_root):
            raise InvalidMappingConfigurationError(
                f"Configured path escapes the repository: {relative_path}"
            )

    @classmethod
    def _repository_file_exists(
        cls,
        repository_root: Path,
        relative_path: str,
    ) -> bool:
        cls._ensure_within_repository(repository_root, relative_path)
        candidate = repository_root.joinpath(*PurePosixPath(relative_path).parts)
        try:
            return candidate.is_file()
        except OSError as exc:
            raise DocumentationMappingError(
                f"Unable to inspect documentation path: {relative_path}"
            ) from exc


def map_documentation(
    repository_path: str | Path,
    source_paths: Iterable[str],
) -> MappingResult:
    """Convenience function to map source files with the default config path."""
    return DocumentationMapper().map_sources(repository_path, source_paths)
