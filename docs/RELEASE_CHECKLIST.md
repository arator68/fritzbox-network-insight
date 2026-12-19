# Release checklist – 0.7.1

Status: **candidate validated and practically tested; approved for main merge, not yet published** (2026-12-19). [Previous 0.7.0 checklist](https://github.com/arator68/fritzbox-network-insight/blob/127a68cadbe12feab0ec26d0ac5843681ef45048/docs/RELEASE_CHECKLIST.md).

## Scope and frozen baseline

- Stable baseline: 0.7.0 at 127a68cadbe12feab0ec26d0ac5843681ef45048.
- Backport only the three changed files from develop 4024fdef93bd32ff58ba839cdc35c9fe772a9b47 (PR #132): coordinator, SNMP classifier and classifier regression tests. Keep stable help/documentation URLs. Set manifest to 0.7.1 and document the fix; no unrelated runtime changes.
- Tested pre-release 0.8.0-dev.2524, commit 2ee6f83f6d72bbfe29f9d17e9cdf1a98204c5ff6, Validate 50454018564. PR checks Validate 50453783103 and HACS Validation 50453783068 succeeded. The subsequent develop merge passed Validate 50457838409 and HACS Validation 50457838547 and was published as 0.8.0-dev.2525.

## Practical feature evidence

- [x] Maintainer installed and restarted after the fix pre-release. Network Map screenshot showed all three expected TP-Link switches online, no additional switches and plausible existing topology. SNMP 3/4 was displayed; the remaining target was not investigated as part of this fix.
- [x] Switch Monitor screenshots showed SG3428 (9/28 active ports) and SG3210 (3/10 active ports), system resource measurements, port details and traffic rates. Filtered core logs contained no matching integration errors.
- [x] Issue #131 reporter confirmed the Zyxel GS1900-8 works with 0.8.0-dev.2524. Full raw FDB/IF-MIB data and individual UI screenshots from the reporter were not supplied. Issue closed after #132 merged.
- [x] Existing explicit classifier path tested locally (15 classifier tests) and by the full GitHub validation suite. Fallback does not prove a device is exclusively a physical switch; conflicting known roles prevent classification.

## Stable candidate gates

- [x] Exact candidate `b1b227345a950f97d20b5d9244dda5a9ddf4e5c4`: Validate 50458147844 and HACS Validation 50458147836 passed; PR checks 50458159361 and 50458159397 passed. Candidate artifact 17297028729 belongs to the exact candidate (verified artifact metadata; bundled ZIP bytes not independently downloaded).
- [x] Maintainer reported copying the candidate over the existing installation and restarting. On-disk manifest confirmed 0.7.1. Network Map screenshot: 7 infrastructure components, 66 end devices, 3/3 expected switches online, no unassigned devices, WAN connected, AVM current, SNMP 3/4 (remaining target not investigated as part of this fix). SG3428 9/28 and SG3210 3/10 active ports, live rates, CPU/RAM, port details and 24-hour history visible. Filtered core logs contained no matching integration/card errors. Marketplace still reported 0.8.0-dev.2524 installed because the candidate was manually copied. Backup completion and exhaustive entity-ID comparison not independently confirmed.
- [x] Maintainer requested 0.7.1 preparation and main merge after successful final validation; candidate screenshots and version/log output supplied 2026-12-19. Evidence-only checklist update; packaged integration files remain identical to the validated/practically tested candidate.
- [ ] Main Validate and HACS Validation succeed on the exact merged commit.
- [ ] Manually run Validate on main with stable_version = 0.7.1; review exact immutable tag, draft and ZIP asset.
- [ ] Publish regular latest release after maintainer approval, verify Marketplace availability with pre-releases disabled, installation, restart and logs.
- [ ] Back-merge stable changes into develop, retaining 0.8.0 development manifest/help URLs. Preserve all published rollback assets; never move a tag.

Independent clean-install, long-duration monitoring and exhaustive entity-ID comparison are not part of this targeted bugfix test.
