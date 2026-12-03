# Release checklist – 0.2.0

Status: release candidate, not approved for public stable release.

## Verified baseline

- Develop #1627: 519 tests, Hassfest and pre-release publication successful.
- Practical tests on one Home Assistant installation, including SG3428 SNMP monitoring and conservative absent-device cleanup.
- Main/develop divergence reviewed: metadata and both icons identical; retain newer develop README. Both histories preserved.
- No new feature work during this release preparation.

## Required before main merge

- [ ] Release branch CI green, inspect candidate ZIP and manifest version 0.2.0.
- [ ] Review the complete PR diff and all main-only changes.
- [ ] Clean installation in a separate HA test instance: FRITZ!Box credentials, first discovery, card, optional SNMP/repeater configuration, reload/restart.
- [ ] Backup and update a development installation using the candidate ZIP, verify existing IDs/configuration, map and switch data after restart. Do not remove the existing config entry to test an update.
- [ ] Verify failure behavior and the new native reauth/reconfigure flows in Home Assistant: invalid credentials leave existing data untouched; valid credentials reload the same entry without deleting devices. Router address is deliberately fixed.
- [ ] Check automatic device cleanup with a disposable test device and offline control; inspect registry ownership and restoration.
- [ ] Inspect logs and service responses for credentials; raw network identifiers are sensitive and must be redacted before public sharing. First candidate update, map, switch, credential rejection/acceptance and retained SNMP/repeater access confirmed. Recorder/DeviceInfo/reload/store warnings found and corrected on branch; retest corrected candidate and inspect new logs.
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
