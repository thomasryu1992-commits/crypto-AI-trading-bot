# Step190 v5 Release Package Profile + Runtime Artifact Pruning Manifest

## Purpose
Step190 separates package intent into developer, release, and audit profiles without deleting source package functionality.

## Package Profiles
- Developer profile included files: 912
- Developer profile excluded files: 248
- Release profile included files: 484
- Release profile excluded files: 676
- Audit profile included files: 912
- Audit profile excluded files: 248

## Release Profile Rules
- Include runtime code, configs, selected runners, README, env example, and requirements.
- Exclude tests, runtime logs, latest outputs, generated reports, validation JSON, and cache files.
- Keep canonical `src/crypto_ai_system/` and runtime compatibility wrappers needed by existing runners.

## Runtime Artifact Pruning
- Developer artifacts inventoried: 102
- Release artifacts marked for pruning: 102
- Audit artifacts preserved as evidence: 102

## Safety Boundary
- Step190 performs manifest generation only.
- No functional modules are removed.
- No runtime artifact is deleted from the source package.
- No live order, adapter call, Telegram send, or live strategy apply is performed.
