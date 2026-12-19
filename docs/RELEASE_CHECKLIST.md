# Release checklist – 0.7.1

Status: **release candidate preparation** (2026-12-19). [Previous 0.7.0 checklist](https://github.com/arator68/fritzbox-network-insight/blob/127a68cadbe12feab0ec26d0ac5843681ef45048/docs/RELEASE_CHECKLIST.md).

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

- [ ] Validate and HACS Validation succeed on the exact release branch commit; verify candidate artifact, ZIP and manifest version.
- [ ] Install the exact stable candidate over an existing integration, restart and verify Network Map, Switch Monitor and filtered core logs. Retain the existing configuration and entities; backup recommended.
- [ ] Maintainer approves main merge after checks.
- [ ] Main Validate and HACS Validation succeed on the exact merged commit.
- [ ] Manually run Validate on main with stable_version = 0.7.1; review exact immutable tag, draft and ZIP asset.
- [ ] Publish regular latest release after maintainer approval, verify Marketplace availability with pre-releases disabled, installation, restart and logs.
- [ ] Back-merge stable changes into develop, retaining 0.8.0 development manifest/help URLs. Preserve all published rollback assets; never move a tag.

Independent clean-install, long-duration monitoring and exhaustive entity-ID comparison are not part of this targeted bugfix test.
