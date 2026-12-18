# Release checklist – 0.7.0

Status: release candidate preparation (2026-12-18), not approved for main merge or stable publication. [Previous 0.6.0 checklist](https://github.com/arator68/fritzbox-network-insight/blob/80240094862e1b383f048a01f8c56c4f8a31c8e4/docs/RELEASE_CHECKLIST.md).

## Frozen baseline

- Feature source a272283a8c08b4441027be0e6fc2daabe3f2c4ff (published pre-release 0.7.0-dev.2512). Feature push Validate 50365203120, HACS Validation 50365203071, manual pre-release workflow 50365640580 and PR #129 checks succeeded.
- Develop merge 80240094862e1b383f048a01f8c56c4f8a31c8e4 has the identical file tree as the feature source (a2c909620cc981a84862da5fa9cd95b6f0167ca8).
- Incorporate main 42f28deaabbdaeb1983257183f9bdfad873fd764 to preserve HACS catalog and screenshot documentation updates.
- Practical feature screenshots show the π symbol for Home Assistant and Server nodes and other category symbols. Maintainer accepted the appearance. Exact installed pre-release tag was not separately confirmed alongside those screenshots.
- Candidate preparation changes only manifest version (0.7.0), stable help links and documentation relative to merged development code.

## Candidate gates

- [ ] Exact release candidate Validate and HACS Validation successful; verify candidate ZIP for the exact commit.
- [ ] Confirm the installed development version, create a backup, install the candidate ZIP and restart Home Assistant. Preserve the existing config entry, entities and dashboard resources.
- [ ] Check logs, entity availability and existing diagnostics, topology, Switch Monitor and Network Health. Check both map layouts (including the two Pi nodes, other specific symbols and neutral fallback); confirm existing card configurations and help links.
- [ ] Record practical candidate results and limitations; obtain explicit approval before merging into main.

## Stable publication

1. Merge the approved release branch into main; confirm the tree matches the validated candidate apart from documented evidence updates.
2. Confirm successful Validate and HACS Validation on the exact main commit.
3. On main manually run Validate with stable_version = 0.7.0; review draft, immutable tag and installable asset.
4. Publish as a regular latest release only after maintainer approval. Confirm Marketplace availability with pre-releases disabled, installation, restart and logs.
5. Preserve rollback assets; never move a published tag.
6. Back-merge stable changes into develop with the next development manifest base and development help URLs in one atomic ref update.
