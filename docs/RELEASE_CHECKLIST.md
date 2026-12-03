# Release checklist – 0.2.0

Status: 0.2.0 published on 2026-12-03 at 15:34:37 UTC after maintainer approval; GitHub latest confirmed. Tag and validated main commit 5a475a88cf4de0754d61d82c5b1c08f0c2c625a9. Validate #1658/#1659 successful. Marketplace offered 0.2.0 and reported it installed after update. Post-Marketplace restart/log check, independent clean install and all unchecked items below remain unverified.

Latest evidence (2026-12-03): Validate #1654 passed all 556 tests, Hassfest and candidate packaging. Installed candidate and restarted HA: setup 25.114 s, 71 devices, 1022 entities (1018 before restart; exact additional IDs not identified), 65 online / 6 offline, 64 connections, all six network components and expected map topology visible. Filtered integration log showed no problems after restart. Previous candidate #1647 ran for several hours: only four intentional redundant LAN deletions remained in the deleted registry since 08:00 UTC; one 2.037 s connection_type update warning prompted the shared connection-view optimization. Its long-term effect has not yet been measured. Earlier #1645 passed native reauth/reconfigure. The maintainer agreed to proceed without another multi-hour run; the full 24-hour observation and separate clean installation remain unperformed.

## Verified baseline

- Develop #1627: 519 tests, Hassfest and pre-release publication successful.
- Practical tests on one Home Assistant installation, including SG3428 SNMP monitoring and conservative absent-device cleanup.
- Main/develop divergence reviewed: metadata and both icons identical; retain newer develop README. Both histories preserved.
- No new feature work during this release preparation.

## Pre-merge evidence and outstanding checks

Unchecked items are not claimed as passed. Maintainer approval to prepare a draft is not approval to publish. The remaining limitations must be disclosed before public release.

- [x] Functional release candidate CI green (#1654; 556 tests).
- [ ] Validate final documentation commit, inspect candidate ZIP and manifest version 0.2.0.
- [ ] Review the complete PR diff and all main-only changes. Both main and develop are ancestors of #1654; previous main-only metadata/icons were reviewed. Final comparison: 156 files against main, 46 against develop; full independent line-by-line review not completed.
- [ ] Clean installation in a separate HA test instance: FRITZ!Box credentials, first discovery, card, optional SNMP/repeater configuration, reload/restart.
- [x] Update and restart existing development installation using candidate ZIPs; map, switch data and configuration retention observed across release tests; #1654 map and Network Center verified, registry count 1022.
- [ ] Confirm backup/rollback readiness and complete existing-ID/configuration comparison. Do not remove the existing config entry to test an update.
- [x] Practical native reauth/reconfigure tests on #1645: invalid credentials rejected, automatic reauth offered after password change, valid credentials restored the existing entry and the 71-device network after follow-up; unchanged and changed credentials accepted by reconfigure. Full historical entity-ID comparison not performed. Router address is deliberately fixed.
- [x] WLAN entity lifecycle regression: #1647 restart preserved the registry count (1018), no recent deleted entries; no warnings/errors reported. Retired device and redundant LAN cleanup policies unchanged.
- [ ] Check automatic device cleanup with a disposable test device and offline control; inspect registry ownership and restoration.
- [x] Retest corrected candidate logs: no integration problems shown after #1654 restart. Expected authentication errors during the deliberate #1645 failure test resolved after reauth.
- [ ] Complete inspection of logs and service responses for credentials; raw network identifiers are sensitive and must be redacted before public sharing.
- [ ] Observe a representative 24-hour run, including lost/recovered links, polling and restart. Shorter several-hour observation accepted for draft preparation; not a completed 24-hour test.
- [ ] Verify desktop and tablet UI and language switching; check rendered public README screenshots.
- [x] Prepare stable installation and update documentation; review final rendered version before publication.

## Stable publication (historical procedure; completed steps 1–3 and public publication in step 4, Marketplace update shown installed; remaining verification as noted)

1. Merge the reviewed release branch into main; do not force-push or rewrite history.
2. Check the exact main commit and its successful validation.
3. On main, run Actions → Validate → Run workflow with stable_version = 0.2.0. The stable job validates the exact requested manifest version and creates an immutable tag and an unpublished draft release. A regular push does not publish a stable release.
4. Review the release notes, tag, asset and manifest. Publish the draft as a regular latest release, not a pre-release. Verify Marketplace discovery of 0.2.0 with pre-releases disabled, plus manual asset installation. Marketplace discovery of a published stable release cannot be proven by an unpublished candidate.
5. Preserve rollback assets and backup; if necessary publish a corrected higher version, never move an existing tag.
6. Merge the stable changes back into develop together with the next development manifest base (0.3.0-dev.1), restoring development documentation links and ensuring pre-release CI is compatible. Do not merge a stable manifest into develop without a coordinated version bump.

Do not claim stable publication or a new installation test before they actually occurred.
