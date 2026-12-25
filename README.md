# Intelligent Continuous Compliance & Evidence Automation Platform

> **Current security status:** Authentication and application-level tenant
> scoping are implemented for the API, but this remains a development project,
> not a deployment-ready security product. See the limitations below before use.
> Several features in the roadmap below are plans, not implemented capabilities.

## Current backend assessment

- Implemented: FastAPI endpoints for controls, assets, evidence, evaluations,
  findings, drift, frameworks, mappings, remediation, audit records, analytics,
  jobs and a simulated demo. The rule engine determines compliance status.
- Partially implemented: evidence processing, structured rule matching, trends,
  audit events, remediation advice and framework mapping. LLM advice is optional;
  if unavailable or invalid, the response explicitly identifies deterministic
  fallback guidance. Semantic embedding models must already be available locally;
  no synthetic embedding is substituted when a model is unavailable. Unmatched
  evidence is marked `NEEDS_MAPPING`.
- Structured rule matching now considers matching subject categories and fact
  names. Existing `AUTO_MAPPED` semantic suggestions are not treated as approved
  control mappings for evaluation; a human-review workflow is still needed.
- Implemented in Phase 2: organization registration, Argon2 password hashes,
  short-lived JWT access tokens, rotating and revocable JWT refresh sessions,
  Admin/User permissions, scoped ORM access, assignment checks and Alembic migration.
- Missing: durable scheduling and locking, notifications, real
  report exports, complete risk scoring, RAG over verified versioned documents,
  and most requested AI analysis capabilities. Audit logs are not tamper-proof.
- The existing job runner is a simulation: it records a completed job but does
  not perform scheduled work. Remediation actions affect only the simulated
  environment. Neither feature is a production automation system.
- AI outputs are untrusted suggestions for human review. Redaction and prompt
  boundaries reduce exposure but do not guarantee detection of all secrets or
  prompt injection; raw evidence is not sent by the remediation assistant.

## Backend setup

Use Python 3.10 or later and install the existing pinned dependencies:

```powershell
cd "C:\Users\Win11\OneDrive\Desktop\code\Cyber Tracker"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Set JWT_SECRET_KEY in .env to a privately generated random value of at least 32 bytes.
# Back up existing databases first; see the migration section below.
alembic upgrade head
uvicorn app.main:app --reload
```

The API documentation is available at `http://127.0.0.1:8000/docs`. SQLite is
the example default; PostgreSQL requires a configured database and pgvector
extension installed by the database administrator before running migrations.
`OLLAMA_BASE_URL`, `OLLAMA_MODEL`, and `OLLAMA_TIMEOUT_SECONDS` configure the
optional local Ollama integration. No API key is required for that provider.
The model must be installed separately. If it is unavailable or returns invalid
JSON, remediation advice reports `source: deterministic_fallback`.
`CORS_ORIGINS` is a JSON array of allowed frontend origins. CORS is not a
substitute for authentication or network access controls.

Run tests with `python -m pytest -q`. Tests always use their own temporary SQLite
database, regardless of `DATABASE_URL`; they do not target the existing project
or test database. Application startup requires the database to be at the current
Alembic revision and does not automatically migrate or seed existing data.

## Authentication and permissions

`POST /api/v1/auth/register` accepts `email`, `password` (12–128 characters),
and `organization_name`. It creates a **new** organization and its initial
administrator; it does not let a caller join or become admin of an existing one.
It returns a short-lived access JWT and a rotating refresh JWT. Use the access
token as `Authorization: Bearer <access_token>`. `POST /auth/login` accepts
email and password. `POST /auth/refresh` accepts `refresh_token` and revokes
the old session; `POST /auth/logout` revokes the current session, including its
refresh token. `GET /auth/me` reports the verified membership. Do not log tokens.

Admins can create and list members with `/api/v1/organization/users`, change a
member's role or active status, and assign findings. A User can view controls,
frameworks and evidence in their organization, upload evidence, view assigned
findings and list/update remediation tasks for those findings. Admin-only routes
include evaluations, analytics, audit, drift and management operations. Read-only
shared reference control definitions are available at `/framework-definitions`;
each organization's control and framework records remain separate. Demo routes
require Admin and are unavailable unless `APP_ENV=development`.

**Limitations:** rate limiting is in-memory and per process, so it is not a
distributed deployment control; use a shared limiter and trusted reverse proxy
for a multi-worker deployment. Tenant scoping is enforced in application ORM
sessions, not PostgreSQL row-level security. Raw SQL and bulk writes are blocked
in those sessions; new code must continue using the scoped session. Audit logs
are not tamper-proof. Registration is open to creation of new organizations;
there is no email verification, password reset, invitation acceptance or MFA.
Unauthenticated failure events have no verified organization and are not exposed
through organization audit APIs; a database operator must inspect them separately.
User email is globally unique and login currently selects the first active
membership. Use TLS, appropriate secret management and independent security
review before any real deployment. These controls do not establish production
readiness.

## Migration and legacy data

`alembic upgrade head` is an explicit operation and was tested on a copy, not
applied to the existing project database. Stop all writers and create and verify
a SQLite backup (including recovery of any journal/WAL through SQLite's backup
mechanism) or a PostgreSQL backup before upgrading. Do not manually delete a
SQLite journal. For PostgreSQL, provision pgvector first. Test the backup and
migration on a separate copy before running the command against the intended DB.

Revision `0001_phase2` adds identity tables, tenant columns, assignments and
remediation status. Existing tenant-owned rows retain `organization_id = NULL`:
they are quarantined and unavailable through tenant APIs. No registrant is
assigned ownership of those records. To recover them, an operator must first
inventory and independently establish ownership of every related record,
review cross-record references and unique control codes, then use a separately
reviewed, audited migration after another backup. An automatic adoption tool is
not yet provided; do not bulk-assign unknown legacy records. Legacy SQLite
tables receive nullable indexed ownership columns without database-level
foreign-key constraints on those added columns; tenant session checks remain
the application boundary. Downgrade is intentionally blocked: restore a backup.

## Priority implementation plan

1. Review and harden tenant enforcement, legacy ownership recovery, authentication
   rate limits and audit retention for the intended deployment environment.
2. Add durable transactional processing, deduplication and scheduling, then
   complete risk assessment, alerts, reporting, and audit coverage.
3. Add trusted versioned framework document ingestion and grounded AI workflows,
   then address rate limits, pagination, API schemas, and deployment hardening.
4. Verify the full evidence-to-remediation flow and document any remaining gaps
   before connecting the frontend.

## Existing API inventory

Except for `/health`, all paths below have the `/api/v1` prefix. Interactive
schemas are available at `/docs`; all except health and registration/login/refresh
require an access token. The latter authentication endpoints are rate limited.

- `GET /health` and `GET /api/v1/health`.
- `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`;
  `GET /auth/me`.
- `GET, POST /organization/users`; `PATCH /organization/users/{user_id}/role`,
  `/organization/users/{user_id}/active` (Admin only).
- `GET /framework-definitions` (shared read-only reference definitions).
- `GET, POST /assets`; `GET, PUT, DELETE /assets/{asset_id}`.
- `GET, POST /frameworks`; `GET /frameworks/{framework_id}`,
  `/frameworks/{framework_id}/controls`, `/frameworks/{framework_id}/summary`.
- `GET, POST /controls`; `GET, PUT, DELETE /controls/{control_id}`.
- `GET, POST /evidence`; `GET /evidence/{evidence_id}`.
- `GET /evaluations`; `POST /evaluations/evidence/{evidence_id}`.
- `GET /findings`, `/findings/{finding_id}`; `PATCH /findings/{finding_id}/status`.
- `PATCH /findings/{finding_id}/assignee` (Admin only).
- `GET /drift`, `/mappings/evidence/{evidence_id}`, `/audit/logs`.
- `POST /remediation/findings/{finding_id}`, `/remediation/actions/{finding_id}`.
- `GET /remediation/tasks`; `PATCH /remediation/tasks/{task_id}` (assigned users).
- `GET /analytics/dashboard`, `/analytics/compliance-score`,
  `/analytics/control-summary`, `/analytics/finding-summary`,
  `/analytics/drift-summary`, `/analytics/compliance-trends`,
  `/analytics/finding-trends`.
- `GET, POST /jobs`, `/scheduler/jobs`; `GET /jobs/{job_id}`,
  `/scheduler/jobs/{job_id}`; `POST /jobs/{job_id}/run` (simulation only).
- `POST /demo/seed`, `/demo/collect-evidence`, `/demo/run-compliance-check`,
  `/demo/simulate-drift` (simulated data).

## Overview

The **Intelligent Continuous Compliance & Evidence Automation Platform** is a backend-focused cybersecurity compliance project designed to automate the collection of technical evidence, evaluate compliance controls continuously, detect configuration drift, generate findings, and maintain a complete audit history.

Traditional compliance processes often rely on spreadsheets, manually collected evidence, and periodic audits. This project explores a more automated approach where evidence is collected from connected systems and continuously evaluated against defined compliance controls.

The platform combines **Backend Engineering, Automation, AI/ML, Semantic Retrieval, and LLM-assisted analysis**.

---

## The Problem

Organizations often manage cybersecurity and IT compliance through:

- Spreadsheets
- Manual evidence collection
- Periodic compliance audits
- Disconnected systems
- Manual control mapping

This can result in:

- Outdated evidence
- Delayed detection of configuration changes
- Manual compliance checks
- Difficulty tracing why a control passed or failed
- Limited auditability
- Difficulty processing unstructured evidence

This project aims to address these problems through continuous evidence collection and automated compliance evaluation.

---

# Core Design Principle

The platform uses different evaluation mechanisms depending on the type of evidence.

### Structured and machine-verifiable evidence

Objective technical configurations are evaluated automatically using deterministic rules.

Example:

```text
Branch Protection = Disabled
Required = Enabled

Result → FAIL
```

### Unstructured or semantic evidence

AI/ML techniques are used to understand the meaning of evidence and identify relevant compliance controls.

Example:

```text
Evidence Text
      ↓
Embeddings
      ↓
Vector Search
      ↓
Relevant Controls
      ↓
Confidence Score
      ↓
Human Review when required
```

The goal is to use AI where semantic understanding is valuable while maintaining traceability and reliability for objective technical checks.

---

# System Architecture

The platform is organized around four main engines.

## 1. Compliance Automation Engine

Responsible for:

- Collecting technical evidence
- Normalizing evidence
- Evaluating deterministic compliance rules
- Generating PASS or FAIL results
- Detecting compliance drift
- Creating findings
- Maintaining evaluation history

Example flow:

```text
GitHub Repository
        ↓
Evidence Collection
        ↓
Evidence Normalization
        ↓
Compliance Rule Engine
        ↓
PASS / FAIL / REVIEW
        ↓
Drift Detection
        ↓
Finding
        ↓
Audit History
```

---

## 2. Evidence Intelligence Engine

Responsible for understanding and mapping unstructured evidence to relevant compliance controls.

Pipeline:

```text
Evidence Text
      ↓
Text Processing
      ↓
Embeddings
      ↓
Vector Search
      ↓
Top-K Candidate Controls
      ↓
Optional Reranking
      ↓
Confidence Score
      ↓
Suggested Mapping
      ↓
Human Approval / Rejection
```

The system will evaluate retrieval quality using metrics such as:

- Precision@K
- Recall@K
- MRR
- Hit Rate@K

---

## 3. Compliance Knowledge Graph

The platform models relationships between:

- Frameworks
- Controls
- Assets
- Evidence
- Evaluations
- Findings
- Remediation actions

Example relationships:

```text
Framework
    ↓ HAS_CONTROL
Control
    ↓ REQUIRES
Evidence

Asset
    ↓ PRODUCES
Evidence

Evidence
    ↓ SUPPORTS
Control

Finding
    ↓ AFFECTS
Asset

Finding
    ↓ VIOLATES
Control
```

The initial implementation uses PostgreSQL relational tables to represent these relationships.

---

## 4. Compliance Assistant

The Compliance Assistant provides human-readable explanations using verified system data.

Example question:

> Why is `payments-api` currently non-compliant?

The backend retrieves:

- Asset information
- Latest evidence
- Failed control
- Rule evaluation
- Previous evaluation
- Current evaluation
- Related findings
- Relevant relationships

This verified context is then provided to an LLM to generate:

- Human-readable explanations
- Evidence summaries
- Remediation suggestions
- Related controls to inspect

The assistant does not modify historical evidence or evaluations.

---

# Key Features

## Authentication and Authorization

- JWT-based authentication
- Role-Based Access Control (RBAC)

Roles include:

- Admin
- Auditor
- Control Owner

---

## Compliance Framework Management

The platform supports:

- Compliance frameworks
- Controls
- Control requirements
- Rule definitions
- Rule versioning

The project focuses on a manageable subset of controls rather than attempting to implement an entire framework.

---

## Asset Management

Assets may include:

- GitHub repositories
- Applications
- Servers
- Databases
- User accounts

Each asset can have associated evidence, compliance evaluations, and findings.

---

## Automated Evidence Collection

Evidence collection runs asynchronously.

Example:

```text
Scheduler
    ↓
Background Job
    ↓
Connector
    ↓
Raw Evidence
    ↓
Normalization
    ↓
Database
```

The first real integration is designed around GitHub.

Potential evidence includes:

- Repository visibility
- Branch protection
- Repository configuration
- Security settings
- Collaborator permissions

---

## Continuous Compliance Evaluation

Controls are automatically re-evaluated when relevant evidence changes.

Example:

```text
Monday:
Branch Protection = Enabled
Result = PASS

Thursday:
Branch Protection = Disabled
Result = FAIL
```

The system identifies this transition as:

```text
PASS → FAIL
```

This is recorded as a compliance drift event.

---

## Findings

When a control fails, the system can create a finding containing:

- Affected asset
- Failed control
- Supporting evidence
- Severity
- Timestamp
- Status
- Recommended remediation

---

## Audit Trail

The platform maintains historical records of important events, including:

- Evidence collection
- Compliance evaluations
- Rule versions
- Previous and current results
- Compliance drift
- Finding creation
- Human review decisions

---

# Technology Stack

## Backend

- Python
- FastAPI

## Database

- PostgreSQL

## Authentication

- JWT
- Role-Based Access Control

## Background Processing

- Celery

## Queue and Cache

- Redis

## AI/ML

- Sentence Transformers
- Embeddings
- Semantic Retrieval

## Vector Search

- pgvector

## LLM Integration

The system is designed with a provider abstraction that can support different LLM providers, including:

- OpenAI
- Gemini
- Claude
- Local models

## Frontend

- React

## Testing

- pytest

## Containerization

- Docker

---

# Project Structure

The backend is organized into modules such as:

```text
app/
│
├── api/
│   └── v1/
│
├── models/
├── repositories/
├── services/
│
├── auth/
├── assets/
├── frameworks/
├── controls/
├── evidence/
├── evaluations/
├── findings/
├── audit/
├── jobs/
│
├── db/
└── core/

tests/
```

The project follows separation of responsibilities between:

```text
API Layer
    ↓
Service Layer
    ↓
Repository / Data Access Layer
    ↓
Database
```

---

# Development Roadmap

## Phase 1: Foundation

- Authentication
- JWT
- RBAC
- Database design
- Asset management
- Framework management
- Basic project structure

### Goal

Create a secure backend foundation for the platform.

---

## Phase 2: Compliance Automation Engine

- Evidence collection
- Connector architecture
- Rule engine
- Compliance evaluation
- Drift detection
- Findings
- Audit history

### Goal

Automatically collect technical evidence and generate compliance results.

---

## Phase 3: Evidence Intelligence and Knowledge Relationships

- Embeddings
- Vector search
- Evidence-to-control mapping
- Confidence scoring
- Human review
- Relationship modelling
- ML evaluation

### Goal

Automatically identify relevant compliance controls from unstructured evidence.

---

## Phase 4: Compliance Assistant

- Verified context retrieval
- LLM provider abstraction
- Grounded explanations
- Remediation suggestions

### Goal

Provide understandable explanations for compliance results.

---

## Phase 5: Dashboard, Testing and Documentation

- React dashboard
- Integration testing
- Security improvements
- Docker configuration
- Documentation
- Deployment

### Goal

Deliver a complete end-to-end demonstration of the platform.

---

# Example End-to-End Flow

Consider a GitHub repository called:

```text
payments-api
```

### Step 1: Evidence Collection

The GitHub connector collects repository configuration.

```text
Branch Protection = Disabled
```

### Step 2: Evidence Normalization

The external GitHub data is converted into a common internal evidence format.

### Step 3: Rule Evaluation

The compliance rule requires:

```text
Administrative repositories must have branch protection enabled.
```

The rule engine evaluates:

```text
Expected: Enabled
Observed: Disabled

Result: FAIL
```

### Step 4: Finding

A compliance finding is created.

### Step 5: Drift Detection

If the previous evaluation was:

```text
PASS
```

and the new evaluation is:

```text
FAIL
```

the system records:

```text
PASS → FAIL
```

as compliance drift.

### Step 6: AI-Assisted Explanation

The Compliance Assistant can explain:

- Why the control failed
- Which evidence caused the failure
- What changed
- Recommended remediation steps

---

# AI/ML Evaluation

The Evidence Intelligence Engine will be evaluated using a labelled dataset.

Each example contains:

```text
Evidence
    ↓
Correct Compliance Control(s)
```

The system will compare retrieval approaches and evaluate performance using:

- Precision@K
- Recall@K
- MRR
- Hit Rate@K

This ensures that the AI/ML component is measured using quantitative results rather than subjective demonstrations.

---

# Security Considerations

The platform is designed with attention to:

- JWT security
- Role-Based Access Control
- Secure connector credentials
- Secrets management
- Input validation
- API authorization
- Auditability
- Idempotency for background jobs
- Rate limiting
- Protection against duplicate processing
- Prompt injection considerations for AI components

Sensitive credentials and API keys should never be committed to the repository.

---

# Project Goals

This project is being developed as a backend-heavy portfolio project focused on learning and demonstrating:

- Backend architecture
- API development
- Database design
- Asynchronous processing
- Background workers
- Compliance automation
- Evidence normalization
- AI/ML semantic retrieval
- Vector databases
- LLM integration
- Auditability
- Testing
- Docker and deployment

The focus is on building a smaller number of features deeply and being able to explain the complete system architecture and implementation decisions.

---

# Current Status

**Under Active Development**

The project is being developed incrementally.

Current development focuses on building the backend foundation before implementing the complete compliance automation and AI/ML pipelines.

---

# Future Enhancements

Potential future enhancements include:

- Additional external connectors
- Advanced reranking
- More compliance frameworks
- GitHub webhook-based evidence collection
- Automated remediation workflows
- Advanced relationship visualization
- Additional AI models
- Cloud deployment
- Advanced monitoring and observability


## License

This project is licensed under the terms specified in the [LICENSE](LICENSE) file.
