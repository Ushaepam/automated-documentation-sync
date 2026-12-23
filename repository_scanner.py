"""Local repository file scanner."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import stat
from typing import Iterator


SUPPORTED_SOURCE_SUFFIXES = frozenset({".py"})


@dataclass(frozen=True)
class FileInfo:
    """Information about a file discovered in a repository."""

    path: str
    supported: bool

    @property
    def is_supported(self) -> bool:
        """Return whether the file type is in the supported source scope."""
        return self.supported


class RepositoryScannerError(Exception):
    """Base exception for repository scanning failures."""


class RepositoryNotFoundError(RepositoryScannerError, FileNotFoundError):
    """Raised when the repository root does not exist."""


class RepositoryNotDirectoryError(RepositoryScannerError, NotADirectoryError):
    """Raised when the repository root is not a directory."""


class RepositoryNotGitRepositoryError(RepositoryScannerError, ValueError):
    """Raised when the directory is not a Git working tree."""


class RepositoryPermissionError(RepositoryScannerError, PermissionError):
    """Raised when repository contents cannot be read due to permissions."""


class RepositoryScanner:
    """Recursively discover files in a local repository directory."""

    EXCLUDED_DIRECTORIES = frozenset({".git", ".venv"})

    def __init__(
        self,
        repository_path: str | os.PathLike[str] | None = None,
    ) -> None:
        self.repository_path = (
            Path(repository_path) if repository_path is not None else None
        )

    def scan(
        self,
        repository_path: str | os.PathLike[str] | None = None,
    ) -> list[FileInfo]:
        """Scan *repository_path* and return structured file information."""
        selected_path = (
            repository_path
            if repository_path is not None
            else self.repository_path
        )
        if selected_path is None:
            raise TypeError("A repository directory path is required")
        root = Path(selected_path)

        if not root.exists():
            raise RepositoryNotFoundError(f"Repository not found: {root}")
        if not root.is_dir():
            raise RepositoryNotDirectoryError(
                f"Repository root is not a directory: {root}"
            )

        try:
            resolved_root = root.resolve(strict=True)
            git_marker = resolved_root / ".git"
            if git_marker.is_symlink() or not (
                git_marker.is_dir() or git_marker.is_file()
            ):
                raise RepositoryNotGitRepositoryError(
                    f"Not a Git working tree: {root}"
                )
            root_mode = resolved_root.stat().st_mode
            if (
                root_mode & (stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH) == 0
                or root_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH) == 0
            ):
                raise RepositoryPermissionError(
                    f"Permission denied for repository: {root}"
                )
            if not os.access(resolved_root, os.R_OK | os.X_OK):
                raise RepositoryPermissionError(
                    f"Permission denied for repository: {root}"
                )
            return list(self._walk(resolved_root))
        except RepositoryScannerError:
            raise
        except PermissionError as exc:
            raise RepositoryPermissionError(
                f"Permission denied while scanning repository: {root}"
            ) from exc
        except OSError as exc:
            raise RepositoryScannerError(
                f"Unable to scan repository: {root}: {exc}"
            ) from exc

    def _walk(self, root: Path) -> Iterator[FileInfo]:
        def onerror(error: OSError) -> None:
            if isinstance(error, PermissionError):
                raise RepositoryPermissionError(
                    f"Permission denied while scanning repository: {root}"
                ) from error
            raise RepositoryScannerError(
                f"Unable to scan repository: {root}: {error}"
            ) from error

        for current, directory_names, file_names in os.walk(
            root,
            topdown=True,
            onerror=onerror,
            followlinks=False,
        ):
            current_path = Path(current)

            directory_names[:] = [
                name
                for name in directory_names
                if name not in self.EXCLUDED_DIRECTORIES
                and self._directory_is_within_repository(
                    current_path / name, root
                )
            ]

            for name in file_names:
                if name in self.EXCLUDED_DIRECTORIES:
                    continue
                file_path = current_path / name
                if file_path.is_symlink():
                    try:
                        target = file_path.resolve(strict=True)
                    except FileNotFoundError:
                        continue
                    except PermissionError as exc:
                        raise RepositoryPermissionError(
                            f"Permission denied while inspecting file: {file_path}"
                        ) from exc
                    if not self._is_within(target, root):
                        continue

                relative_path = file_path.relative_to(root)
                yield FileInfo(
                    path=relative_path.as_posix(),
                    supported=file_path.suffix.lower() in SUPPORTED_SOURCE_SUFFIXES,
                )

    @staticmethod
    def _is_within(path: Path, root: Path) -> bool:
        try:
            path.relative_to(root)
            return True
        except ValueError:
            return False

    def _directory_is_within_repository(self, directory: Path, root: Path) -> bool:
        if not directory.is_symlink():
            return True
        try:
            target = directory.resolve(strict=True)
        except (FileNotFoundError, PermissionError):
            return False
        return self._is_within(target, root)


def scan_repository(
    repository_path: str | os.PathLike[str],
) -> list[FileInfo]:
    """Convenience function for scanning a local repository."""
    return RepositoryScanner().scan(repository_path)
