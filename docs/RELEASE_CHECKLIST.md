# Release checklist – 0.8.1

Status: **0.8.1 published; reporter feedback and Marketplace confirmation pending** (2026-12-22). [Previous 0.8.0 checklist](https://github.com/arator68/fritzbox-network-insight/blob/e2a1db7544f4a574c1f917c7b093e4ffc81b6a3e/docs/RELEASE_CHECKLIST.md).

## Scope

- Stable baseline: main `4b0d3a266fe4bfcc50a323f5c0ea7a08d3f40d41` (0.8.0).
- Issue #139: initial data collection raises ValueError when unpacking a three-part device registry identifier. The supplied traceback identifies the registry scan; it does not establish a credential failure.
- Handle unexpected identifier and connection shapes without guessing extra fields; preserve independent/shared registry evidence rules. Do not remove devices or attached host entities with malformed identifiers through automatic cleanup.
- No changes to topology, UI, authentication, polling, dependencies or entity identifiers.

## Validation and release gates

- [x] Reproduced the reported failure and five related edge cases against the stable baseline.
- [x] All 91 registry tests and 26 cleanup tests pass locally, including six new regression tests.
- [x] Candidate `cb3a7b0d4149ea2619a50f61d35bca05417b0907`: Validate 51130536932 and HACS Validation 51130536863 passed; PR Validate 51130580989 and HACS Validation 51130581266 passed. Candidate artifact 17578041293 references the exact head; archive bytes were not independently downloaded by the assistant.
- [x] Maintainer confirmed restart and on-disk manifest 0.8.1. Screenshots show working Network Map and Switch Monitor, 74 devices (68 online, 6 offline), 7 infrastructure components, 0 unassigned, router 1/1, repeaters/AP 3/3, switches 3/3, DNS responding (30.8 ms), AVM current, SNMP 3/4. Filtered integration log had no matches. Backup and exhaustive entity-ID comparison were not independently confirmed. Evidence recorded in PR #140.
- [x] PR #140 merged into main at `157a8eb2fe59052b8f3dc20037e226fea79bb266`; its tree is identical to the validated candidate. Main Validate 51132195151 and HACS Validation 51132195258 succeeded.
- [x] Manual Validate 51132608085 succeeded; stable tag and ZIP asset verified. Maintainer published regular release 0.8.1 on 2026-12-22 at 18:13:11 UTC; GitHub latest confirms the published release. Asset digest (GitHub-reported): `sha256:bfc47b239585fc80f0b36d664402441b92fabf49d01ff3fc6c761aa92a3c0879`.
- [x] Reporter notified via issue #139 comment 7962292442 and asked to retry after installing 0.8.1 and restarting HA. Issue remains open.
- [ ] Verify stable Marketplace discovery/installation and reporter confirmation.
- Back-merge retains the existing `0.9.0-dev.1` manifest and develop help links. Development validation pending.

The reporter's actual registry has not been independently reproduced in a live Home Assistant installation. Unit tests use synthetic records matching the observed error shape.
