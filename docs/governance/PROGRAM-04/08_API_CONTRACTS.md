# API CONTRACTS

## 1. Workflow API

### Create Workflow

`POST /v1/workflows`

Input:

- tenant_id
- project_id
- hypothesis
- policy_profile
- budget_limit

Output:

- workflow_id
- initial_state
- accepted_at

### Get Workflow

`GET /v1/workflows/{workflow_id}`

### Resume Workflow

`POST /v1/workflows/{workflow_id}/resume`

### Hold Workflow

`POST /v1/workflows/{workflow_id}/hold`

### Terminate Workflow

`POST /v1/workflows/{workflow_id}/terminate`

## 2. Candidate API

- `GET /v1/candidates`
- `GET /v1/candidates/{candidate_id}`
- `POST /v1/candidates/{candidate_id}/review`
- `POST /v1/candidates/{candidate_id}/decision`

## 3. Artifact API

- `POST /v1/artifacts`
- `GET /v1/artifacts/{artifact_id}`
- `GET /v1/artifacts/{artifact_id}/versions`
- `GET /v1/workflows/{workflow_id}/artifacts`

## 4. Evidence API

- `POST /v1/evidence`
- `GET /v1/evidence/{evidence_id}`
- `GET /v1/candidates/{candidate_id}/evidence`

## 5. Human Review API

- `GET /v1/reviews/pending`
- `POST /v1/reviews/{review_id}/approve`
- `POST /v1/reviews/{review_id}/revise`
- `POST /v1/reviews/{review_id}/hold`
- `POST /v1/reviews/{review_id}/kill`

## 6. Registry API

- `GET /v1/registries/discoveries`
- `GET /v1/registries/failures`
- `GET /v1/registries/negative-evidence`
- `GET /v1/registries/mechanisms`
- `GET /v1/registries/repurposing`

## 7. API Rules

- All requests are tenant-scoped.
- All write operations require idempotency keys.
- All responses include trace IDs.
- All scientific objects are versioned.
- Authorization is role-based.
- Raw engine outputs are not exposed as final conclusions.
