# Release checklist – 0.8.1

Status: **Hotfix candidate prepared; practical confirmation and publication pending** (2026-12-22). [Previous 0.8.0 checklist](https://github.com/arator68/fritzbox-network-insight/blob/4b0d3a266fe4bfcc50a323f5c0ea7a08d3f40d41/docs/RELEASE_CHECKLIST.md).

## Scope

- Stable baseline: main `4b0d3a266fe4bfcc50a323f5c0ea7a08d3f40d41` (0.8.0).
- Issue #139: initial data collection raises ValueError when unpacking a three-part device registry identifier. The supplied traceback identifies the registry scan; it does not establish a credential failure.
- Handle unexpected identifier and connection shapes without guessing extra fields; preserve independent/shared registry evidence rules. Do not remove devices or attached host entities with malformed identifiers through automatic cleanup.
- No changes to topology, UI, authentication, polling, dependencies or entity identifiers.

## Validation and release gates

- [x] Reproduced the reported failure and five related edge cases against the stable baseline.
- [x] All 91 registry tests and 26 cleanup tests pass locally, including six new regression tests.
- [ ] Validate and HACS Validation pass on the exact candidate; inspect candidate artifact.
- [ ] Install candidate with a backup, restart, verify integration setup, existing devices and logs; record practical result and approval for main merge.
- [ ] Merge into main; confirm main checks and unchanged tested package.
- [ ] Manually dispatch Validate on main with stable_version = 0.8.1; verify draft/tag/asset and review before publication.
- [ ] Confirm latest regular release and stable Marketplace update. Ask reporter to verify setup after updating and restarting; leave issue open pending feedback.
- [ ] Back-merge stable history into develop, retaining its development version.

The reporter's actual registry has not been independently reproduced in a live Home Assistant installation. Unit tests use synthetic records matching the observed error shape.
