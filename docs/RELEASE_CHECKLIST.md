# Release checklist – 0.7.0

Status: **candidate practically tested and maintainer-approved for main merge, not approved for stable publication** (2026-12-18). [Previous 0.6.0 checklist](https://github.com/arator68/fritzbox-network-insight/blob/80240094862e1b383f048a01f8c56c4f8a31c8e4/docs/RELEASE_CHECKLIST.md).

## Frozen baseline

- Feature source a272283a8c08b4441027be0e6fc2daabe3f2c4ff (published pre-release 0.7.0-dev.2512). Feature push Validate 50365203120, HACS Validation 50365203071, manual pre-release workflow 50365640580 and PR #129 checks succeeded.
- Develop merge 80240094862e1b383f048a01f8c56c4f8a31c8e4 has the identical file tree as the feature source (a2c909620cc981a84862da5fa9cd95b6f0167ca8).
- Incorporate main 42f28deaabbdaeb1983257183f9bdfad873fd764 to preserve HACS catalog and screenshot documentation updates.
- Practical feature screenshots show the π symbol for Home Assistant and Server nodes and other category symbols. Maintainer accepted the appearance. Exact installed pre-release tag was not separately confirmed alongside those screenshots.
- Candidate preparation changes only manifest version (0.7.0), stable help links and documentation relative to merged development code.

## Candidate gates

- [x] Exact candidate 5af9d14fd9f0a0152209d427c8434f183e60d64a (tree 60652aab819ef90e641f02bd132a59f977fa6fe8) passed 840 local tests, Python compilation and JavaScript syntax; Validate 50367890427 and HACS Validation 50367890539 succeeded (HACS rerun following a transient GitHub API outage). Artifact 17259116459 belongs to the exact candidate; local stable ZIP verified 114 entries, version 0.7.0 and only manifest/help URL changes in packaged integration compared with tested develop. Hosted artifact existence and metadata checked; hosted ZIP bytes not independently downloaded.
- [x] Maintainer confirmed installed pre-release 0.7.0-dev.2512 before replacement, manually installed 0.7.0 candidate, restarted and confirmed on-disk manifest version 0.7.0. Marketplace still recorded dev.2512 and offered dev.2514; no update to dev.2514 during candidate testing. Backup requested; completion not independently confirmed. Existing entry, dashboards and history retained in supplied evidence.
- [x] Filtered core logs contained no matching lines for integration/card names. HA template showed 1158 integration entity IDs, 1158 expanded states, zero unavailable and 222 unknown; individual unknown states and exact registry ID comparison not independently checked.
- [x] Scheduler at 293.84 s: 38/38 started successful, two live-port requests expired before starting in cycle 0, one missed RMON tick, 21.01% occupancy, max completed busy 28.85/45 s, no pending, overdue, stalled or draining worker, zero periodic errors.
- [x] Holographic overview and Classic overview show matching seven infrastructure components, known topology, and working detail views. Holographic overview shows 66 end devices, zero unassigned, WAN connected RX 8.42/TX 0.23 Mbit/s, SNMP 3/4 and current AVM data. Home Assistant π appears in both layouts after update; other specific and neutral symbols visible (including cameras, sockets, strips, vacuum and hub). Server π was shown during the preceding feature test; not separately shown after candidate installation.
- [x] Switch Monitor: 9/28 active ports, live rates and LLDP/FDB details, HA 24-hour history visible. Network Health history shows a retained active WLAN warning with measurement interruption, without losing its pre-restart detection time. Candidate screenshots did not show the complete Health summary, RMON chart, help-link click-through or an exhaustive saved-setting/registry comparison.
- [x] Maintainer approved main merge on 2026-12-18 after planned checks; no publication approval yet. Short observation, independent fresh installation, individual unknown-state analysis and long-duration monitoring not performed. No functional modifications requested.

## Stable publication

1. Merge the approved release branch into main; confirm the tree matches the validated candidate apart from documented evidence updates.
2. Confirm successful Validate and HACS Validation on the exact main commit.
3. On main manually run Validate with stable_version = 0.7.0; review draft, immutable tag and installable asset.
4. Publish as a regular latest release only after maintainer approval. Confirm Marketplace availability with pre-releases disabled, installation, restart and logs.
5. Preserve rollback assets; never move a published tag.
6. Back-merge stable changes into develop with the next development manifest base and development help URLs in one atomic ref update.
