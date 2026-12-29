# Release checklist – 0.9.0

Status: **Published stable release** (2026-12-29). [Previous 0.8.1 checklist](https://github.com/arator68/fritzbox-network-insight/blob/af604fa50e08abaf3464d96f83f01a18e35151a3/docs/RELEASE_CHECKLIST.md).

## Scope

- Published stable baseline: 0.8.1 (main at `78bc5a1cedc4d257c7006925059ea0d4bdcbb3e0` before the release).
- Include WLAN XML/security hardening (#146, #148, #149), Mesh WLAN signal fallback (#147), prioritized ICMP (#151), WLAN client classification (#154), European translations (#155) and native device-role/connection-evidence state translations (#156).
- Retain the community links and issue-template configuration already present on main.
- Document the intentional device-role raw state migration and the compatibility attribute `legacy_state`. No entity ID migration or speculative switch topology changes (#153).

## Validation and release gates

- [x] Maintainer reports the recent changes have been running long enough for release (2026-12-29) and requests the stable release.
- [x] Final feature head `0b2d373631fd0f7ba0a4682152e7ee80fdfb8161`: Validate [2639](https://github.com/arator68/fritzbox-network-insight/actions/runs/52290091692), HACS Validation [703](https://github.com/arator68/fritzbox-network-insight/actions/runs/52290091430) and Codacy Security Scan [24](https://github.com/arator68/fritzbox-network-insight/actions/runs/52290091440) passed. Manual Validate [2640](https://github.com/arator68/fritzbox-network-insight/actions/runs/52290196585) passed and published the test pre-release.
- [x] PR #156 merged into develop at `af604fa50e08abaf3464d96f83f01a18e35151a3`; compare against the tested feature head shows no file differences.
- [x] Exact stable candidate `bc4cb26a8a996c1ffa277171b711d386a8599550`: Validate [2642](https://github.com/arator68/fritzbox-network-insight/actions/runs/52463199528) (940 tests, Hassfest and candidate archive), HACS 705, PR Validate 2643 and HACS 706 passed.
- [x] Maintainer's candidate runtime acceptance, before and after the Home Assistant Core 2026.12.3 → 2026.12.4 update: successful restarts, no matching errors in filtered Core logs, working Network Map and Network Center, consistent infrastructure and endpoint views. All seven infrastructure nodes online; 66 end devices. Partial SNMP result corresponds to an offline scanner. Manifest on disk, all entity IDs and role-state automations were not exhaustively audited.
- [x] PR #157 merged to main at `c827ef5f058b12b1867856d832c0ed9282b54cc9`; candidate comparison shows no file differences. Validate [2644](https://github.com/arator68/fritzbox-network-insight/actions/runs/52466887735) and HACS [707](https://github.com/arator68/fritzbox-network-insight/actions/runs/52466887835) succeeded.
- [x] Manually dispatched Validate [2645](https://github.com/arator68/fritzbox-network-insight/actions/runs/52467092973) on main with `stable_version=0.9.0`: succeeded. Draft tag 0.9.0 at the validated commit, release notes and attached `fritzbox_network_insight.zip` verified in GitHub.
- [x] [Published 0.9.0](https://github.com/arator68/fritzbox-network-insight/releases/tag/0.9.0) on 2026-12-29 and verified its Latest label.
- [ ] Verify Marketplace discovery, installation and restart of the published package.
- [ ] Merge the post-release synchronization PR into develop (prepared with next development base `0.10.0-dev.1`); verify its CI and generated prerelease.

Translation wording has not been independently reviewed by native speakers; no independent clean installation or exhaustive entity-registry comparison is claimed.
