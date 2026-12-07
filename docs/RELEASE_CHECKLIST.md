# Release checklist – 0.5.0

Status: **0.5.0 published on 2026-12-07**. GitHub latest, ZIP asset and exact tag verified; Marketplace discovery pending. [Previous 0.4.0 checklist](https://github.com/arator68/fritzbox-network-insight/blob/8538f09df106093cc4cf602f6089590211744830/docs/RELEASE_CHECKLIST.md).

## Frozen baseline

- Release branch `release/0.5.0` from develop `208aae1d709cd6bb2c62b88e738dcb142a8856d3`.
- Main is an ancestor, 85 commits ahead / zero behind on the frozen develop baseline.
- PRs #103–107 merged, documentation append conflict preserved on both sides. Candidate preparation limited to manifest, contextual help URLs and documentation. No new runtime features, dependency changes or performance refactor.

## Development evidence

- [x] #104 standard and vendor read-only diagnostics: standard tables returned no readable data on SG3428 and SG3210; TP-Link CPU and RAM observed, temperature empty. Standard support not disproved.
- [x] #105 periodic resources: both switches delivered values, final four active CPU-5-min/RAM sensors confirmed. Scheduler initial 41/41 successful, resource 7/7, no pending/overdue, occupancy 22.29% including initial discovery. Registry migration regression tested; actual disabled registry flags not separately inspected.
- [x] #106 optional resource tiles visually confirmed, full-width flat bars retained by maintainer preference.
- [x] #107 configurable section layout approved after HA test; automated editor/order/visibility/hidden-history tests passed. No exhaustive touch/accessibility test documented.
- [x] #103 manual Validate run 47902087196 succeeded for the final isolated fix. HA after restart: previously wrong coffee-machine signal now four green bars; original 0% warning resolved with signal-recovered reason, measurement interruption retained, another 30% camera warning remains active. Earlier offline false-warning test passed; actual end of an active weak warning explicitly due to offline status covered by automated test, not independently reproduced.
- [x] Individual PR validation successful for #104–107 (Validate and HACS); #103 manual Validate successful.
- [x] Combined develop Validate/HACS and exact candidate checks: six successful runs, 781 tests.
- [ ] Long-duration resource scheduler/Recorder data verification, actual resource toggle/reload and exhaustive registry-ID comparison not fully documented. Separate clean install and injected-fault test not performed. Record any accepted limitations rather than claiming pass.
- Known upstream PySNMP AES-CFB deprecation warning remains a dependency issue. No dependency update or suppression.

## Candidate gates before merging to main

- [x] Candidate diff against frozen develop limited to version/help/documentation.
- [x] Exact candidate Validate and HACS pass; installable candidate artifact built.
- [ ] Backup/rollback readiness confirmed; manually install inner integration ZIP without removing configuration.
- [x] Candidate installed and restarted; filtered log shows known PySNMP warning only; resources/history checked by maintainer and scheduler 35/35 started successful, resource 6/6. Separate displayed version and complete device/entity count comparison not documented.
- [x] Maintainer confirmed both switches' resources, reorder/hide, RMON/HA and resource history, correct coffee-machine signal and no renewed false zero warning; exhaustive port details and saved-layout persistence not separately documented.
- [x] Manifest and contextual help URLs point to main; documentation limitations recorded.
- [x] Explicit maintainer approval before merging to main.

## Stable publication

1. Merge approved release branch into main; do not rewrite history.
2. Confirm successful Validate and HACS on exact main commit.
3. On main manually run Validate with stable_version = 0.5.0; review draft, immutable tag and installable asset.
4. Publish as regular latest release only after maintainer approval. Confirm Marketplace with pre-releases disabled, installation/restart/log.
5. Preserve rollback assets; never move a published tag.
6. Back-merge stable changes into develop with next manifest base 0.6.0-dev.1 and development help URLs in one atomic ref update.

Catalog inclusion is separate and not claimed before acceptance.

## Publication evidence

- PR #108 merged; main `1934dedab4450dbbe82dd8c435cbaac409feb562` has no content differences from candidate `00832f05182fd53a7616a72411208f18501dbe44`.
- Main Validate 47907377255 and HACS 47907377471 passed; manual release workflow 47907716060 passed. GitHub latest release 0.5.0 published 2026-12-07 20:09:46 UTC, tag matches main, ZIP asset present. Marketplace confirmation pending. No new runtime changes during back-merge.
