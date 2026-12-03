# Release checklist – 0.2.0

Status: practically tested release candidate #1647 (`b2c2a8d`); not yet approved for public stable release.

Latest evidence (2026-12-03): Validate #1646 and #1647 succeeded. Candidate #1647 installed and restarted; 1018 enabled registry entries before and after, no disabled entries, no deleted registry records since 08:00 UTC, no integration log entries reported. Earlier candidate #1645 passed native reauthentication and reconfiguration with both unchanged and changed credentials. No separate clean installation or final 24-hour observation documented.

## Verified baseline

- Develop #1627: 519 tests, Hassfest and pre-release publication successful.
- Practical tests on one Home Assistant installation, including SG3428 SNMP monitoring and conservative absent-device cleanup.
- Main/develop divergence reviewed: metadata and both icons identical; retain newer develop README. Both histories preserved.
- No new feature work during this release preparation.

## Required before main merge

- [x] Functional release candidate CI green (#1646 and #1647).
- [ ] Validate final documentation commit, inspect candidate ZIP and manifest version 0.2.0.
- [ ] Review the complete PR diff and all main-only changes.
- [ ] Clean installation in a separate HA test instance: FRITZ!Box credentials, first discovery, card, optional SNMP/repeater configuration, reload/restart.
- [x] Update and restart existing development installation using candidate ZIPs; map, switch data and configuration retention observed across release tests; #1647 registry count stable.
- [ ] Confirm backup/rollback readiness and complete existing-ID/configuration comparison. Do not remove the existing config entry to test an update.
- [x] Practical native reauth/reconfigure tests on #1645: invalid credentials rejected, automatic reauth offered after password change, valid credentials restored the existing entry and the 71-device network after follow-up; unchanged and changed credentials accepted by reconfigure. Full historical entity-ID comparison not performed. Router address is deliberately fixed.
- [x] WLAN entity lifecycle regression: #1647 restart preserved the registry count (1018), no recent deleted entries; no warnings/errors reported. Retired device and redundant LAN cleanup policies unchanged.
- [ ] Check automatic device cleanup with a disposable test device and offline control; inspect registry ownership and restoration.
- [x] Retest corrected candidate logs: no integration log entries reported after #1647 restart. Expected authentication errors during the deliberate #1645 failure test resolved after reauth.
- [ ] Complete inspection of logs and service responses for credentials; raw network identifiers are sensitive and must be redacted before public sharing.
- [ ] Observe a representative 24-hour run, including lost/recovered links, polling and restart.
- [ ] Verify desktop and tablet UI and language switching; check rendered public README screenshots.
- [x] Prepare stable installation and update documentation; review final rendered version before publication.

## Stable publication (only after approval)

1. Merge the reviewed release branch into main; do not force-push or rewrite history.
2. Check the exact main commit and its successful validation.
3. On main, run Actions → Validate → Run workflow with stable_version = 0.2.0. The stable job validates the exact requested manifest version and creates an immutable tag and an unpublished draft release. A regular push does not publish a stable release.
4. Review the release notes, tag, asset and manifest. Publish the draft as a regular latest release, not a pre-release. Verify Marketplace discovery of 0.2.0 with pre-releases disabled, plus manual asset installation. Marketplace discovery of a published stable release cannot be proven by an unpublished candidate.
5. Preserve rollback assets and backup; if necessary publish a corrected higher version, never move an existing tag.
6. Merge the stable changes back into develop together with the next development manifest base (0.3.0-dev.1), restoring development documentation links and ensuring pre-release CI is compatible. Do not merge a stable manifest into develop without a coordinated version bump.

Do not claim stable publication or a new installation test before they actually occurred.
