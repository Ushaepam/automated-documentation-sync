"""Git-based detection of changed supported source files."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
import os
from pathlib import Path, PurePosixPath
import subprocess
from typing import Callable

from repository_scanner import (
    RepositoryScanner,
    SUPPORTED_SOURCE_SUFFIXES,
)


GitProcessRunner = Callable[..., subprocess.CompletedProcess[bytes]]


@dataclass(frozen=True)
class ChangeSet:
    """File classifications between two committed repository trees."""

    base_revision: str | None
    target_revision: str
    added: tuple[str, ...]
    modified: tuple[str, ...]
    deleted: tuple[str, ...]
    unchanged: tuple[str, ...]

    @property
    def has_changes(self) -> bool:
        """Return whether the comparison found any supported file changes."""
        return bool(self.added or self.modified or self.deleted)


class ChangeDetectionError(RuntimeError):
    """Base exception for Git change detection failures."""


class RepositoryPathNotFoundError(ChangeDetectionError, FileNotFoundError):
    """Raised when the provided repository path does not exist."""


class NotGitRepositoryError(ChangeDetectionError, ValueError):
    """Raised when the provided path is not inside a Git working tree."""


class GitExecutableNotFoundError(ChangeDetectionError, FileNotFoundError):
    """Raised when the Git executable is unavailable."""


class InvalidRevisionReferenceError(ChangeDetectionError, ValueError):
    """Raised when a requested revision does not resolve to a commit."""


class GitCommandError(ChangeDetectionError):
    """Raised when a Git operation fails unexpectedly."""


class ChangeDetectionEngine:
    """Compare Git trees and classify supported Python source files.

    If ``base_revision`` is omitted, compare the target commit with its first
    parent. A root commit is compared with the empty tree. Only committed
    repository trees are considered; working-tree changes are not included.
    """

    EXCLUDED_DIRECTORIES = RepositoryScanner.EXCLUDED_DIRECTORIES

    def __init__(
        self,
        process_runner: GitProcessRunner | None = None,
    ) -> None:
        self._process_runner = (
            process_runner if process_runner is not None else subprocess.run
        )

    def detect_changes(
        self,
        repository_path: str | os.PathLike[str],
        *,
        base_revision: str | None = None,
        target_revision: str = "HEAD",
    ) -> ChangeSet:
        """Return supported-file changes between the selected Git revisions."""
        supplied_path = Path(repository_path)
        if not supplied_path.exists():
            raise RepositoryPathNotFoundError(
                f"Repository path does not exist: {supplied_path}"
            )
        if not supplied_path.is_dir():
            raise NotGitRepositoryError(
                f"Repository path is not a directory: {supplied_path}"
            )

        repository_root = self._repository_root(supplied_path)
        resolved_target = self._resolve_revision(
            repository_root,
            target_revision,
        )

        if base_revision is None:
            resolved_base = self._first_parent(repository_root, resolved_target)
        else:
            resolved_base = self._resolve_revision(
                repository_root,
                base_revision,
            )

        changes_output = self._diff(
            repository_root,
            resolved_base,
            resolved_target,
        )
        target_files_output = self._run_git(
            repository_root,
            "ls-tree",
            "-r",
            "--name-only",
            "-z",
            resolved_target,
            "--",
        )

        added, modified, deleted = self._parse_changes(changes_output)
        added = self._supported_paths(added)
        modified = self._supported_paths(modified)
        deleted = self._supported_paths(deleted)

        changed_paths = set(added) | set(modified)
        unchanged = self._supported_paths(
            os.fsdecode(path)
            for path in target_files_output.split(b"\0")
            if path
        )
        unchanged = tuple(path for path in unchanged if path not in changed_paths)

        return ChangeSet(
            base_revision=resolved_base,
            target_revision=resolved_target,
            added=added,
            modified=modified,
            deleted=deleted,
            unchanged=unchanged,
        )

    def _repository_root(self, supplied_path: Path) -> Path:
        resolved_path = supplied_path.resolve()
        completed = self._run_git_allow_failure(
            resolved_path,
            "rev-parse",
            "--show-toplevel",
        )
        stdout = completed.stdout or b""
        if completed.returncode != 0 or not stdout.strip():
            raise NotGitRepositoryError(
                f"Not a Git repository: {supplied_path}"
            )
        root = Path(os.fsdecode(stdout.rstrip(b"\r\n")))
        try:
            return root.resolve(strict=True)
        except OSError as exc:
            raise GitCommandError(
                f"Unable to resolve Git repository root: {supplied_path}"
            ) from exc

    def _resolve_revision(self, repository_root: Path, revision: str) -> str:
        if not revision:
            raise InvalidRevisionReferenceError("Revision reference is empty")

        completed = self._run_git_allow_failure(
            repository_root,
            "rev-parse",
            "--verify",
            "--end-of-options",
            f"{revision}^{{commit}}",
        )
        stdout = completed.stdout or b""
        if completed.returncode != 0 or not stdout.strip():
            raise InvalidRevisionReferenceError(
                f"Invalid commit revision: {revision}"
            )
        return os.fsdecode(stdout.strip())

    def _first_parent(
        self,
        repository_root: Path,
        target_revision: str,
    ) -> str | None:
        output = self._run_git(
            repository_root,
            "rev-list",
            "--parents",
            "-n",
            "1",
            target_revision,
        )
        fields = output.split()
        if not fields or os.fsdecode(fields[0]) != target_revision:
            raise GitCommandError(
                f"Unable to determine parent for revision: {target_revision}"
            )
        if len(fields) == 1:
            return None
        return os.fsdecode(fields[1])

    def _diff(
        self,
        repository_root: Path,
        base_revision: str | None,
        target_revision: str,
    ) -> bytes:
        if base_revision is None:
            return self._run_git(
                repository_root,
                "diff-tree",
                "--root",
                "--no-commit-id",
                "-r",
                "--name-status",
                "-z",
                "--no-renames",
                target_revision,
                "--",
            )
        return self._run_git(
            repository_root,
            "diff",
            "--no-ext-diff",
            "--name-status",
            "-z",
            "--no-renames",
            base_revision,
            target_revision,
            "--",
        )

    def _parse_changes(
        self,
        output: bytes,
    ) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
        fields = output.split(b"\0")
        if fields and fields[-1] == b"":
            fields.pop()

        added: list[str] = []
        modified: list[str] = []
        deleted: list[str] = []
        index = 0
        while index < len(fields):
            status = fields[index].decode("ascii", errors="strict")
            index += 1
            if index >= len(fields):
                raise GitCommandError("Malformed Git name-status output")
            path = os.fsdecode(fields[index])
            index += 1

            if status == "A":
                added.append(path)
            elif status == "D":
                deleted.append(path)
            elif status in {"M", "T"}:
                modified.append(path)
            else:
                raise GitCommandError(
                    f"Unsupported Git change status: {status}"
                )

        return (
            tuple(sorted(added)),
            tuple(sorted(modified)),
            tuple(sorted(deleted)),
        )

    def _supported_paths(self, paths: Iterable[str]) -> tuple[str, ...]:
        supported = {
            path
            for path in paths
            if PurePosixPath(path).suffix.lower() in SUPPORTED_SOURCE_SUFFIXES
            and not any(
                part in self.EXCLUDED_DIRECTORIES
                for part in PurePosixPath(path).parts
            )
        }
        return tuple(sorted(supported))

    def _run_git(
        self,
        repository_root: Path,
        *arguments: str,
    ) -> bytes:
        completed = self._execute_git(repository_root, *arguments)
        if completed.returncode != 0:
            error = os.fsdecode(completed.stderr or b"").strip()
            raise GitCommandError(f"Git command failed: {error}")
        return completed.stdout or b""

    def _run_git_allow_failure(
        self,
        repository_root: Path,
        *arguments: str,
    ) -> subprocess.CompletedProcess[bytes]:
        return self._execute_git(repository_root, *arguments)

    def _execute_git(
        self,
        repository_root: Path,
        *arguments: str,
    ) -> subprocess.CompletedProcess[bytes]:
        command = [
            "git",
            "-C",
            os.fspath(repository_root),
            *arguments,
        ]
        try:
            completed = self._process_runner(
                command,
                capture_output=True,
                check=False,
                shell=False,
            )
        except FileNotFoundError as exc:
            raise GitExecutableNotFoundError(
                "Git executable was not found"
            ) from exc
        except OSError as exc:
            raise GitCommandError("Unable to execute Git") from exc

        return completed


def detect_changes(
    repository_path: str | os.PathLike[str],
    *,
    base_revision: str | None = None,
    target_revision: str = "HEAD",
) -> ChangeSet:
    """Convenience function for detecting committed repository changes."""
    return ChangeDetectionEngine().detect_changes(
        repository_path,
        base_revision=base_revision,
        target_revision=target_revision,
    )
