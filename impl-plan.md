# Automated Documentation Sync — Implementation Plan

## Plan Status

This is a **conditional implementation plan**, not authorization to start
implementation. The prompt refers to an approved design, but
[design-review.md](./design-review.md) currently records **NOT APPROVED**.
Follow that recorded status until mandatory issues are resolved or formally
accepted by identified human reviewers.

This plan is based on [requirements.md](./requirements.md),
[architecture.md](./architecture.md), and
[design-review.md](./design-review.md). No source code is generated here.

## Priorities

- **P0 — Gate:** Resolve before dependent implementation or publication.
- **P1 — Analysis/report MVP:** Required for the manually run scan and report
  path.
- **P2 — Publishing/release:** Required only if draft PR and automated
  post-approval push/merge remain in scope.

Complexity estimates are relative: **S** small, **M** medium, **L** large.

## Implementation Phases and Tasks

### Phase 0 — Resolve design-review gates

These are specification and approval tasks, not coding tasks. They may proceed
in parallel where dependencies allow. No implementation phase starts until the
NFR-003 baseline and design approval gate are satisfied.

| ID / Priority | Task and traceability | Dependencies | Test / acceptance strategy |
|---|---|---|---|
| **IP-001 / P0** | Decide the source of publishable documentation changes. **Trace:** FR-009, FR-012, FR-013, DR-001. | None | No unit tests. Update requirements and architecture; confirm PR contents and whether automatic push/merge remain in scope. |
| **IP-002 / P0** | Define the exact Git baseline and treatment of staged, unstaged, and untracked files. **Trace:** FR-004, AC-003, TR-001, DR-002. | None | No unit tests. Approve comparison examples with expected changed Python paths. |
| **IP-003 / P0** | Select hosting provider(s), authorized reviewer model, approval signal, required checks, and branch-protection behavior. **Trace:** FR-012, FR-013, SEC-004, SEC-005, DR-003. | None; provider capabilities inform IP-004. | No unit tests. Approve a provider contract and pre-/post-approval scenarios. |
| **IP-004 / P0** | Approve token storage, minimum permissions, credential separation, retention, redaction, and audit policy. **Trace:** FR-003, SEC-002, SEC-003, SEC-006, DR-006. | Can start with IP-003; finalize provider permissions after IP-003. | No unit tests. Approve a security policy and define credential/redaction test cases. |
| **IP-005 / P0** | Define versioned YAML schema, configuration location/defaults, mapping format, inference conventions, and invalid/conflict behavior. **Trace:** FR-005–FR-007, NFR-002, OPEN-005, DR-007. | None | No unit tests. Review valid, invalid, conflict, unmapped, and nonexistent-target examples. |
| **IP-006 / P0** | Define outdatedness rules, validator checks/result states, and whether conflicts or failed validation block publication. **Trace:** FR-008–FR-010, AC-006–AC-008, DR-004. | IP-005; IP-001 for publication policy. | No unit tests. Approve rule/check identifiers and expected pass/warn/fail outcomes. |
| **IP-007 / P1** | Define report formats, required fields, detail settings, output path/overwrite behavior, and redaction contract. **Trace:** FR-011, NFR-002, AC-009, TR-004, DR-008. | IP-004 | No unit tests. Approve versioned report examples and output behavior. |
| **IP-008 / P0** | Agree supported OS matrix and measurable repository-size, file-count, and scan-time baselines **before implementation**. **Trace:** NFR-003, NFR-004, TR-008, DR-009. | None | No unit tests. Approve benchmark environment and measurable targets. |
| **IP-009 / P0** | Choose manual-run interface and Git CLI versus Python Git library. CLI is proposed, not yet approved. **Trace:** FR-001, FR-014, DEP-002, OPEN-003. | IP-008 for platform constraints | No unit tests. Record an engineering decision compatible with FR-001/FR-014 and Git safety controls. |
| **IP-010 / P0** | Obtain human ratification of architecture security controls and update requirements/design-review disposition. **Trace:** SEC-001–SEC-006, NFR-001, DR-003, DR-004, DR-006. | IP-003–IP-007 | No unit tests. Record accepted/revised/rejected controls and identified human approval. |

**Phase exit:** Mandatory design-review issues are resolved or formally
accepted by identified human reviewers, and the design-review status is
updated. IP-001 through IP-010 remain open or blocked until decisions are
recorded.

### Phase 1 — Project foundation

| ID / Priority | Task and traceability | Dependencies | Test strategy |
|---|---|---|---|
| **IP-011 / P1** | Establish package/test layout and configure Python 3.12+, Pytest, Ruff, and GitHub Actions. **Trace:** DEP-001, DEP-005; **engineering activity:** ENG-001 project/CI bootstrap. | IP-008, IP-009 | Smoke-test package import and test discovery; verify CI runs Pytest and Ruff and fails on errors. |

### Phase 2 — Shared contracts and repository input

| ID / Priority | Task and traceability | Dependencies | Test strategy |
|---|---|---|---|
| **IP-012 / P1** | Implement validated YAML loading and shared typed domain/result contracts. **Trace:** NFR-002, NFR-005, SEC-001, SEC-003, FR-005, FR-008, FR-010, FR-011. | IP-005–IP-007, IP-010, IP-011 | Unit-test valid/invalid config, unknown fields/rule IDs, malformed YAML, safe declarative-only behavior, and deterministic domain results. |
| **IP-013 / P1** | Implement Git adapter and Repository Scanner for local and remote repositories. **Trace:** FR-001–FR-003, FR-014, NFR-005, SEC-002. | IP-004, IP-009–IP-012 | Unit-test valid local repo, invalid input, remote/auth failures, Git errors, URL/ref validation, no-shell invocation, and secret redaction. |

### Phase 3 — Core analysis pipeline

| ID / Priority | Task and traceability | Dependencies | Test strategy |
|---|---|---|---|
| **IP-014 / P1** | Implement change detection using the approved baseline; return changed Python paths. **Trace:** FR-004, AC-003, TR-001. | IP-002, IP-013 | Unit-test exact commit fixtures, add/modify/delete/rename cases, Python filtering, agreed working-tree cases, and missing/ambiguous baseline failures. |
| **IP-015 / P1** | Implement explicit/inferred documentation mapping, conflict reporting, and unmapped-source detection. **Trace:** FR-005–FR-007, AC-004/005, TR-002. | IP-005, IP-012, IP-014 | Unit-test explicit/inferred mappings, disagreement, no mapping, nonexistent mapped target, invalid config, and mapping provenance. |
| **IP-016 / P1** | Implement configured outdatedness rules and traceable actionable recommendations; do not generate documentation. **Trace:** FR-008, FR-009, AC-006/007. | IP-001, IP-006, IP-012, IP-015 | Unit-test every approved rule, no-change cases, mapped/unmapped cases, evidence links, and invalid rule configuration. |

### Phase 4 — Validation, reporting, and end-to-end scan

| ID / Priority | Task and traceability | Dependencies | Test strategy |
|---|---|---|---|
| **IP-017 / P1** | Implement configured recommendation validation and per-check outcomes. **Trace:** FR-010, AC-008, NEG-006, TR-003. | IP-006, IP-012, IP-016 | Unit-test pass/fail/error/unsupported cases, invalid configuration, and the approved publication-gate policy. |
| **IP-018 / P1** | Implement file report generation for the approved report contract. **Trace:** FR-011, AC-009/014, NEG-007, TR-004, SEC-006. | IP-004, IP-007, IP-012, IP-016 | Unit-test golden formats/details, required fields, write/overwrite failures, malformed result, redaction, and report-field allowlist. |
| **IP-019 / P1** | Orchestrate the manual scan pipeline using the approved entry point. **Trace:** FR-001–FR-011, NFR-005, AC-001–AC-009/014. | IP-009, IP-011–IP-018 | Unit-test component ordering, no-change runs, propagated failures, status preservation, and absence of external AI calls. |
| **IP-020 / P1** | Verify local and remote repository analysis through integration tests using controlled repositories. **Trace:** FR-001–FR-011, AC-001–AC-009/013/014, TR-001–TR-004, TR-007, TR-009. | IP-019 | Integration-test temporary local and bare-remote Git repositories, expected changed paths, mappings, recommendations, validation, report output, and negative scenarios; use no production credentials. |

### Phase 5 — Conditional publication workflow

| ID / Priority | Task and traceability | Dependencies | Test strategy |
|---|---|---|---|
| **IP-021 / P2** | Implement the provider adapter and gated publication workflow using the approved change-set source and provider policy. **Trace:** FR-012/013, SEC-004–SEC-006, AC-010–AC-012, TR-005. | IP-001, IP-003, IP-004, IP-006, IP-010, IP-019 | Unit-test no/unauthorized/stale approval, changed revision, failed required checks, failed validation, conflict policy, provider errors, ambiguous outcomes, reconciliation, and credential redaction. |
| **IP-022 / P2** | Verify provider-specific draft/approval/push/merge behavior in a sandbox. **Trace:** FR-012/013, AC-010–AC-012, TR-005/006. | IP-003, IP-004, IP-021 | Sandbox-test that pre-approval actions cannot push/merge and that approval/policy uncertainty fails closed; use contract tests for provider errors. |

### Phase 6 — Release quality gates

| ID / Priority | Task and traceability | Dependencies | Test strategy |
|---|---|---|---|
| **IP-023 / P1 for analysis/report; P2 for publishing** | Run the approved platform matrix, performance benchmarks, CI, and security regression suite. **Trace:** NFR-001–NFR-005, SEC-001–SEC-006, TR-005–TR-009. | IP-008, IP-010, IP-020; IP-022 if publishing is in scope | Verify Pytest/Ruff/CI, benchmarks against approved NFR-003 targets, platform matrix, credential redaction, safe configuration, and approval gate. |

## Task Dependencies

The dependency graph is:

```text
IP-008 + IP-009 -> IP-011
IP-005 + IP-006 + IP-007 + IP-010 + IP-011 -> IP-012
IP-003 + IP-004 + IP-009 + IP-010 + IP-011 + IP-012 -> IP-013
IP-002 + IP-013 -> IP-014 -> IP-015 -> IP-016
IP-006 + IP-012 + IP-016 -> IP-017
IP-004 + IP-007 + IP-012 + IP-016 -> IP-018
IP-009 + IP-011..IP-018 -> IP-019 -> IP-020
IP-001 + IP-003 + IP-004 + IP-006 + IP-010 + IP-019 -> IP-021 -> IP-022
IP-008 + IP-010 + IP-020 (+ IP-022 for publishing) -> IP-023
```

IP-001 through IP-010 are decision/approval gates. Their dependency details
are listed in Phase 0; they do not imply that any OPEN decision is already
approved.

## Blocked Tasks

- **All implementation tasks IP-011–IP-023:** Blocked until IP-008 is complete
  because NFR-003 requires the performance baseline before implementation,
  and until IP-010/design approval is complete.
- **IP-013:** Also blocked on Git/interface and credential decisions
  (IP-004, IP-009). Hosting-provider selection IP-003 is required for PR
  operations, not for provider-neutral Git scanning.
- **IP-014:** Blocked on the baseline decision (IP-002).
- **IP-015–IP-018:** Blocked on approved config, mapping, rules, validation,
  and report contracts (IP-005–IP-007).
- **IP-019–IP-020:** Blocked until analysis components are ready.
- **IP-021–IP-022:** Blocked on the change-set source, hosting provider,
  credential policy, validation gate, and human ratification of security
  controls (IP-001, IP-003, IP-004, IP-006, IP-010).
- **IP-023 publishing release gate:** Blocked until provider sandbox tests pass
  and publication decisions are approved.

## Parallel Execution Opportunities

- **Decision work:** IP-001, IP-002, IP-003, IP-005, IP-007, and IP-008 can
  proceed concurrently. IP-004 can start with IP-003; provider-specific
  permissions are finalized after provider selection.
- **Foundation:** IP-011 follows IP-008/IP-009; other non-dependent decision
  reviews may continue in parallel.
- **Implementation:** IP-012 precedes components that consume its domain and
  configuration contracts. IP-017 and IP-018 can proceed in parallel after
  IP-016.
- **Release paths:** Analysis/report integration (IP-019/IP-020) and provider
  adapter design preparation can be planned separately, but publication
  implementation remains blocked by its decision gates.

## Critical Path

### Analysis and report release

`IP-008 → IP-011 → IP-012 → IP-013 → IP-014 → IP-015 → IP-016 →
(IP-017 || IP-018) → IP-019 → IP-020 → IP-023`

IP-002, IP-005, IP-006, IP-007, IP-009, and IP-010 are prerequisites on this
path and must be completed at their dependency points.

### Full publication release

`IP-001 + IP-003 + IP-004 + IP-006 + IP-010 → IP-021 → IP-022 → IP-023`

This path also requires the completed analysis/report path. It cannot proceed
until the source of publishable changes and provider approval contract are
approved.

## Test Strategy Per Phase

1. **Phase 0:** Specification reviews, signed decisions, requirements/
   architecture consistency checks; no unit tests.
2. **Phase 1:** Test discovery, package import, Ruff, and CI workflow smoke
   checks.
3. **Phases 2–3:** Isolated Pytest suites with fakes plus temporary Git
   repositories for scanner and change-detection behavior.
4. **Phase 4:** Component unit tests followed by end-to-end local/remote
   repository integration tests; test negative and explicit-failure paths.
5. **Phase 5:** Provider contract tests and sandbox tests for approval,
   required-check enforcement, publishing, and recovery. No production
   credentials in tests.
6. **Phase 6:** Full CI, approved platform matrix, performance targets, and
   security regression tests.

## Definition of Done

A task is Done only when:

- Its linked requirements and acceptance criteria are satisfied, or its
  engineering activity is explicitly reviewed and accepted.
- Dependencies and applicable OPEN decisions are resolved.
- Focused Pytest tests pass; tests include negative/error cases where relevant.
- Ruff passes and public component boundaries match the architecture.
- Failures are explicit; secrets and repository content do not leak through
  logs/reports; approval gates cannot be bypassed.
- Documentation and traceability are updated when behavior or decisions
  change.
- CI is green for the task's supported environment.

## Release Readiness Criteria

### Analysis/report release

- Design status is APPROVED or all mandatory design-review issues are formally
  accepted by identified human reviewers.
- NFR-003 performance baseline and NFR-004 platform matrix are approved.
- IP-001 is resolved so the initial release clearly excludes or defines
  publication.
- Change baseline, configuration/rules, report contract, and acceptance
  outputs are finalized.
- IP-020 integration suite passes for supported local/remote scan scenarios.
- Pytest and Ruff pass in GitHub Actions; security regression tests pass.

### Publishing release (conditional)

- All analysis/report release criteria pass.
- Source of publishable changes and provider are approved.
- Reviewer identity/approval verification, required checks, branch policy,
  token permissions, and audit rules are approved.
- IP-021 and IP-022 prove fail-closed behavior before approval and reliable
  handling of partial/ambiguous remote outcomes.
- No publication capability is enabled while its approval or recovery policy
  remains OPEN.

## Plan Exit Condition

This document is a plan only. No source code or implementation work is
authorized by its creation.
