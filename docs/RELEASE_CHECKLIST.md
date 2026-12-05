# Release checklist – 0.3.0

Status: release candidate preparation, 2026-12-05. Not published. Stable 0.2.0 remains unchanged until the reviewed release is approved and published. The previous checklist is preserved at [the 0.2.0 release commit](https://github.com/arator68/fritzbox-network-insight/blob/5a475a88cf4de0754d61d82c5b1c08f0c2c625a9/docs/RELEASE_CHECKLIST.md).

## Frozen baseline

- Release branch `release/0.3.0` from develop merge commit `dfe2e3b2c61442913c304ba6b3c4edc994e61269` (PR #95).
- Main is an ancestor of the frozen develop baseline. No main-only changes were found in the initial comparison.
- Release preparation changes only documentation, manifest version, documentation URLs and their test expectations; no integration runtime logic changes.
- No new feature work during candidate testing.

## Development evidence

- [x] Development PRs #82–94 merged; automated Validate and HACS checks successful on the final tested changes.
- [x] Practical Switch Monitor testing on SG3428 and SG3210; Recorder/RMON history, device tooltips, desktop/tablet rendering and retained port display during deferred polling.
- [x] Network Health and its diagnostic sections tested on the existing HA installation.
- [x] Persistent history: naturally occurring resolved WLAN warning retained its original information and timestamps after HA restart.
- [x] Full localized Network Health timestamps verified in German and English.
- [x] Deferred uptime automated regression tests passed.
- [ ] Direct HA visual confirmation of deferred uptime; not reproduced by a manual diagnostic. Maintainer approved proceeding without forcing contention.
- [x] HACS validation passed all ten checks without warnings on PR #93, including both Marketplace categories.
- [x] PR #95 updates actions/upload-artifact from v4 to v7; development CI passed. The stable artifact step itself still needs execution on the release candidate.

## Candidate gates before merging to main

- [ ] Review candidate diff against frozen develop; ensure only approved version/documentation changes and matching help URL tests.
- [ ] Validate exact final candidate commit: compilation, JavaScript checks, all regression tests, Hassfest and independent HACS validation.
- [ ] Confirm stable package build and artifact upload succeed without the Node.js 20 upload-action warning; inspect inner integration ZIP and manifest version 0.3.0.
- [ ] Back up the existing HA installation and confirm rollback readiness.
- [ ] Install the exact candidate ZIP manually (not a public release); restart HA without removing its config entry, devices or entities.
- [ ] Check existing Network Center/map, switch monitoring and RMON/Recorder history, Network Health/history persistence, and integration logs after restart.
- [ ] Confirm candidate documentation and screenshot links.
- [ ] Separate clean installation, exhaustive existing entity-ID comparison and dedicated 24-hour final-candidate observation are not documented. Record any limitations and maintainer acceptance before main merge; do not mark unperformed tests as passed.
- [ ] Maintainer approval to merge release candidate into main.

Initial candidate CI: 698 tests ran; one failed because the manifest documentation test required the development URL even with a stable manifest. Corrected stable manifest and contextual help links to main and made both URL test expectations version-aware. No functional tests disabled. Final candidate checks pending.

## Stable publication

1. Merge the reviewed release branch into main; do not force-push or rewrite history.
2. Confirm successful Validate and HACS runs on the exact main commit.
3. On main, manually run Validate with stable_version = 0.3.0. Review the unpublished draft, immutable tag and exact integration ZIP.
4. Publish as the regular latest release only after maintainer approval. Verify Marketplace discovery with pre-releases disabled and installation/restart.
5. Preserve rollback assets. Never move a published tag.
6. Back-merge stable changes into develop with the next development manifest base and development documentation URLs in the same ref update. Never feed a stable manifest to the develop pre-release workflow.

Catalog inclusion is a separate application and is not claimed before acceptance.
