# Versioning Strategy & Migration Procedures

## Versioning Policy

Synthera uses **semantic versioning** (MAJOR.MINOR.PATCH).

| Bump | Trigger |
|------|---------|
| MAJOR | Architecture redesign, governance rule changes, schema modifications |
| MINOR | New scientific domain, new enterprise service, new capability |
| PATCH | Bug fixes, performance improvements, documentation updates |

**Current version: 2.0** (post Phase 8 scope completion)

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2026-07-10 | Core runtime, 7 evidence domains, enterprise foundation |
| 2.0 | 2026-07-11 | Phase 8 complete: translational evidence, knowledge registries, configurable scoring, data retention, post-market monitoring, SSO wizard, billing integration, admin console, self-service onboarding |

## Artifact Versioning

Every pipeline result includes a `pipeline_hash` (SHA-256). This enables:

- **Reproducibility** — Same input + same version = same hash
- **Auditability** — Every output is traceable to the exact code version that produced it
- **Drift detection** — If an upgrade changes behavior, pipeline hashes will differ

## Migration Procedures

### Upgrading from 1.0 to 2.0

No breaking changes. All 1.0 APIs are backward-compatible. New capabilities are additive:

1. Install new version: `pip install -e . --upgrade`
2. Run full test suite: `python -m pytest tests/ -q`
3. Verify 863 tests pass
4. Smoke test a known workflow

### Database Migration

SQLite database is forward-compatible. No migration scripts required for 1.0 → 2.0.

For future MAJOR versions with schema changes:
1. Backup database: `cp $SYNTHERA_DB_PATH /backup/pre-migration.db`
2. Run migration script: `python -m synthera.migrations.v3`
3. Verify: `python -m pytest tests/ -q`
4. Smoke test

### Tenant Data Migration

New capabilities (registries, scoring, retention) are tenant-scoped and initialize with defaults. Existing tenant data is unaffected.

### SSO Configuration Migration

SSO configurations are preserved across upgrades. The self-service wizard reads existing IdentityProviderConfig entries and surfaces them in the wizard.

## Rollback Procedure

If an upgrade introduces a regression:

1. Identify failing test: `python -m pytest tests/ -v --tb=long`
2. Revert to previous version: `git checkout v1.0`
3. Reinstall: `pip install -e .`
4. Verify: `python -m pytest tests/ -q`
5. Restore database from pre-upgrade backup if needed

## Deprecation Policy

- Features deprecated in MINOR version → removed in next MAJOR version
- Deprecation warnings logged for 1 full release cycle
- Migration path documented before removal
