# Automated Documentation Sync — Implementation Plan

**Status:** Planning only. No implementation has started.
**Sources:** [requirements.md](./requirements.md),
[architecture.md](./architecture.md), and
[design-review.md](./design-review.md).

## Planning Rules

- **Priority:** P0 = decision or gate required before dependent implementation;
  P1 = required for the initial analysis/report release; P2 = provider-backed
  publishing or release hardening.
- **Complexity:** S = small, M = medium, L = large; relative estimates only,
  not time commitments.
- **Dependency IDs** identify actual prerequisites. Tasks without a dependency
  may proceed in parallel.
- Decision tasks require specification review/approval, not unit tests.
- All code tasks require focused Pytest coverage. Ruff and GitHub Actions
  checks are applied through the tooling and release tasks.

## Dependency-Ordered Tasks

### Decisions and implementation gates

#### IP-001 — Decide the source of publishable documentation changes

- **Task Description:** Resolve the conflict between recommendation-only
  behavior and the requirement to push/merge changes. Specify whether a
  developer supplies edits, another approved source supplies a change set, or
  automatic push/merge is removed from this story.
- **Related Requirement IDs:** FR-009, FR-012, FR-013, AC-007, AC-012, DR-001
- **Component:** Product scope / Documentation Sync Engine / publication flow
- **Dependencies:** None
- **Priority:** P0 — implementation blocker
- **Estimated complexity:** M
- **Expected files:** `requirements.md`, `architecture.md`,
  `design-review.md`
- **Unit tests required:** None; this is a product decision. Review the
  updated requirements and architecture for consistency.
- **Acceptance criteria:** Requirements identify the exact source and format
  of PR changes, or explicitly remove automated publication. FR-009,
  FR-012/013, and AC-007/012 no longer imply contradictory behavior.
- **Status:** Blocked pending stakeholder decision.

#### IP-002 — Define the Git change-detection baseline

- **Task Description:** Specify the exact comparison for “last commit,”
  including branch/commit references and treatment of staged, unstaged, and
  untracked files.
- **Related Requirement IDs:** FR-004, AC-003, TR-001, OPEN-001, DR-002
- **Component:** Change Detection Engine
- **Dependencies:** None
- **Priority:** P0 — core behavior blocker
- **Estimated complexity:** M
- **Expected files:** `requirements.md`, `architecture.md`,
  `design-review.md`
- **Unit tests required:** None; prepare expected diff cases for implementation
  tests.
- **Acceptance criteria:** A single comparison rule and working-tree policy
  are recorded, with examples that identify the expected changed Python paths.
- **Status:** Blocked pending stakeholder decision.

#### IP-003 — Select hosting provider and approval policy

- **Task Description:** Select supported hosting provider(s) and specify how
  authorized reviewers, approval for an exact PR revision, required checks,
  branch protection, push, and merge are verified.
- **Related Requirement IDs:** FR-012, FR-013, SEC-004, SEC-005, AC-010–012,
  OPEN-002, OPEN-011, OPEN-013, DR-003
- **Component:** Run Orchestrator / hosting-provider adapter
- **Dependencies:** None; provider capabilities may inform IP-004.
- **Priority:** P0 — publication security gate
- **Estimated complexity:** L
- **Expected files:** `requirements.md`, `architecture.md`,
  `design-review.md`
- **Unit tests required:** None; document provider contract and approval
  scenarios for later adapter tests.
- **Acceptance criteria:** Provider(s), authorized reviewer criteria,
  approval signal, required-check behavior, and fail-closed behavior are
  written and approved.
- **Status:** Blocked pending stakeholder decision.

#### IP-004 — Approve credential and sensitive-data policy

- **Task Description:** Define token storage/defaults, minimum permissions,
  scan-versus-publish credential boundaries, retention, redaction, and audit
  requirements.
- **Related Requirement IDs:** FR-003, SEC-002, SEC-003, SEC-006, OPEN-009,
  OPEN-010, OPEN-012, DR-006
- **Component:** Repository Scanner / Git adapter / hosting-provider adapter /
  Logging / Report Generator
- **Dependencies:** None for scan credentials; finalize provider-specific
  permissions after IP-003.
- **Priority:** P0 — required before private-repository or publishing
  credentials are implemented
- **Estimated complexity:** M
- **Expected files:** `requirements.md`, `architecture.md`,
  `design-review.md`
- **Unit tests required:** None; define secret-handling and audit test cases.
- **Acceptance criteria:** Approved defaults and permitted storage mechanisms
  are documented; scan and publication permissions are defined; log/report
  redaction and audit fields have testable rules.
- **Status:** Blocked pending security-policy approval.

#### IP-005 — Define configuration schema and mapping conventions

- **Task Description:** Agree the YAML schema/version, file location,
  defaults, explicit mapping format, inference conventions, and invalid or
  conflicting mapping behavior.
- **Related Requirement IDs:** FR-005, FR-006, FR-007, NFR-002, DEP-006,
  OPEN-005, DR-007
- **Component:** Configuration Loader / Documentation Mapper
- **Dependencies:** None
- **Priority:** P1 — required before configuration and mapping implementation
- **Estimated complexity:** M
- **Expected files:** `requirements.md`, `architecture.md`,
  `design-review.md`
- **Unit tests required:** None; supply valid, invalid, and conflict examples
  as specification fixtures.
- **Acceptance criteria:** Schema and mapping examples cover explicit
  mappings, inferred mappings, disagreement, no mapping, and nonexistent
  mapped targets without contradicting BR-004.
- **Status:** Blocked pending specification approval.

#### IP-006 — Define outdatedness and recommendation-validation behavior

- **Task Description:** Choose supported outdatedness rules and validator
  checks, their defaults, result states, and whether findings block PR
  creation or publication.
- **Related Requirement IDs:** FR-008, FR-009, FR-010, NFR-002, AC-006–008,
  TR-003, OPEN-006, OPEN-007, DR-004, DR-007
- **Component:** Documentation Sync Engine / Documentation Validator
- **Dependencies:** IP-005 for configuration conventions; IP-001 for
  publication-related policy.
- **Priority:** P1 for recommendations; P0 gate before publication
- **Estimated complexity:** M
- **Expected files:** `requirements.md`, `architecture.md`,
  `design-review.md`
- **Unit tests required:** None; document rule examples and expected
  pass/warn/fail outcomes for later tests.
- **Acceptance criteria:** The supported rules/check identifiers and their
  outcomes are specified. The policy for mapping conflicts and failed checks
  in the publication path is explicit.
- **Status:** Blocked pending product/QA decision.

#### IP-007 — Define report contract

- **Task Description:** Specify report formats, required fields, configurable
  detail, output-path/naming behavior, overwrite behavior, and sensitive-data
  redaction requirements.
- **Related Requirement IDs:** FR-011, NFR-002, AC-009, TR-004, OPEN-004,
  OPEN-010, DR-008
- **Component:** Report Generator
- **Dependencies:** IP-004 for redaction policy
- **Priority:** P1
- **Estimated complexity:** M
- **Expected files:** `requirements.md`, `architecture.md`,
  `design-review.md`
- **Unit tests required:** None; define golden report examples for supported
  formats.
- **Acceptance criteria:** A versioned report contract identifies mandatory
  fields and deterministic output behavior for each selected format/detail
  level.
- **Status:** Blocked pending specification approval.

#### IP-008 — Agree platform and performance baselines

- **Task Description:** Define supported operating systems and representative
  repository size, file-count, and scan-time targets before implementation.
- **Related Requirement IDs:** NFR-003, NFR-004, TR-008, OPEN-003, OPEN-008,
  DR-009
- **Component:** Cross-cutting runtime / Repository Scanner / Change
  Detection Engine
- **Dependencies:** None
- **Priority:** P0 — NFR-003 requires baselines before implementation
- **Estimated complexity:** M
- **Expected files:** `requirements.md`, `architecture.md`,
  `design-review.md`
- **Unit tests required:** None; specify benchmark fixtures and environment.
- **Acceptance criteria:** OS matrix and measurable repository/scan targets
  are recorded before implementation work begins.
- **Status:** Blocked pending stakeholder agreement.

#### IP-009 — Decide manual interface and Git adapter implementation

- **Task Description:** Confirm the manual-run interface (CLI is proposed but
  not approved) and choose Git CLI or Python Git library within FR-014.
- **Related Requirement IDs:** FR-001, FR-002, FR-014, NFR-004, DEP-002,
  OPEN-003
- **Component:** Application entry point / Git adapter
- **Dependencies:** IP-008 for supported platform constraints
- **Priority:** P1
- **Estimated complexity:** S
- **Expected files:** `architecture.md`, `design-review.md`, optionally an
  architecture decision record under `docs/decisions/`
- **Unit tests required:** None; document the decision and compatibility
  rationale.
- **Acceptance criteria:** The invocation contract and Git implementation are
  selected without changing manual-trigger or repository-input requirements.
- **Status:** Open decision.

#### IP-010 — Ratify architecture security controls

- **Task Description:** Obtain human review of security controls added to the
  architecture after the design review, including exact-revision approval,
  least privilege, safe declarative YAML, fail-closed publishing, and CI
  secret controls.
- **Related Requirement IDs:** SEC-001–006, NFR-001, DR-003, DR-004, DR-006
- **Component:** Cross-cutting security architecture
- **Dependencies:** IP-003, IP-004, IP-005, IP-006, IP-007
- **Priority:** P0 — design approval gate
- **Estimated complexity:** M
- **Expected files:** `architecture.md`, `requirements.md`,
  `design-review.md`
- **Unit tests required:** None; record reviewer decision and update
  requirements/architecture consistently.
- **Acceptance criteria:** Each added control is accepted, revised, or
  explicitly rejected by an identified human reviewer; no control is treated
  as approved solely because it appears in the architecture.
- **Status:** Blocked pending human review.

### Foundation and analysis/report implementation

#### IP-011 — Establish Python project and CI foundation

- **Task Description:** Create the package/test layout and configure Python
  3.12+, Pytest, Ruff, and GitHub Actions.
- **Related Requirement IDs:** DEP-001, DEP-005
- **Component:** Project foundation / CI
- **Dependencies:** IP-008, IP-009
- **Priority:** P1
- **Estimated complexity:** S
- **Expected files:** `pyproject.toml`, `src/doc_sync/__init__.py`,
  `tests/conftest.py`, `.github/workflows/ci.yml`, `.gitignore`
- **Unit tests required:** Smoke-check test discovery and package import;
  workflow must run the same pytest/Ruff commands locally and in CI.
- **Acceptance criteria:** CI installs the project on the selected Python
  version, discovers tests, runs Ruff, and reports failures as failed jobs.
- **Status:** Planned; do not start until the NFR-003 gate is met.

#### IP-012 — Implement configuration loader and domain contracts

- **Task Description:** Implement validated configuration loading and shared
  typed input/result contracts used by the pipeline.
- **Related Requirement IDs:** NFR-002, NFR-005, SEC-001, SEC-003, FR-005,
  FR-008, FR-010, FR-011
- **Component:** Configuration Loader / shared domain models
- **Dependencies:** IP-005, IP-006, IP-007, IP-010, IP-011
- **Priority:** P1
- **Estimated complexity:** M
- **Expected files:** `src/doc_sync/config/loader.py`,
  `src/doc_sync/domain/models.py`, `tests/unit/config/test_loader.py`,
  `tests/unit/domain/`
- **Unit tests required:** Valid configuration; missing/unknown fields;
  invalid values; unsupported rule identifiers; safe rejection of executable
  or malformed YAML; typed result construction.
- **Acceptance criteria:** Approved configuration loads deterministically;
  invalid or unsupported input returns an explicit failure; repository
  configuration cannot execute code.

#### IP-013 — Implement Git adapter and Repository Scanner

- **Task Description:** Implement the selected Git adapter and local/remote
  repository scanning, including access/authentication failure reporting.
- **Related Requirement IDs:** FR-001, FR-002, FR-003, FR-014, NFR-005,
  SEC-002
- **Component:** Repository Scanner / Git adapter
- **Dependencies:** IP-003, IP-004, IP-009, IP-010, IP-011, IP-012
- **Priority:** P1
- **Estimated complexity:** L
- **Expected files:** `src/doc_sync/git/adapter.py`,
  `src/doc_sync/scanning/repository_scanner.py`,
  `tests/unit/git/`, `tests/unit/scanning/`
- **Unit tests required:** Valid local repository; invalid path/URL; remote
  access denied; credential failure; Git command failure; URL/ref validation;
  no shell execution; secret redaction.
- **Acceptance criteria:** Scanner accepts supported local/remote inputs,
  returns repository metadata on success, and emits explicit failures without
  leaking credentials.

#### IP-014 — Implement Change Detection Engine

- **Task Description:** Compare repository revisions using the approved
  baseline policy and return changed Python paths.
- **Related Requirement IDs:** FR-004, AC-003, TR-001
- **Component:** Change Detection Engine
- **Dependencies:** IP-002, IP-013
- **Priority:** P1
- **Estimated complexity:** M
- **Expected files:** `src/doc_sync/change_detection/engine.py`,
  `tests/unit/change_detection/`
- **Unit tests required:** Known commit diffs; added/modified/deleted/renamed
  Python files; non-Python exclusion; working-tree cases specified by IP-002;
  missing/ambiguous baseline failures.
- **Acceptance criteria:** Test repositories produce exactly the expected
  changed Python-path set for every approved baseline case.

#### IP-015 — Implement Documentation Mapper

- **Task Description:** Resolve explicit and inferred documentation mappings,
  conflicts, and changed source files with no mapping.
- **Related Requirement IDs:** FR-005, FR-006, FR-007, AC-004, AC-005, TR-002
- **Component:** Documentation Mapper
- **Dependencies:** IP-005, IP-012, IP-014
- **Priority:** P1
- **Estimated complexity:** M
- **Expected files:** `src/doc_sync/mapping/mapper.py`,
  `tests/unit/mapping/`
- **Unit tests required:** Explicit mapping, inferred mapping, conflict,
  unmapped changed source, nonexistent mapped target, invalid configuration,
  mapping provenance.
- **Acceptance criteria:** Conflict results are reported rather than silently
  resolved; missing-documentation results follow BR-004.

#### IP-016 — Implement Documentation Sync Engine

- **Task Description:** Evaluate approved outdatedness rules and produce
  actionable recommendations linked to source changes and mapping evidence.
- **Related Requirement IDs:** FR-008, FR-009, AC-006, AC-007
- **Component:** Documentation Sync Engine
- **Dependencies:** IP-006, IP-012, IP-015
- **Priority:** P1
- **Estimated complexity:** M
- **Expected files:** `src/doc_sync/sync/engine.py`,
  `tests/unit/sync/`
- **Unit tests required:** Each approved outdatedness rule; no relevant change;
  mapped and unmapped cases; traceable recommendation output; invalid rule
  configuration.
- **Acceptance criteria:** For approved fixtures, outputs match expected
  recommendations and evidence; no documentation text or draft is generated.

#### IP-017 — Implement Documentation Validator

- **Task Description:** Run approved recommendation checks and return
  per-check outcomes and findings.
- **Related Requirement IDs:** FR-010, AC-008, NEG-006, TR-003
- **Component:** Documentation Validator
- **Dependencies:** IP-006, IP-012, IP-016
- **Priority:** P1
- **Estimated complexity:** M
- **Expected files:** `src/doc_sync/validation/validator.py`,
  `tests/unit/validation/`
- **Unit tests required:** Passing, failing, skipped/unsupported, and
  execution-error cases; invalid configuration; publication-gate outcome
  policy from IP-006.
- **Acceptance criteria:** Every configured check reports its approved result
  state; failures and execution errors are never reported as success.

#### IP-018 — Implement Report Generator

- **Task Description:** Render and write the run result using the approved
  report format, schema, detail, and path rules.
- **Related Requirement IDs:** FR-011, AC-009, AC-014, NEG-007, TR-004,
  SEC-006
- **Component:** Report Generator
- **Dependencies:** IP-004, IP-007, IP-012, IP-016
- **Priority:** P1
- **Estimated complexity:** M
- **Expected files:** `src/doc_sync/reporting/generator.py`,
  `tests/unit/reporting/`
- **Unit tests required:** Golden outputs for each approved format/detail;
  required fields; write permission failure; overwrite behavior; malformed
  result; secret redaction and field allowlist.
- **Acceptance criteria:** Output matches approved report fixtures; a write
  failure is explicit and does not convert a failed run to success.

#### IP-019 — Implement manual run orchestration

- **Task Description:** Connect scanner, change detection, mapping, sync,
  validation, and report components through the approved manual interface.
- **Related Requirement IDs:** FR-001–FR-011, NFR-005, AC-001–AC-009,
  AC-014
- **Component:** Run Orchestrator / application entry point
- **Dependencies:** IP-009, IP-011, IP-012, IP-013, IP-014, IP-015, IP-016,
  IP-017, IP-018
- **Priority:** P1
- **Estimated complexity:** M
- **Expected files:** `src/doc_sync/orchestrator.py`,
  `src/doc_sync/cli.py` (only if CLI is approved),
  `tests/unit/test_orchestrator.py`
- **Unit tests required:** Pipeline ordering; no-change run; propagated
  scanner/diff/mapping/validation/report errors; failure status preservation;
  no external AI calls.
- **Acceptance criteria:** A manual run invokes components in order, returns
  explicit success/failure, and writes the configured report without
  bypassing component failures.

#### IP-020 — Complete repository integration tests

- **Task Description:** Verify the complete analysis/report pipeline against
  temporary local and bare-remote Git repositories and approved configuration
  fixtures.
- **Related Requirement IDs:** FR-001–FR-011, NFR-001, NFR-005, AC-001,
  AC-002–AC-009, AC-013–AC-014, TR-001–TR-004, TR-007, TR-009
- **Component:** Cross-component integration
- **Dependencies:** IP-019
- **Priority:** P1
- **Estimated complexity:** M
- **Expected files:** `tests/integration/test_local_scan.py`,
  `tests/integration/test_remote_scan.py`, `tests/fixtures/`
- **Unit tests required:** Not applicable; this task adds integration tests
  using temporary repositories and deterministic fixtures.
- **Acceptance criteria:** End-to-end scenarios verify local and remote
  repository input, changed paths, mappings, recommendations, validation,
  report contents, negative cases, and failure status without accessing
  production repositories or credentials.

### Conditional publication and release

#### IP-021 — Implement hosting-provider publication adapter

- **Task Description:** Implement draft PR creation, approval verification,
  and approved push/merge using the chosen provider and defined change-set
  source. Enforce the approved fail-closed and repository-protection policy.
- **Related Requirement IDs:** FR-012, FR-013, SEC-004, SEC-005, SEC-006,
  AC-010–AC-012, TR-005
- **Component:** Run Orchestrator / hosting-provider adapter
- **Dependencies:** IP-001, IP-003, IP-004, IP-006, IP-010, IP-019
- **Priority:** P2; blocked until all publication gates are resolved
- **Estimated complexity:** L
- **Expected files:** `src/doc_sync/publishing/adapter.py`,
  `src/doc_sync/publishing/workflow.py`,
  `tests/unit/publishing/`
- **Unit tests required:** No approval; unauthorized reviewer; stale approval
  or changed revision; failed required check; failed validation; mapping
  conflict policy; provider errors; ambiguous push/merge outcomes; idempotent
  reconciliation; credential redaction.
- **Acceptance criteria:** Draft preparation follows approved policy;
  target-branch push and merge cannot occur before verified approval for the
  applicable revision; policy/check verification failure blocks publication;
  partial results are explicit.
- **Status:** Blocked by DR-001, DR-003, DR-004, and DR-005.

#### IP-022 — Run provider sandbox integration tests

- **Task Description:** Verify provider-specific draft, approval, status-check,
  push, and merge behavior using a sandbox/test repository.
- **Related Requirement IDs:** FR-012, FR-013, AC-010–AC-012, TR-005, TR-006
- **Component:** Hosting-provider adapter / publication workflow
- **Dependencies:** IP-003, IP-004, IP-021
- **Priority:** P2
- **Estimated complexity:** L
- **Expected files:** `tests/integration/test_publishing.py`,
  `tests/fixtures/provider/`
- **Unit tests required:** Not applicable; add sandbox integration scenarios
  and contract tests with mocked provider errors.
- **Acceptance criteria:** Pre-approval attempts cannot push/merge; only
  authorized approval for the relevant revision allows the approved action;
  missing required checks or provider uncertainty fail closed.

#### IP-023 — Complete release quality and performance gates

- **Task Description:** Run the full approved CI suite, platform matrix,
  performance benchmarks, and security-sensitive regression tests.
- **Related Requirement IDs:** NFR-001–NFR-005, SEC-001–SEC-006, TR-005–TR-009
- **Component:** CI / cross-cutting quality
- **Dependencies:** IP-008, IP-010, IP-020; IP-022 if publishing is in release
  scope
- **Priority:** P1 for analysis/report release; P2 for publishing release
- **Estimated complexity:** M
- **Expected files:** `.github/workflows/ci.yml`,
  `tests/performance/`, `docs/` test and release guidance
- **Unit tests required:** Existing component unit tests remain mandatory;
  this task adds benchmark and workflow-level checks rather than duplicating
  unit tests.
- **Acceptance criteria:** CI passes on the approved OS/Python matrix;
  benchmarks meet agreed NFR-003 targets; Ruff and Pytest pass; security
  regression checks cover credential redaction, safe configuration, and
  approval gating.

## Parallel Tasks

- **Decision phase:** IP-001, IP-002, IP-003, IP-005, IP-007, and IP-008 can
  proceed independently. IP-004 can begin in parallel with IP-003, with
  provider-specific permission details finalized after IP-003.
- **Foundation:** IP-011 can begin after IP-008/IP-009 while remaining
  decision documents are completed.
- **Implementation:** IP-012 establishes the shared configuration/domain
  contracts before dependent components begin. IP-013 then precedes
  change-detection implementation.
- **Pipeline:** IP-017 (validator) and IP-018 (reporter) can proceed in
  parallel after IP-016 because both consume the agreed sync/run-result
  contracts.
- **Publication:** IP-021 must not start until IP-001, IP-003, IP-004, IP-006,
  and IP-010 are complete.

## Blocked Tasks

- **IP-011 through IP-023:** No implementation begins before IP-008 is
  complete because NFR-003 requires the performance baseline before
  implementation.
- **IP-013:** Blocked on Git adapter/interface choice and credential policy
  (IP-004, IP-009).
- **IP-014:** Blocked on exact baseline semantics (IP-002).
- **IP-015 through IP-018:** Blocked on the applicable mapping, rules,
  validation, report, and configuration contracts (IP-005–IP-007).
- **IP-019:** Blocked until all analysis/report components and the manual
  interface are ready.
- **IP-021 and IP-022:** Blocked on the publishable change source, provider,
  approval policy, credentials, and quality gate (IP-001, IP-003, IP-004,
  IP-006, IP-010).
- **IP-023 publishing release gate:** Blocked until IP-021/IP-022 and human
  approval of required controls are complete.

## Critical Path

### Analysis and report release

`IP-008 → IP-011 → IP-012 → IP-013 → IP-014 → IP-015 → IP-016 →
(IP-017 || IP-018) → IP-019 → IP-020 → IP-023`

IP-002, IP-005, IP-006, IP-007, and IP-009 are decision prerequisites on this
path. They can be resolved in parallel where their dependencies permit.

### Full publication release

`IP-001 + IP-003 + IP-004 + IP-006 + IP-010 → IP-021 → IP-022 → IP-023`

The publication path also depends on the completed analysis/report path. It
remains blocked until the source of publishable changes and provider approval
contract are approved.

## Testing Milestones

| Milestone | Exit criteria |
|---|---|
| TM-0 — Decision baseline | Blocking OPEN items and security controls are resolved or formally accepted by human reviewers. |
| TM-1 — Tooling | Python 3.12+ package/test discovery, Ruff, and GitHub Actions checks run successfully. |
| TM-2 — Component unit tests | Configuration, Git/scanner, change detection, mapping, sync, validation, and reporting tests pass. |
| TM-3 — Local end-to-end | Temporary repository tests verify the full scan-to-report path, including negative/error scenarios. |
| TM-4 — Provider security | Sandbox tests prove revision-bound approval, required-check enforcement, fail-closed behavior, and partial-operation reporting. |
| TM-5 — Release gates | Approved platform matrix, performance targets, CI, and security regression checks pass. |

## Integration Milestones

| Milestone | Integrated behavior |
|---|---|
| IM-1 — Repository input to changes | Repository Scanner and Git adapter feed the Change Detection Engine. |
| IM-2 — Changes to recommendations | Change Detection Engine, Documentation Mapper, and Documentation Sync Engine produce traceable recommendations. |
| IM-3 — Recommendation to report | Validator and Report Generator produce the approved report contract and explicit run status. |
| IM-4 — Manual end-to-end scan | Run Orchestrator connects local/remote scan inputs through report output. |
| IM-5 — Conditional PR lifecycle | Hosting adapter prepares a draft and enforces approval, checks, push/merge, and recovery policy. |

## Plan Exit Condition

This plan does not authorize implementation. Begin implementation only after
the mandatory design-review issues are resolved or formally accepted by
identified human reviewers and the project owner approves the implementation
phase.
