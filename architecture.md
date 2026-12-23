# Automated Documentation Sync — Architecture

**Basis:** [requirements.md](./requirements.md) and the approved architecture
proposal.
**Status:** High-level design; no production code is included.

## 1. Architecture Overview

ADS is designed as a manually invoked Python application with six
independently testable components. Repository analysis produces change
information, documentation mappings, actionable recommendations, validation
results, and a report file.

Git operations and remote pull-request operations are isolated behind
adapters. This keeps the analysis components independent of the selected Git
implementation and hosting provider.

The recommendation/report flow does not generate documentation drafts. The
requirements also call for a draft pull request and post-approval push/merge,
but do not define where publishable documentation changes originate. The
publishing integration is therefore conditional on resolving that open
requirement; this design does not invent or generate changes.

### High-level architecture diagram

```mermaid
flowchart LR
    Developer --> Entry[Manual application entry point]
    Yaml[YAML configuration] --> Config[Configuration loader]
    Entry --> Orchestrator[Run orchestrator]
    Config --> Orchestrator

    Orchestrator --> Scanner[1. Repository Scanner]
    Scanner <--> GitAdapter[Git adapter]
    GitAdapter <--> Repo[(Local or remote Git repository)]
    Scanner --> Snapshot[Repository snapshot]

    Snapshot --> Detector[2. Change Detection Engine]
    Detector --> Changed[Changed Python paths]
    Changed --> Mapper[3. Documentation Mapper]
    Snapshot --> Mapper
    Config --> Mapper
    Mapper --> Associations[Mappings, unmapped files, conflicts]

    Changed --> Sync[4. Documentation Sync Engine]
    Associations --> Sync
    Config --> Sync
    Sync --> Plan[Actionable recommendations]
    Plan --> Validator[5. Documentation Validator]
    Config --> Validator
    Validator --> Result[Validated run result]
    Result --> Reporter[6. Report Generator]
    Reporter --> Report[(Configured report file)]

    Result -. conditional on defined change set .-> Provider[Hosting provider adapter]
    Reviewer[Authorized human reviewer] --> Provider
    Provider --> PR[Draft PR and gated push / merge]
```

## 2. Architecture Principles

- **Traceable outputs:** Keep changed source paths, mapping provenance,
  recommendations, and validation findings associated throughout the run.
- **Separation of concerns:** Keep repository access, Git operations, mapping,
  recommendation logic, validation, reporting, and hosting operations in
  distinct components.
- **Explicit uncertainty:** Baseline semantics, supported providers, mapping
  conventions, report options, and other OPEN items remain configurable or
  unresolved until decided; do not silently select defaults.
- **Human approval gate:** Do not push to the target branch or merge before
  authorized reviewer approval. Draft PR preparation before approval is
  permitted by the requirements.
- **No generated documentation:** Produce actionable recommendations; do not
  create documentation text or drafts.
- **Local processing:** Do not send repository content to external AI
  services.
- **Explicit failures:** A failed operation must be distinguishable from a
  successful run.
- **Testable boundaries:** Use interfaces around Git and hosting operations so
  component tests can use controlled fakes and integration tests can use
  temporary repositories.

## 3. Technology Stack

| Technology | Architectural use |
|---|---|
| Python 3.12+ | Application runtime and component implementation |
| Git | Repository metadata, revision comparison, and Git operations |
| PyYAML | Parsing repository configuration |
| Pytest | Unit and integration testing |
| GitHub Actions | CI execution for tests and lint checks |
| Ruff | Linting and formatting checks, as specified by project requirements |

**Implementation choices still OPEN:** FR-014 permits either the Git CLI or a
Python Git library. A hosting-provider adapter is required for draft PR,
approval, push, and merge operations, but supported providers are not yet
specified. GitHub Actions is a CI choice and does not decide which repository
hosting providers ADS supports.

When invoking the Git CLI, use argument arrays rather than shell command
strings, validate remote URL schemes and revision/ref inputs, use argument
separators where supported, and do not pass credentials in command arguments.

## 4. Component Architecture

The manual entry point and run orchestrator coordinate the six requested
components. Supporting infrastructure consists of a YAML configuration
loader, a Git adapter, and—when publication is defined—a hosting-provider
adapter. These are adapters/support functions, not additional user-facing
product capabilities.

The analysis path is:

1. Load and validate configuration.
2. Scan the selected local or remote repository.
3. Detect changed Python files against the agreed baseline.
4. Map changed files to documentation and identify unmapped files/conflicts.
5. Apply configured outdatedness rules and produce recommendations.
6. Validate recommendations and generate a report.

The PR path is conditional: it requires a defined publishable change set,
hosting-provider support, and approval verification.

## 5. Component Responsibilities

### 5.1 Repository Scanner

- **Responsibility:** Accept a local Git repository path or remote Git URL,
  verify access, and provide repository contents and revision metadata to the
  run.
- **Input:** Repository path/URL, run options, and configured Git credentials
  or a supplied token for private remotes.
- **Processing:** Validate the repository and obtain the repository state
  needed by the scan through the Git adapter.
- **Output:** Repository snapshot/handle and revision metadata, or an explicit
  repository/access failure.
- **Dependencies:** Git adapter; Git CLI or Python Git library (OPEN);
  authentication support for private remote repositories.
- **Error handling:** Distinguish invalid path/URL, non-repository input,
  access/authentication failure, network failure, and Git operation failure.
  Do not continue as if a repository was successfully scanned.
- **Requirement mapping:** FR-001, FR-002, FR-003.

### 5.2 Change Detection Engine

- **Responsibility:** Identify modified Python source files relative to the
  agreed last-commit baseline.
- **Input:** Repository snapshot and baseline/revision metadata.
- **Processing:** Compare Git revisions and select changed Python source
  paths. The exact baseline interpretation, including uncommitted changes, is
  OPEN.
- **Output:** Changed Python paths and associated revision/change metadata, or
  an explicit baseline/diff failure.
- **Dependencies:** Repository Scanner and Git adapter.
- **Error handling:** Report missing or ambiguous baseline and Git diff errors;
  do not silently substitute another comparison range.
- **Requirement mapping:** FR-004.

### 5.3 Documentation Mapper

- **Responsibility:** Associate changed source paths with documentation and
  report missing mappings and mapping conflicts.
- **Input:** Changed Python paths, repository snapshot, explicit mappings, and
  convention-based mapping configuration.
- **Processing:** Apply explicit mappings and configured inference. Report
  disagreement between the two without silently selecting one. Under the
  agreed missing-documentation rule, flag a source file with no mapping; do
  not treat a nonexistent mapped target as “no mapping.”
- **Output:** Source-to-documentation associations, unmapped source paths, and
  mapping conflicts.
- **Dependencies:** PyYAML configuration loader; repository snapshot; Change
  Detection Engine; mapping schema and inference conventions (OPEN).
- **Error handling:** Report malformed configuration and invalid mapping
  entries. Preserve conflicts as findings; do not resolve them silently.
- **Requirement mapping:** FR-005, FR-006, FR-007.

### 5.4 Documentation Sync Engine

- **Responsibility:** Apply configured outdatedness rules and create
  actionable documentation-update recommendations.
- **Input:** Changed source paths, mapper results, and repository
  outdatedness/rules configuration.
- **Processing:** Evaluate configured rules and associate each recommendation
  with the relevant changed source and mapping. Do not generate documentation
  drafts. Return a structured sync plan; do not invoke Git-hosting operations.
- **Output:** Recommendations, potential-outdatedness findings, and a
  structured sync plan.
- **Dependencies:** Documentation Mapper and configuration loader.
- **Error handling:** Report invalid or unavailable rules explicitly.
  Conflicts remain visible in the sync plan.
- **Requirement mapping:** FR-008, FR-009.

### 5.5 Documentation Validator

- **Responsibility:** Validate affected documentation and its Markdown
  references. It does not modify or publish documentation.
- **Input:** Sync plan, repository root, and required Markdown headings keyed
  by documentation path.
- **Processing:** Check file existence and non-empty content; verify configured
  required headings, local Markdown file and heading references, unresolved
  placeholders, and potential secret patterns. Findings identify the document,
  source paths, rule, severity, and line when applicable. Secret values are
  never included in findings.
- **Output:** Structured per-document and aggregate results with pass status
  and validation findings.
- **Dependencies:** Documentation Sync Engine, repository filesystem, and
  caller-supplied heading policy.
- **Error handling:** Distinguish failed checks, validator execution errors,
  and invalid configuration; do not report a successful validation if a
  required check failed or could not run.
- **Requirement mapping:** FR-010.

### 5.6 Report Generator

- **Responsibility:** Write a Markdown synchronization report.
- **Input:** Repository details, change set, mapping result, sync plan,
  validation report, run errors, approval status, and output path.
- **Processing:** Render repository details, added/modified/deleted sources,
  affected and missing documentation, recommendations, validation findings,
  errors, and human approval status. Redact credential-like values and
  credential-bearing URL components before writing.
- **Output:** Report path and write status, or an explicit report-generation
  failure.
- **Dependencies:** Run results and filesystem access.
- **Error handling:** Surface serialization, permission, and I/O errors. Do
  not change a failed scan into a successful result if report creation fails.
- **Requirement mapping:** FR-011.

### Supporting infrastructure

- **Run orchestrator (`application.py`):** Provides the CLI entry point and
  runs scanner → change detector → mapper → sync engine → validator → report
  generator. A failed stage prevents dependent stages from running; partial
  results and explicit errors remain reportable. The implementation does not
  invoke publishing operations.
- **Configuration loader:** Parses YAML with PyYAML and validates its
  structure and meaning before component use. Exact schema and defaults are
  OPEN.
- **Git adapter:** Encapsulates repository validation, metadata, and diff
  operations. Implementation choice is OPEN under FR-014.
- **Hosting-provider adapter:** Encapsulates draft PR, approval, push, and
  merge operations. It is called by the Run Orchestrator only after provider,
  approval, and change-set decisions are resolved; it is not called directly
  by the Documentation Sync Engine.

## 6. Data Flow

### Data flow diagram

```mermaid
flowchart TD
    User[Developer: manual run and repository input] --> Orchestrator
    Yaml[YAML configuration] --> Config[Parse and validate configuration]
    Config --> Orchestrator
    Orchestrator --> Scanner[Repository Scanner]
    Scanner <--> Git[Git adapter]
    Git <--> Repository[(Local or remote Git repository)]
    Scanner --> Snapshot[Repository snapshot and revisions]

    Snapshot --> Detector[Change Detection Engine]
    Detector --> Changed[Changed Python paths]
    Snapshot --> Mapper[Documentation Mapper]
    Changed --> Mapper
    Config --> Mapper
    Mapper --> MappingResult[Mappings, unmapped files, conflicts]

    Changed --> Sync[Documentation Sync Engine]
    MappingResult --> Sync
    Config --> Sync
    Sync --> Recommendations[Actionable recommendations]
    Recommendations --> Validator[Documentation Validator]
    Config --> Validator
    Validator --> RunResult[Run result and validation findings]
    RunResult --> Reporter[Report Generator]
    Reporter --> Report[(Configured report file)]

    RunResult -. change-set source must be defined .-> Gate[Approval-gated PR flow]
    Reviewer[Authorized reviewer] --> Gate
    Gate --> Provider[Hosting-provider adapter]
    Provider --> RemotePR[(Draft PR / remote repository)]
```

The normal data flow does not create documentation edits. The conditional PR
flow must not be enabled end to end until the source of publishable changes is
defined.

## 7. Component Interaction

The orchestrator calls components in order and collects explicit results. The
Git and hosting adapters isolate external operations.

### Component interaction diagram

```mermaid
sequenceDiagram
    actor Developer
    participant App as Manual entry / Orchestrator
    participant Scan as Repository Scanner
    participant Git as Git adapter
    participant Detect as Change Detection Engine
    participant Map as Documentation Mapper
    participant Sync as Documentation Sync Engine
    participant Validate as Documentation Validator
    participant Report as Report Generator

    Developer->>App: Start scan with repository input
    App->>Scan: Open repository
    Scan->>Git: Validate/access repository
    Git-->>Scan: Repository state and revision metadata
    Scan-->>App: Repository snapshot
    App->>Detect: Snapshot and agreed baseline
    Detect-->>App: Changed Python paths
    App->>Map: Changed paths, snapshot, YAML mappings
    Map-->>App: Associations, missing mappings, conflicts
    App->>Sync: Changes, mapping results, rules
    Sync-->>App: Actionable recommendations
    App->>Validate: Recommendations and validation settings
    Validate-->>App: Validation outcomes
    App->>Report: Complete run result and report settings
    Report-->>App: Report location or report error
    App-->>Developer: Run status and report location
```

PR/approval calls are intentionally not detailed as a provider-specific
sequence because hosting provider, approval verification, and publishable
change set are OPEN.

## 8. Error Handling

- Use explicit component results or typed errors for configuration, repository
  access, Git/baseline, mapping, outdatedness rules, validation, report I/O,
  and hosting-provider failures.
- The orchestrator must distinguish failed runs from successful runs, as
  required by NFR-005.
- Do not silently substitute a baseline, discard a mapping conflict, or
  convert an error into a successful default result.
- Preserve validation findings and mapping conflicts in the run result.
  Whether either blocks a draft PR or publication is OPEN.
- Report-generation failure must be surfaced separately where possible and
  must not mask the scan's actual outcome.
- Remote push/merge partial failures must be represented accurately. Retry,
  rollback, timeout, and recovery policies are OPEN and must be specified
  before automated publication is enabled.
- Do not retry a push or merge when the remote outcome is ambiguous. Reconcile
  remote state first using the provider adapter; if the outcome cannot be
  verified, stop publication and report the partial state.

## 9. Security Design

- **Repository content:** Process repository content locally; do not transmit
  it to external AI services (NFR-001).
- **Authentication:** Support configured Git credentials and user-supplied
  tokens for private remote repositories (FR-003). Token storage, minimum
  permissions, and retention are OPEN.
- **Credential protection:** Separate read-only scan credentials from
  publication credentials where the provider allows it, and grant each only
  the permissions required for its operation. Do not expose credentials in
  URLs, process arguments, report output, operational logs, or exception
  messages. Apply shared redaction before serialization. Token storage,
  minimum permissions, and retention policy remain OPEN and must be resolved
  before publication is enabled.
- **Untrusted repository input:** Treat repository paths, content, and YAML
  as untrusted. Validate inputs and avoid executing repository-controlled
  code, hooks, filters, or configuration commands during scanning.
- **Configuration:** Parse repository YAML with PyYAML's safe loader and a
  strict schema/allowlist. Treat configuration as declarative data only:
  reject custom tags, executable expressions, shell commands, dynamic
  imports, plugins, and arbitrary callbacks. Do not evaluate repository
  configuration as Python or shell code.
- **Approval gate:** Do not push changes to the target branch or merge before
  provider-verified approval from an authorized reviewer (FR-013). Bind
  approval to the exact pull-request revision and re-check approval,
  configured branch protections, and required checks immediately before
  publication. If the provider cannot verify approval or required policy
  state, fail closed. Reviewer identity, provider support, and branch-policy
  defaults remain OPEN; automated publication must remain disabled until
  those decisions are resolved.
- **Provider boundary:** Keep permissions and remote mutations inside the
  provider adapter so the analysis path cannot bypass the approval gate.
- **CI boundary:** Configure GitHub Actions with least-privilege workflow
  permissions, protect secrets from untrusted pull-request contexts, and pin
  third-party actions to immutable revisions.

## 10. Logging

- Use structured application logs with a per-run identifier, component/stage,
  duration, outcome, and sanitized repository identity.
- Apply shared secret redaction before any log or report serialization. Log
  failure categories and useful counts; do not log tokens, credential
  strings, credential-bearing URLs, or source contents.
- Keep operational logs separate from the user-facing report. The initial
  manually invoked application can write logs to stderr; CI diagnostics are
  available through GitHub Actions.
- Use an allowlist for report fields and configured detail levels; do not
  allow report settings to bypass credential redaction.
- Do not add a telemetry service or external monitoring dependency; none is
  specified in the requirements.
- Audit-event content and retention for approvals, pushes, and merges remain
  OPEN.

## 11. Configuration Management

- Use YAML for repository-level configuration and PyYAML's safe loader for
  parsing.
- Validate YAML structure and supported values against a strict schema and
  allowlist before starting dependent processing. Invalid or unknown
  executable-like configuration must be rejected explicitly.
- Permit configuration to select only built-in, non-executable rule/check
  identifiers. Do not load plugins, import modules, evaluate expressions, or
  execute commands specified by repository configuration.
- Configuration must support the approved configurable areas: outdatedness
  rules, recommendation-validation checks, report format/detail, and
  repository-protection enforcement.
- Explicit mappings and convention-based mapping rules are configuration
  inputs; precedence is not inferred when results conflict—the conflict is
  reported.
- Do not define a YAML schema, file location, defaults, report formats, or
  mapping conventions here; those remain OPEN in requirements.md.
- Token-storage behavior is configurable per SEC-003, but the mechanism and
  safe defaults remain OPEN. Do not treat repository YAML as a place to store
  secrets without an approved security decision.

## 12. Deployment Architecture

- **Application runtime:** A developer manually invokes the Python
  application to scan a local checkout or remote Git URL. A CLI is the
  proposed entry point; the user-facing interface has not been separately
  approved.
- **CI:** GitHub Actions runs automated tests and lint checks. CI is not the
  application's production hosting or a scan trigger; the approved scan
  trigger is manual.
- **Remote operations:** Draft PR creation and post-approval push/merge use a
  provider adapter. Hosting providers and deployment credentials are OPEN.
- **Runtime services:** No always-on service, database, queue, or cloud
  deployment is required by the approved requirements.
- **Platform support:** Supported operating systems remain OPEN under
  NFR-004.

## 13. Scalability

- Begin with a single-process, per-run design consistent with manual
  invocation; no throughput target is approved.
- Process Git change metadata and repository paths incrementally where
  practical, and avoid loading unrelated file contents.
- Keep ordering deterministic. Add bounded parallel work only if measurement
  shows it is needed and the result semantics remain deterministic.
- Do not add persistent caching before repository-size and invalidation
  requirements are known.
- Remote retrieval cost depends on repository size and the resolved baseline;
  do not select shallow-fetch behavior until baseline semantics are agreed.
- Establish and document representative repository-size and scan-time
  baselines before implementation, as required by NFR-003. Do not make
  performance commitments until those targets are agreed.

## 14. Requirement-to-Component Traceability

### Functional requirements

| Requirement | Primary component | Supporting component(s) |
|---|---|---|
| FR-001 — Manual execution | Manual entry / Orchestrator | Repository Scanner |
| FR-002 — Repository input | Repository Scanner | Git adapter |
| FR-003 — Authentication | Repository Scanner | Git adapter, configuration loader |
| FR-004 — Change detection | Change Detection Engine | Repository Scanner, Git adapter |
| FR-005 — Documentation mapping | Documentation Mapper | Configuration loader |
| FR-006 — Mapping conflicts | Documentation Mapper | Report Generator |
| FR-007 — Missing documentation | Documentation Mapper | Report Generator |
| FR-008 — Outdatedness assessment | Documentation Sync Engine | Configuration loader |
| FR-009 — Actionable recommendations | Documentation Sync Engine | Documentation Mapper |
| FR-010 — Recommendation validation | Documentation Validator | Documentation Sync Engine |
| FR-011 — Report generation | Report Generator | Configuration loader |
| FR-012 — Draft pull request | Run Orchestrator | Hosting-provider adapter |
| FR-013 — Approval-gated publication | Run Orchestrator | Hosting-provider adapter |
| FR-014 — Git implementation choice | Git adapter | Repository Scanner, Change Detection Engine |

FR-012 and FR-013 are architecturally represented but cannot be completed
end-to-end until the publishable change-set source and provider/approval
decisions are resolved.

### Non-functional requirements

| Requirement | Architectural support |
|---|---|
| NFR-001 — No external AI processing | Local analysis flow; no AI service integration |
| NFR-002 — Configurability | YAML configuration loader and component rule/config inputs |
| NFR-003 — Performance baseline | Agree and document repository-size/scan-time baselines before implementation; do not make unsupported capacity claims |
| NFR-004 — Platform support | Runtime/platform commitment deferred until matrix is agreed |
| NFR-005 — Explicit failures | Component errors/results propagated by the orchestrator and reported |
