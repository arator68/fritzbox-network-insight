# Release checklist – 0.10.0

Status: **Release candidate in preparation** (2027-01-01). [Previous 0.9.0 checklist](https://github.com/arator68/fritzbox-network-insight/blob/c827ef5f058b12b1867856d832c0ed9282b54cc9/docs/RELEASE_CHECKLIST.md).

## Scope

- Published stable baseline: 0.9.0 (main at `c827ef5f058b12b1867856d832c0ed9282b54cc9`).
- Freeze develop at `ac525b1f79e62585d15a52e0ccae672fe14c528a` (0.10.0-dev.2687), including PRs #159, #160, #162, #163, #164, #165 and #166.
- Include the optional embedded map, verified SNMP switch attachments, bounded LLDP/FDB reads, TP-Link port mapping, repeater uplink refinement, and conservative virtual AVM segment handling.
- Keep existing identity and evidence rules; make no claim of complete physical topology. Issue #153 remains open pending reporter feedback on the latest development version.

## Validation and release gates

- [x] Maintainer requested release preparation on 2027-01-01.
- [x] Exact develop head: Validate [2687](https://github.com/arator68/fritzbox-network-insight/actions/runs/52976763258) (Python and JavaScript checks, unit tests, Hassfest and dev artifact), [HACS Validation 746](https://github.com/arator68/fritzbox-network-insight/actions/runs/52976763270) and [Codacy Security Scan 43](https://github.com/arator68/fritzbox-network-insight/actions/runs/52976763170) succeeded.
- [x] Reporter of #161 confirmed 0.10.0-dev.2685: T1500G-8T under SG3428X-M2, repeater below T1500G-8T without redundant upstream line, PS5 at port 1, and 28 and 8 ports in Switch Monitor. Issue closed.
- [x] Request latest dev test from reporter of #153 on 2027-01-01; confirmation still pending.
- [ ] Verify exact stable candidate CI, HACS and package.
- [ ] Maintainer installs exact candidate (without deleting integration), restarts Home Assistant, checks filtered Core logs and Network Center, classic/holographic and embedded map, topology and Switch Monitor.
- [ ] Review and merge candidate into main; confirm main checks and identical candidate content.
- [ ] Dispatch Validate on main with stable_version=0.10.0; verify exact tag, draft, notes and ZIP.
- [ ] Publish approved regular release and verify Latest status.
- [ ] Verify Marketplace discovery and update without pre-releases, then restart.
- [ ] Back-merge stable changes into develop and advance its development base.

Independent clean-install and exhaustive registry comparisons are not yet documented. No resolution of issue #153 is asserted. Do not publish before the candidate's practical acceptance and validation gates.
