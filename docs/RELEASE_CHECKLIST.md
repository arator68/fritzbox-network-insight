# Release checklist – 0.10.0

Status: **Published stable release** (2027-01-01). [Previous 0.9.0 checklist](https://github.com/arator68/fritzbox-network-insight/blob/c827ef5f058b12b1867856d832c0ed9282b54cc9/docs/RELEASE_CHECKLIST.md).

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
- [x] Exact candidate `d8dab93f9511950d7833b86226c983e9baccc886`: branch/PR Validate 2692/2693 and HACS Validation 752/753 passed; 1,053 tests passed; Hassfest duplicate-translation warnings eliminated.
- [x] Maintainer's practical acceptance recorded in [PR #167](https://github.com/arator68/fritzbox-network-insight/pull/167): holographic overview (7 infrastructure components, 66 end devices, 0 unassigned), repeater detail views, SG3428 Switch Monitor (28 ports, 9 active, LLDP desktop at port 9) and empty filtered Core log. The on-disk manifest, backup, independent registry comparison and separate classic/embedded layout checks were not independently documented.
- [x] PR #167 merged into main at `f59a580d96b8ab4de8ee93cae69c0c436b28ed3b`; identical tree to candidate. [Validate 2694](https://github.com/arator68/fritzbox-network-insight/actions/runs/53152060780) and [HACS Validation 754](https://github.com/arator68/fritzbox-network-insight/actions/runs/53152060756) passed.
- [x] Manual [Validate 2695](https://github.com/arator68/fritzbox-network-insight/actions/runs/53152159827) succeeded. Verified matching tag and uploaded ZIP (1030522 bytes; GitHub-reported `sha256:406d21b8bb0fc8ca3ac4f8afdedf1ab247fc9cf96dae2f91276b88693a175c1b`).
- [x] Published [0.10.0](https://github.com/arator68/fritzbox-network-insight/releases/tag/0.10.0) at 2027-01-01T14:33:14Z and verified Latest, non-draft/non-prerelease status.
- [ ] Verify Marketplace discovery and update without pre-releases, then restart.
- [ ] Back-merge stable changes into develop and advance the development base to 0.11.0-dev.1; post-release synchronization PR prepared.

Independent clean-install and exhaustive registry comparisons are not yet documented. No resolution of issue #153 is asserted. Marketplace verification of the published package and reporter feedback remain pending.
