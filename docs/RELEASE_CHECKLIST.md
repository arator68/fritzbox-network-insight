# Release checklist – 0.10.1

Status: **Release candidate in preparation** (2027-01-02). [Previous 0.10.0 checklist](https://github.com/arator68/fritzbox-network-insight/blob/8b4360532cb2cd43e93e380ab8d7c87eccf95bbb/docs/RELEASE_CHECKLIST.md).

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
- [ ] Validate exact stable candidate, confirm candidate artifact and practical acceptance.
- [ ] Merge approved release branch into main and validate.
- [ ] Manually run Validate with stable_version 0.10.1 on main; inspect exact tag, attached ZIP and draft.
- [ ] Publish regular latest release and verify Marketplace discovery, installation and restart.
- [ ] Back-merge stable changes into develop with the 0.11.0 development manifest and documentation links restored.

The practical fix was verified on the maintainer's existing installation. No separate 0.10.1 candidate runtime/log check has yet been documented. No new resolution of #153 is asserted. The new map remains separate.
