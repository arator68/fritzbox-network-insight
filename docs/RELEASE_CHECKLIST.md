# Release checklist – 0.4.0

Status: release candidate preparation on 2026-12-06. Stable 0.3.0 remains published; no 0.4.0 stable release or main merge has been approved yet. [Previous 0.3.0 checklist](https://github.com/arator68/fritzbox-network-insight/blob/95f31faa5bf730e099139709787ee3d320166d53/docs/RELEASE_CHECKLIST.md).

## Frozen baseline

- Release branch `release/0.4.0` from develop merge commit `351c7969071c2f13e2f6fbe7c1a7026812811419` (PR #100).
- Main is an ancestor of the frozen develop baseline (113 commits ahead, zero behind).
- Preparation is limited to version, contextual help URLs and documentation. No runtime feature changes, dependency updates or new feature work during candidate testing.

## Development evidence

- [x] PR #100 includes central SNMP scheduling, switch reachability evidence (#98), resolved health-history clearing (#99), and touch-accessible/compact port details (#101).
- [x] All four checks on combined candidate `8aa2135f` and documentation commit `86b11bf4` successful; develop push Validate and HACS successful.
- [x] Overnight scheduler observation: 10 h 02 min, 3431/3431 started groups successful, 19 expired, 1 discarded, no pending/overdue/stalled worker, average occupancy 15.35%, maximum completed-cycle busy time 24.99 s. Nightly FRITZ!Box restart confirmed; relationship to expiry/discard not established.
- [x] Per-kind diagnostics practically verified: 202/202 successful after 34 min 51 s, two live_port expirations unchanged since initial snapshot, consistent totals, no additional missed RMON ticks after the initial one. Maximum RMON History wait 70.09 s; no RMON expirations.
- [x] Health history showed three resolved WLAN warnings and no switch-offline/FDB/SNMP warning in the displayed history. Clear-history action separately verified.
- [x] Desktop and tablet compact port grid and visible device details confirmed by maintainer.
- [x] Combined candidate startup confirmed; 25/25 successful, no expired/failed/timeout/discarded. Subsequent reported startup snapshot also 25/25 successful; one missed RMON tick after startup remains documented.
- [ ] Dedicated real integration reload and injected fault tests not performed. Automated regressions and full HA restarts do not constitute those practical tests.
- [ ] Separate clean installation, exhaustive existing entity-ID comparison and dedicated final stable-candidate 24-hour observation not documented. Record maintainer acceptance of any limitations; do not mark unperformed tests as passed.
- Known upstream PySNMP AES-CFB deprecation warning observed with 0.3.0 remains a separate dependency issue; no dependency update or suppression in this release.

## Candidate gates before merging to main

- [ ] Review candidate diff against frozen develop; only version/help URL/documentation changes.
- [ ] Exact final release candidate Validate (compilation, JS, regression tests, Hassfest) and independent HACS validation pass.
- [ ] Stable candidate artifact built/uploaded; inspect inner integration ZIP and manifest version 0.4.0.
- [ ] Confirm backup and rollback readiness; install the exact stable candidate manually without deleting existing integration entry, devices or entities.
- [ ] Restart and check Network Center/map, switch monitoring, RMON/Recorder history, health/history persistence, scheduler diagnostics, and filtered integration logs.
- [ ] Confirm documentation links and record outstanding practical limitations.
- [ ] Explicit maintainer approval before merging to main.

## Stable publication

1. Merge the reviewed release branch into main; do not rewrite history.
2. Confirm successful Validate and HACS runs on the exact main commit.
3. On main manually run Validate with stable_version = 0.4.0. Review the unpublished draft, immutable tag and exact integration ZIP.
4. Publish as the regular latest release only after maintainer approval. Verify Marketplace discovery with pre-releases disabled and installation/restart.
5. Preserve rollback assets. Never move a published tag.
6. Back-merge stable changes into develop with the next development manifest base (0.5.0-dev.1) and development help URLs in the same ref update. Never feed a stable manifest to the develop pre-release workflow.

Catalog inclusion is separate and not claimed before acceptance.
