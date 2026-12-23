# Requirements-to-Architecture Traceability Matrix

**Sources:** [requirements.md](./requirements.md) and
[architecture.md](./architecture.md).

## Coverage Definitions

- **Covered:** The architecture explicitly assigns the requirement to a
  component, process, or control.
- **Partial:** The architecture addresses the requirement, but a material
  behavior, decision, or control remains unresolved or is not fully described.
- **Uncovered:** The architecture does not explicitly address the requirement.

An OPEN decision does not by itself mean a requirement has no architectural
coverage. It is called out in the notes and affects the status where it leaves
the behavior incomplete.

## Functional Requirements

| Requirement | Architecture component(s) | Architectural coverage | Status |
|---|---|---|---|
| FR-001 — Manual execution | Manual entry point, Run Orchestrator, Repository Scanner | Manual entry and scan orchestration are specified. | **Covered** |
| FR-002 — Repository input | Repository Scanner, Git adapter | Local paths and remote URLs are accepted; repository/access failures are surfaced. | **Covered** |
| FR-003 — Authentication | Repository Scanner, Git adapter, Configuration Loader | Configured Git credentials and user-supplied tokens are supported for private remotes. | **Covered** |
| FR-004 — Change detection | Change Detection Engine, Repository Scanner, Git adapter | Change detection is assigned to the engine, but exact last-commit and working-tree semantics remain OPEN. | **Partial** |
| FR-005 — Documentation mapping | Documentation Mapper, Configuration Loader | Explicit mappings and convention-based inference are inputs to the mapper. | **Covered** |
| FR-006 — Mapping conflicts | Documentation Mapper, Report Generator | Disagreement is reported without silently selecting a mapping. | **Covered** |
| FR-007 — Missing documentation | Documentation Mapper, Report Generator | A changed source file with no mapping is flagged; a nonexistent mapped target is not conflated with no mapping. | **Covered** |
| FR-008 — Outdatedness assessment | Documentation Sync Engine, Configuration Loader | Configured outdatedness rules are evaluated by the sync engine. Rule definitions/defaults remain OPEN. | **Covered** |
| FR-009 — Recommendations | Documentation Sync Engine, Documentation Mapper | The sync engine produces actionable recommendations linked to source changes and mapping evidence; it does not draft docs. | **Covered** |
| FR-010 — Recommendation validation | Documentation Validator, Documentation Sync Engine | A validator runs configured checks and returns findings. Supported checks and pass/fail policy remain OPEN. | **Covered** |
| FR-011 — Report generation | Report Generator, Configuration Loader | A configured report is written to a file; format and detail options remain OPEN. | **Covered** |
| FR-012 — Draft pull request | Run Orchestrator, Hosting-provider adapter | Draft PR support is architecturally represented, but the publishable change-set source and provider are unresolved. | **Partial** |
| FR-013 — Approval-gated publication | Run Orchestrator, Hosting-provider adapter | The approval gate and provider boundary are specified. Change-set source and provider-specific approval behavior remain unresolved. | **Partial** |
| FR-014 — Git implementation dependency | Git adapter, Repository Scanner, Change Detection Engine | The adapter boundary is specified; Git CLI versus Python library remains an open implementation choice. | **Covered** |

## Non-Functional Requirements

| Requirement | Architectural implementation | Status |
|---|---|---|
| NFR-001 — No external AI processing | Local analysis flow; architecture explicitly excludes external AI processing of repository content. | **Covered** |
| NFR-002 — Configurability | YAML Configuration Loader provides inputs for outdatedness rules, recommendation checks, report format/detail, and repository-protection enforcement. | **Covered** |
| NFR-003 — Performance baseline | Scalability section requires representative repository-size and scan-time baselines before implementation and performance commitments. Target values remain OPEN. | **Covered** |
| NFR-004 — Platform support | Deployment section defers the runtime/platform commitment until the support matrix is agreed. The matrix remains OPEN. | **Covered** |
| NFR-005 — Explicit failures | Components return explicit errors/results; the orchestrator propagates failure status and the report records the run outcome. | **Covered** |

## Security Requirements and Controls

| Requirement | Architectural control | Coverage gap / unresolved item | Status |
|---|---|---|---|
| SEC-001 — No external AI processing | Keep repository analysis local; do not integrate external AI processing. | None identified in the architecture. | **Covered** |
| SEC-002 — Private-repository authentication | Repository Scanner/Git adapter support configured Git credentials and supplied tokens. | Token storage, permissions, and retention are separate open controls under SEC-003/006. | **Covered** |
| SEC-003 — Configurable token storage | Configuration section states token-storage behavior is configurable; security section identifies storage as an open decision. | Storage mechanisms, allowed options, and safe defaults are not defined. | **Partial** |
| SEC-004 — Approval-gated push/merge | Architecture prohibits target-branch push and merge before provider-verified authorized approval, binds approval to the PR revision, and fails closed if verification is unavailable. | Provider-specific reviewer authorization and verification are still OPEN. | **Partial** |
| SEC-005 — Branch-protection and required-check policy | Architecture requires checking configured branch protections and required checks immediately before publication and failing closed when policy cannot be verified. | Repository-specific policy/defaults remain OPEN. | **Covered** |
| SEC-006 — Permissions, redaction, approval verification, audit | Architecture separates read-only and publishing credentials where supported, requires least privilege, blocks credential exposure in URLs/arguments/logs/reports/errors, and calls for shared redaction. | Exact permissions, storage/retention, redaction policy details, approval provider, and audit content/retention remain OPEN. | **Partial** |

## Requirements Without Full Architectural Coverage

No FR, NFR, or security requirement is wholly absent from the architecture.
The following requirements have only **partial** coverage and should not be
treated as implementation-ready:

1. **FR-004:** The comparison baseline is not precisely defined, including
   treatment of uncommitted changes.
2. **FR-012:** Draft PR creation is represented, but the architecture cannot
   identify what changes the PR contains until the source of publishable
   changes and hosting provider are decided.
3. **FR-013:** The approval gate is represented, but approval verification,
   provider behavior, and protection/check enforcement are unresolved.
4. **SEC-003:** Token-storage configurability is mentioned, but approved
   storage choices and defaults are absent.
5. **SEC-004:** The gate and fail-closed behavior are specified, but the
   provider-specific authorized-reviewer verification mechanism is unresolved.
6. **SEC-006:** Credential controls are specified at the architecture level,
   but exact permissions, storage/retention, redaction policy, provider
   verification, and audit controls remain open.

All other FR/NFR/security requirements are explicitly represented by an
architecture component or control in the tables above. Their configurable
values or implementation selections may still be OPEN in `requirements.md`.
