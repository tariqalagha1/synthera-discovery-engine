# Configuration Reference

## Governance Limits

Configured in `src/synthera/state/governance_limits.py`. These limits are enforced by the PolicyEngine at runtime.

| Limit | Default | Description |
|-------|---------|-------------|
| Max retries per stage | 3 | After 3 failures, stage is escalated |
| Max workflow loops | 5 | Prevents infinite revision cycles |
| Max cost per workflow | Configurable | Dollar budget ceiling |
| Max stages per workflow | 15 | Full lifecycle from INTAKE to POST_MARKET |

## Tenant Tiers

| Tier | Workspaces | Users | Workflows/Month |
|------|:---:|:---:|:---:|
| TRIAL | 3 | 5 | 50 |
| ACADEMIC | 10 | 25 | 200 |
| PROFESSIONAL | 20 | 50 | 500 |
| ENTERPRISE | 100 | 500 | 5000 |

## Billing Plans

Configured in `src/synthera/enterprise/billing/billing_types.py`.

| Plan | Monthly Base | Included Units | Overage (cents/unit) |
|------|:---:|:---:|:---:|
| TRIAL | $0 | 500 | 0 |
| ACADEMIC | $2,500 | 5,000 | 5 |
| PROFESSIONAL | $5,000 | 10,000 | 8 |
| ENTERPRISE | $16,667 | 50,000 | 5 |
| PAY_AS_YOU_GO | $0 | 0 | 12 |

## Retention Policies

Per-tenant configurable via `DataRetentionService`. Default: INDEFINITE for evidence and audit logs, 7 years for workflows and artifacts.

See [Data Retention](../governance/data-retention.md) for compliance templates (FDA 21 CFR 11, EU GDPR, HIPAA).

## Scoring Policies

Per-tenant configurable via `ScoringPolicyService`. Six therapeutic area templates:
- **ONCOLOGY** — Weights mechanism (0.25) and omics (0.20) highest
- **NEUROSCIENCE** — Weights literature (0.20) and mechanism (0.20) highest
- **RARE_DISEASE** — Weights serendipity (0.20) and mechanism (0.20) highest
- **IMMUNOLOGY** — Balanced with mechanism emphasis (0.20)
- **INFECTIOUS_DISEASE** — Weights literature (0.20) and RWE (0.20) highest
- **BALANCED** — Uniform distribution across all domains

## SSO Providers

Self-service configuration via SSOWizardService. Supported IdPs:
- Okta (OIDC)
- Microsoft Entra ID / Azure AD (OIDC)
- Ping Identity (OIDC)
- Google Workspace (OIDC)
- OneLogin (OIDC)
- JumpCloud (OIDC)
- Custom (OIDC or SAML)

## RBAC Roles

| Role | Permissions |
|------|-------------|
| PLATFORM_ADMIN | Full platform access |
| TENANT_ADMIN | Create workflows, execute workflows, review hypotheses, approve publication, manage users |
| SCIENTIST | Execute workflows, review hypotheses |
| REVIEWER | Review hypotheses, annotate evidence |
| AUDITOR | Read-only access to audit logs |
| VIEWER | Read-only access to workspace |

## Data Retention Compliance Templates

| Template | Workflow Results | Evidence | Audit Logs | User Activity |
|----------|:---:|:---:|:---:|:---:|
| FDA 21 CFR 11 | 7 years | Indefinite | Indefinite | 7 years |
| EU GDPR | 7 years | 7 years | 7 years | 365 days |
| HIPAA | 7 years | Indefinite | Indefinite | 7 years |
