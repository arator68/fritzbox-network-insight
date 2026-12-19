# Release checklist – 0.7.1

Status: **0.7.1 published and Marketplace installation verified** (2026-12-19). [Previous 0.7.0 checklist](https://github.com/arator68/fritzbox-network-insight/blob/127a68cadbe12feab0ec26d0ac5843681ef45048/docs/RELEASE_CHECKLIST.md).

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
- [x] PR #133 merged into main at `1d36f243f9be295672f9222784cd71207fee4a14`. Main Validate 50458894095 and HACS Validation 50458894098 succeeded. Compared complete file trees against the installed candidate: only this checklist changed.
- [x] Manual stable Validate 50459040364 succeeded on the exact main commit with stable_version = 0.7.1; stable draft created with the installable ZIP and matching tag.
- [x] Maintainer published 0.7.1 at 07:20:42 UTC (08:20:42 CET) on 2026-12-19. GitHub latest confirms a regular, non-draft, non-prerelease release; tag 0.7.1 points to the exact main commit. Uploaded `fritzbox_network_insight.zip`: 927269 bytes; GitHub-reported SHA-256 `d77f22cec871edaeca4b42d444d710eb119f922eb3840c10d2b3195907f85685`. Hosted ZIP bytes were not independently downloaded; the CI build verified its manifest and package.
- [x] Published package Marketplace test (2026-12-19): automatic refresh retained the recorded higher development version 0.8.0-dev.2524; the maintainer selected stable 0.7.1 via the alternative version installation menu rather than removing the integration. After the reported restart, a Marketplace screenshot confirmed 0.7.1 installed and configured. Network Map screenshot showed 7 infrastructure components, 66 end devices, 3/3 expected switches online, 1/1 router, 3/3 repeaters/AP, zero unassigned devices, WAN connected, AVM current and unchanged SNMP 3/4. The maintainer supplied empty integration-filtered core logs. This confirms installation over the existing setup, not an independent clean install, and does not establish that no unrelated HA errors exist.
- [x] Back-merge main history into develop while retaining the existing 0.8.0-dev.1 manifest and development help URLs. The three fix/test files already have identical blobs on both branches. The back-merge commit changes only the changelog and release documentation relative to develop; published tags and assets remain untouched.

Back-merge `74c0868d82e5bd4394e94da0af2f446192f445b1` passed Validate 50459387202 and HACS Validation 50459387207; development pre-release 0.8.0-dev.2533 was published separately and stable 0.7.1 remained the latest release.

Independent clean-install, long-duration monitoring and exhaustive entity-ID comparison are not part of this targeted bugfix test.
