# Release checklist – 0.10.1

Status: **Published stable release** (2027-01-02). [Previous 0.10.0 checklist](https://github.com/arator68/fritzbox-network-insight/blob/8b4360532cb2cd43e93e380ab8d7c87eccf95bbb/docs/RELEASE_CHECKLIST.md).

## Scope

- Published stable baseline: 0.10.0 (main at `f59a580d96b8ab4de8ee93cae69c0c436b28ed3b`).
- Freeze develop at `8b4360532cb2cd43e93e380ab8d7c87eccf95bbb` (0.11.0-dev.2706); same source tree as tested fix branch 0.11.0-dev.2705. Include only PR #170, stable version/documentation metadata, and this release record.
- Exclude PR #169 (interactive full-network map). No changes to frontend, polling, dependencies, registered entity IDs or device identity rules beyond the narrowly verified LLDP port MAC match.
- Preserve the distinction between historical LLDP neighbor evidence, FDB reachability, and AVM Mesh observations. No inferred aliases or physical cable claims from FDB alone.

## Validation and release gates

- [x] Maintainer requested 0.10.1 release preparation on 2027-01-02.
- [x] PR #170 passed [Validate 2704](https://github.com/arator68/fritzbox-network-insight/actions/runs/53183736730), [HACS Validation 763](https://github.com/arator68/fritzbox-network-insight/actions/runs/53183736734) and [Codacy Security Scan 47](https://github.com/arator68/fritzbox-network-insight/actions/runs/53183736777): 1,060 tests including seven new LLDP regression tests and the existing #153/#161 suites.
- [x] Maintainer tested 0.11.0-dev.2705 in the existing Home Assistant installation after a restart without manual discovery: wired repeater correctly found by LLDP with port 24 and measured switch-port speed, separate downstream switch on port 2 shown with FDB reachability and measured switch-port speed once its observations were complete, correct existing map. No separate clean-install or exhaustive registry comparison is claimed.
- [x] Develop merge [Validate 2706](https://github.com/arator68/fritzbox-network-insight/actions/runs/53189576433), [HACS Validation 764](https://github.com/arator68/fritzbox-network-insight/actions/runs/53189576423), and [Codacy Security Scan 48](https://github.com/arator68/fritzbox-network-insight/actions/runs/53189576438) succeeded.
- [x] Exact stable candidate [Validate 2708](https://github.com/arator68/fritzbox-network-insight/actions/runs/53263717413), [HACS 767](https://github.com/arator68/fritzbox-network-insight/actions/runs/53263717414), [PR Validate 2709](https://github.com/arator68/fritzbox-network-insight/actions/runs/53263731299), and [PR HACS 768](https://github.com/arator68/fritzbox-network-insight/actions/runs/53263731224) succeeded (1,060 tests). Candidate artifact 18450873988 was created from the exact stable candidate. Maintainer explicitly approved direct release based on the functionally identical tested dev.2705 build; no separate stable candidate runtime test claimed.
- [x] Merge [PR #171](https://github.com/arator68/fritzbox-network-insight/pull/171) to main. Main commit `ac8bc82d22e84bab6114a442794adbcd8dc07489` has zero file differences from the validated candidate. [Validate 2710](https://github.com/arator68/fritzbox-network-insight/actions/runs/53264052319) and [HACS 769](https://github.com/arator68/fritzbox-network-insight/actions/runs/53264052291) succeeded.
- [x] Manual [Validate 2711](https://github.com/arator68/fritzbox-network-insight/actions/runs/53264204417) succeeded on main with stable_version 0.10.1. Tag 0.10.1 resolves to the same validated commit; the draft editor showed the attached `fritzbox_network_insight.zip` (1010 KB) and regular Latest selected.
- [x] Published the regular [latest release 0.10.1](https://github.com/arator68/fritzbox-network-insight/releases/tag/0.10.1) on 2027-01-02 at 08:09 CET; GitHub confirmed Latest and the validated commit.
- [ ] Verify Marketplace discovery, installation, restart and runtime logs of the published package.
- [ ] Back-merge stable changes into develop with the 0.11.0-dev.1 manifest and documentation links restored (post-release sync PR).

The practical fix was verified on the maintainer's existing installation. No separate 0.10.1 candidate runtime/log check has yet been documented. No new resolution of #153 is asserted. The new map remains separate.
