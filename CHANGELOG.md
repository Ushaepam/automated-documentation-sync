
# Changelog

All notable changes to this project are documented here.

## [Unreleased]

### Added

- Added a manually invoked Python CLI that coordinates repository scanning,
  Git change detection, documentation mapping, recommendations, validation,
  and Markdown report generation.
- Added explicit YAML documentation mappings and structured results for
  changed, unmapped, and missing-documentation paths.
- Added unit and integration tests for the implemented components and
  end-to-end workflow.
- Added requirements, architecture, design review, implementation plans,
  traceability, verification reports, and Copilot customizations.

### Fixed

- Reject a documentation mapping target that resolves to the repository root.
- Redact `Authorization: token ...` credentials in rendered reports without
  redacting ordinary prose that mentions a token.

### Verification

- `python -m pytest -q`: 77 passed.
- Ruff on the changed mapper/report modules and tests: passed.
- `python -m ruff check .`: 5 existing findings remain in
  `change_detection_engine.py`, `repository_scanner.py`, and
  `tests/test_repository_scanner.py`.

### Known Limitations

- Repository scanning currently supports local repositories only; remote
  Git URLs and private-repository authentication are not implemented.
- Mapping is explicit-only; inferred mappings and configurable outdatedness
  rules are not implemented.
- Validation checks documentation content rather than configurable
  recommendation checks.
- Reports are Markdown-only; report format/detail settings are not
  configurable.
- Draft pull requests, provider-verified approvals, pushes, and merges are
  not implemented.
- Coverage tooling, dependency/CI configuration, and real-Git integration
  tests are not present.
