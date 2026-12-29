# Release checklist – 0.9.0

Status: **Release candidate in preparation** (2026-12-29). [Previous 0.8.1 checklist](https://github.com/arator68/fritzbox-network-insight/blob/af604fa50e08abaf3464d96f83f01a18e35151a3/docs/RELEASE_CHECKLIST.md).

## Scope

- Published stable baseline: 0.8.1 (main at `78bc5a1cedc4d257c7006925059ea0d4bdcbb3e0` before the release).
- Include WLAN XML/security hardening (#146, #148, #149), Mesh WLAN signal fallback (#147), prioritized ICMP (#151), WLAN client classification (#154), European translations (#155) and native device-role/connection-evidence state translations (#156).
- Retain the community links and issue-template configuration already present on main.
- Document the intentional device-role raw state migration and the compatibility attribute `legacy_state`. No entity ID migration or speculative switch topology changes (#153).

## Validation and release gates

- [x] Maintainer reports the recent changes have been running long enough for release (2026-12-29) and requests the stable release.
- [x] Final feature head `0b2d373631fd0f7ba0a4682152e7ee80fdfb8161`: Validate [2639](https://github.com/arator68/fritzbox-network-insight/actions/runs/52290091692), HACS Validation [703](https://github.com/arator68/fritzbox-network-insight/actions/runs/52290091430) and Codacy Security Scan [24](https://github.com/arator68/fritzbox-network-insight/actions/runs/52290091440) passed. Manual Validate [2640](https://github.com/arator68/fritzbox-network-insight/actions/runs/52290196585) passed and published the test pre-release.
- [x] PR #156 merged into develop at `af604fa50e08abaf3464d96f83f01a18e35151a3`; compare against the tested feature head shows no file differences.
- [ ] Validate the exact stable candidate (manifest 0.9.0, main help URLs); verify HACS checks and uploaded ZIP.
- [ ] Install the candidate on the maintainer's Home Assistant, restart and verify the manifest, topology, cards and filtered core log. Check existing entity IDs and any role-state automations as applicable.
- [ ] After candidate acceptance, merge the release branch into main and verify identical tree, main Validate and HACS checks.
- [ ] Manually dispatch Validate on main with stable_version=0.9.0; verify tag, draft and uploaded ZIP.
- [ ] Publish regular latest release and verify Marketplace discovery, installation and restart.
- [ ] Back-merge stable changes and advance develop to the next development base atomically.

Translation wording has not been independently reviewed by native speakers; no independent clean installation or exhaustive entity-registry comparison is claimed.
