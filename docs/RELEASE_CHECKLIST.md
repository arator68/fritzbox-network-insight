# Release checklist – 0.4.0

Status: stable 0.4.0 published on 2026-12-06 after maintainer approval. Main release commit and tag: `e3b53915d49f3a22bd3096290300b1f64ebb3b2e`. Marketplace discovery and installed version 0.4.0 confirmed by screenshot. [Previous 0.3.0 checklist](https://github.com/arator68/fritzbox-network-insight/blob/95f31faa5bf730e099139709787ee3d320166d53/docs/RELEASE_CHECKLIST.md).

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

- [x] Candidate diff against frozen develop reviewed: only eight version/help URL/documentation files.
- [x] Exact final release candidate Validate (compilation, JS, regression tests, Hassfest) and independent HACS validation pass.
- [x] Stable candidate artifact built/uploaded; installed candidate reports version 0.4.0.
- [ ] Independent inspection of inner ZIP not documented.
- [x] Stable candidate manually installed; existing configured integration displayed 72 devices / 1120 entities.
- [ ] Backup and rollback readiness not explicitly confirmed.
- [x] Candidate restart, scheduler diagnostics, general card appearance and filtered integration log checked.
- [ ] Separate exhaustive checks of RMON/Recorder history, health-history persistence and all entity IDs not documented for the final candidate.
- [x] Manifest and contextual help URLs target main; practical limitations recorded. Exhaustive link review not documented.
- [x] Explicit maintainer approval before merging to main.

## Stable publication

1. Merge the reviewed release branch into main; do not rewrite history.
2. Confirm successful Validate and HACS runs on the exact main commit.
3. On main manually run Validate with stable_version = 0.4.0. Review the unpublished draft, immutable tag and exact integration ZIP.
4. Publish as the regular latest release only after maintainer approval. Verify Marketplace discovery with pre-releases disabled and installation/restart.
5. Preserve rollback assets. Never move a published tag.
6. Back-merge stable changes into develop with the next development manifest base (0.5.0-dev.1) and development help URLs in the same ref update. Never feed a stable manifest to the develop pre-release workflow.

Catalog inclusion is separate and not claimed before acceptance.

## Publication evidence

- Candidate `9d11c69b`: 758/758 regression tests, all four Validate/HACS checks passed; artifact 15980866618 built and uploaded. Installed candidate 0.4.0 reported 72 devices and 1120 entities. After restart 25/25 scheduler groups successful, no expired/failed/timeout/discarded/pending/overdue or stalled workers; one known missed RMON tick. Filtered log showed only the known upstream PySNMP AES-CFB deprecation warning. Cards confirmed by maintainer.
- PR #102 merged with explicit approval. Main Validate 47634417008 and HACS 47634417027 passed. Manual stable Validate 47634634710 passed; immutable tag and draft package created. Maintainer published release; Marketplace screenshot confirms stable badge 0.4.0, updated README and installed version 0.4.0.
- Separate Marketplace-install restart and log check remain unconfirmed. Published tag and assets remain unchanged. Back-merge prepared with 0.5.0-dev.1 and development help URLs; development CI to verify after ref update.
