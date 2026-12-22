# Release checklist – 0.8.0

Status: **0.8.0 published; Marketplace installation pending** (2026-12-22). [Previous 0.7.1 checklist](https://github.com/arator68/fritzbox-network-insight/blob/f4a4ba7d62c42921b0133726626abe2d69be0293/docs/RELEASE_CHECKLIST.md).

## Scope and frozen baseline

- Stable baseline: 0.7.1, pre-release main `f4a4ba7d62c42921b0133726626abe2d69be0293`. Candidate based on develop `d377b30996bfce818ee6fe341ccedb2f8c7d10f1` (merged PRs #136 and #137); main-only README changes already present in develop. Preserve both histories.
- DNS resolver monitoring, independent map service symbols, Network Health/history, TP-Link Easy Smart discovery corrections and backend functional entity role evidence for map icons. Set stable manifest and help links; update changelog and bilingual README. No additional feature edits after freezing develop.
- Development merge validation: Validate 51081371665 and HACS Validation 51081371380 succeeded; published development pre-release 0.8.0-dev.2556 on the frozen commit.

## Practical feature evidence (development build)

- [x] Maintainer's screenshots after installing the development build show the configured DNS server separately in the map, DNS service reachable (32.6 ms observed), and the Reolink camera with its camera symbol after a network address/name change.
- [x] Existing map topology and endpoint symbols checked visually: 7 infrastructure components, 66 end devices, 67 online and 6 offline, 0 unassigned, 1/1 router, 3/3 repeaters/AP, 3/3 switches, WAN connected, AVM current. SNMP 3/4 was displayed; the remaining target was not investigated.
- [x] Filtered Home Assistant core logs supplied by the maintainer contained no matching integration errors or warnings.
- Unsupported/unverified devices (including the tested washing machine, coffee machine and VeSync devices) may remain neutral. Runtime coverage is one HA OS installation; other HA installation modes, DNS failure/recovery, IPv6/transport variations and exhaustive device classification have not been independently practical-tested here.

## Stable candidate gates

- [x] Exact candidate `2ad4fef108585a151f780c2785bf6d086475f6e3`: Validate 51084555756 and HACS Validation 51084555634 passed; PR Validate 51084600166 and HACS Validation 51084600080 passed. Candidate artifact 17556149583 belongs to the exact candidate (verified artifact metadata; outer ZIP SHA-256 `ca2853d0bedb50e36f2affd7b62bdae0e159df56d71ba248dc5a8f377d9c6efb`; ZIP bytes not independently downloaded).
- [x] Maintainer reported restart and supplied on-disk manifest output confirming 0.8.0 on 2026-12-22. Backup completion and exhaustive entity-ID comparison were not independently confirmed.
- [x] Candidate map screenshots after restart: 7 infrastructure components, 66 end devices, 67 online, 6 offline, 0 unassigned; 1/1 router, 3/3 repeaters/AP, 3/3 switches, WAN connected. DNS service reachable (15.9 ms), separate service symbol, correct camera and other supported endpoint symbols; TL-SG1024DE correctly shown under SG3428. SNMP 3/4: printer and both managed switches answered, Brother scanner showed no response. Maintainer supplied empty integration-filtered core logs twice. This is not a full HA log audit.
- Switch Monitor and Network Health: maintainer acknowledged the requested final checks and release step with “ok”; no separate screenshots or measurements of those views were supplied for the candidate. Their automated checks passed.
- [x] Maintainer acknowledged proceeding with the main merge after the candidate test. This checklist is an evidence-only update; no integration files are changed from the validated candidate.
- [x] PR #138 merged into main at `4b0d3a266fe4bfcc50a323f5c0ea7a08d3f40d41`. Validate 51088594094 and HACS Validation 51088593977 succeeded. Final PR checks 51088346469 and 51088346481 and branch checks 51088328856 and 51088328729 succeeded. Compared complete file changes against the installed candidate: only this checklist changed.
- [x] Manual stable Validate 51089079606 completed successfully on the exact main commit with stable_version = 0.8.0; job 157754746646 confirmed that the stable package and unpublished draft were prepared.
- [x] Maintainer published 0.8.0 at 15:00:51 UTC (16:00:51 CET) on 2026-12-22. GitHub latest confirms a regular, non-draft, non-prerelease release; comparison confirms tag 0.8.0 and main point to the exact validated commit. Uploaded `fritzbox_network_insight.zip`: 938649 bytes; GitHub-reported SHA-256 `9da17b9fcb99ccedb616ebadc17d8d35d8d6fccfc93d4f203335222980e06c65`. Hosted ZIP bytes were not independently downloaded; the CI build verified its manifest and package.
- [ ] Verify published package Marketplace discovery/installation, restart and inspect logs. The candidate was manually installed; this does not establish Marketplace installation.
- [x] Return the full stable history to develop in one fast-forward ref update, setting `0.9.0-dev.1` and develop help URLs; no additional functional changes. Development validation pending.

Independent clean-install, exhaustive entity-ID comparison and long-duration monitoring remain outside this targeted test unless separately recorded.
