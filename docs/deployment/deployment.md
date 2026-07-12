# Deployment Guide

## Deployment Models

### 1. Local Development (pip install)

For development, testing, and single-user evaluation.

```bash
pip install -e .
python -m pytest tests/ -q
```

### 2. Docker Compose (recommended for pilots)

```yaml
# docker-compose.yml
version: "3.8"
services:
  synthera:
    build: .
    ports:
      - "8000:8000"
    environment:
      - SYNTHERA_ENV=production
      - SYNTHERA_DB_PATH=/data/synthera.db
      - STRIPE_API_KEY=${STRIPE_API_KEY}
    volumes:
      - synthera_data:/data
    healthcheck:
      test: ["CMD", "python", "-c", "from synthera.workflow import build_workflow; build_workflow()"]
      interval: 30s
      timeout: 10s
      retries: 3

volumes:
  synthera_data:
```

```bash
docker compose up -d
docker compose ps  # Verify running
```

### 3. Cloud VM Deployment

1. Provision Ubuntu 22.04 VM (4 GB RAM minimum)
2. Install Python 3.11+
3. Clone repository
4. Run `pip install -e .`
5. Configure environment variables
6. Start the application

## Environment Variables

| Variable | Required | Default | Description |
|----------|:---:|---------|-------------|
| `SYNTHERA_ENV` | No | `development` | `development`, `staging`, `production` |
| `SYNTHERA_DB_PATH` | No | `./data/synthera.db` | SQLite database path |
| `STRIPE_API_KEY` | Yes* | — | Stripe secret key (production only) |
| `STRIPE_WEBHOOK_SECRET` | Yes* | — | Stripe webhook signing secret |
| `SYNTHERA_LOG_LEVEL` | No | `INFO` | Logging level |
| `SYNTHERA_MAX_WORKFLOWS` | No | `1000` | Max concurrent workflows |

\* Required for billing functionality in production.

## Health Checks

```bash
# Verify platform is operational
python -c "
from synthera.workflow import build_workflow, create_checkpointer
from langgraph.checkpoint.memory import MemorySaver
wf = build_workflow()
app = wf.compile(checkpointer=MemorySaver())
print('Platform operational')
"

# Run smoke test workflow
python -c "
from synthera.workflow import build_workflow, create_checkpointer
from langgraph.checkpoint.memory import MemorySaver
wf = build_workflow()
app = wf.compile(checkpointer=MemorySaver())
result = app.invoke({
    'scientific_state': {
        'normalized_entities': {'drug_name': 'aspirin', 'disease_name': 'colorectal cancer', 'drug_id': 'DB00945', 'disease_id': 'DOID:9256'},
        'literature_evidence': [], 'traditional_evidence': [], 'rwe_evidence': [],
        'serendipity_signals': [], 'candidate_pool': [], 'graph_predictions': [],
        'mechanism_dossiers': [], 'molecular_safety_profiles': [],
        'translational_assessments': [], 'negative_evidence': [], 'contradictions': [],
        'rankings': [], 'reports': [], 'input_context': {},
    },
    'control_state': {'workflow_id': 'SMOKE-001'},
    'audit_state': {}, 'portfolio_state': {},
    'registry_state': {'repurposing_entries': []},
}, {'configurable': {'thread_id': 'smoke-1'}})
sci = result['scientific_state']
assert len(sci.rankings) >= 1, 'Smoke test failed: no rankings'
assert len(sci.reports) >= 2, 'Smoke test failed: no reports'
print('Smoke test passed')
"

## Backup & Recovery

1. **Database:** SQLite file at `SYNTHERA_DB_PATH`
2. **Backup command:** `cp $SYNTHERA_DB_PATH /backup/synthera-$(date +%Y%m%d).db`
3. **Recovery:** Restore backup file, restart application
4. **Audit logs:** Stored in database — included in backup
5. **RPO:** Daily backups recommended
6. **RTO:** < 5 minutes (restore + restart)

## Monitoring

Key metrics to monitor:

- Workflow completion rate (target: > 95%)
- Workflow execution time (target: < 60 seconds for standard pipeline)
- API error rate (target: < 1%)
- Queue depth (target: < 10 items)
- Storage growth (target: < 1 GB/day)

## Security

- All secrets via environment variables (never in code)
- API keys hashed with SHA-256 (never stored in plaintext)
- Tenant data isolated at application layer (verified by test suite)
- RBAC enforced at every service entry point
- Audit trail append-only (no delete API)
