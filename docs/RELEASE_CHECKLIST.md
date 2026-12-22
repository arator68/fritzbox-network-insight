# Release checklist – 0.8.0

Status: **Stable candidate prepared; publication pending validation and maintainer approval** (2026-12-22). [Previous 0.7.1 checklist](https://github.com/arator68/fritzbox-network-insight/blob/f4a4ba7d62c42921b0133726626abe2d69be0293/docs/RELEASE_CHECKLIST.md).

## Scope and frozen baseline

- Stable baseline: 0.7.1, current main `f4a4ba7d62c42921b0133726626abe2d69be0293`. Candidate based on develop `d377b30996bfce818ee6fe341ccedb2f8c7d10f1` (merged PRs #136 and #137); main-only README changes already present in develop. Preserve both histories.
- DNS resolver monitoring, independent map service symbols, Network Health/history, TP-Link Easy Smart discovery corrections and backend functional entity role evidence for map icons. Set stable manifest and help links; update changelog and bilingual README. No additional feature edits after freezing develop.
- Development merge validation: Validate 51081371665 and HACS Validation 51081371380 succeeded; published development pre-release 0.8.0-dev.2556 on the frozen commit.

## Practical feature evidence (development build)

- [x] Maintainer's screenshots after installing the development build show the configured DNS server separately in the map, DNS service reachable (32.6 ms observed), and the Reolink camera with its camera symbol after a network address/name change.
- [x] Existing map topology and endpoint symbols checked visually: 7 infrastructure components, 66 end devices, 67 online and 6 offline, 0 unassigned, 1/1 router, 3/3 repeaters/AP, 3/3 switches, WAN connected, AVM current. SNMP 3/4 was displayed; the remaining target was not investigated.
- [x] Filtered Home Assistant core logs supplied by the maintainer contained no matching integration errors or warnings.
- Unsupported/unverified devices (including the tested washing machine, coffee machine and VeSync devices) may remain neutral. Runtime coverage is one HA OS installation; other HA installation modes, DNS failure/recovery, IPv6/transport variations and exhaustive device classification have not been independently practical-tested here.

## Stable candidate gates

- [ ] Exact candidate Validate and HACS Validation pass; candidate artifact belongs to the validated commit.
- [ ] Back up existing installation, manually install candidate ZIP over existing component, confirm manifest 0.8.0 and restart Home Assistant. Do not remove the integration or its existing devices/entities.
- [ ] Verify map overview/detail, DNS display and health, expected switches, camera symbol, existing Switch Monitor and health views, and filtered core logs after restart.
- [ ] Maintainer explicitly approves candidate; record actual evidence and compare package files with the validated candidate.
- [ ] Merge approved release into main; confirm main checks and unchanged tested package.
- [ ] Manually dispatch Validate on main with stable_version = 0.8.0; verify draft/tag/asset and review before publication.
- [ ] Confirm latest regular release and stable Marketplace update; restart and inspect logs.
- [ ] Back-merge stable history into develop and advance to next development base.

Independent clean-install, exhaustive entity-ID comparison and long-duration monitoring remain outside this targeted test unless separately recorded.
