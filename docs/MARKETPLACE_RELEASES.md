# Stable and development releases / Marketplace

Use a published regular release for everyday installations. Development pre-releases are optional and intended for testing. Version 0.2.0 was the first published regular release (2026-12-03). Stable 0.3.0 was published on 2026-12-05 and includes Switch Monitor and Network Health. Stable 0.4.0 was published on 2026-12-06 and includes the centralized SNMP scheduler and Switch Monitor improvements. Stable 0.5.0 was published on 2026-12-07 (system resources, flexible Switch Monitor layout and WLAN health correction). Check GitHub Releases for the actually published version.

## Release workflow

### Stable

- A release branch contains a canonical stable manifest version, e.g. 0.4.0. Validation builds the same installable ZIP format used by published releases and uploads it as an Actions candidate artifact. This is not a public release.
- After all release checks and practical tests, merge the approved release branch into main. A normal push or PR does not publish a stable release.
- On main, manually run **Actions → Validate → Run workflow** and enter the exact manifest version in **stable_version**. The workflow validates first, checks the requested version and current main commit, creates an immutable matching tag and an unpublished draft with the ZIP asset. It never replaces an existing release or moves a tag.
- Review and publish the draft as a regular latest release. Verify stable Marketplace discovery with pre-releases disabled. See [release checklist](RELEASE_CHECKLIST.md).
- To retry after interruption, inspect any existing tag or draft. The workflow can reuse a tag only if it points to the exact validated commit; an existing release is not overwritten. If a draft exists without its asset, inspect and complete that draft manually rather than moving its tag.
- Back-merge stable changes and advance the development manifest to the next development base in one atomic ref update; never publish the stable manifest as a development build.

### Development

- A push to develop validates the full suite and publishes a pre-release only for its current head; superseded push runs do not publish outdated builds.
- For feature/fix practical tests, manually run Validate on that branch with stable_version empty. Regular feature pushes, PR events and tags never publish a development release. Forks are excluded.
- Development versions use the manifest base and CI run number, e.g. 0.2.0-dev.1627, with a run-attempt suffix on retry. Pre-releases are not marked as stable/latest; testers may see a manually published feature build. Check the release notes for branch and commit.
- The release job has separate write permission. Validation is read-only. No personal token or extra repository secret is required.

HACS Validation independently checks Marketplace metadata and does not skip checks. FRITZ!Box Network Insight was accepted into the [HACS default catalog](https://github.com/hacs/default/pull/15686) on 2026-12-17 (UTC). Its presence in the live catalog was verified on 2026-12-18; a custom repository is no longer required.

Both package modes use tracked component files only, validate the archive and embed the exact release version in its manifest. The installable asset is `fritzbox_network_insight.zip`, not GitHub's generated source archives.

## Install / update in Home Assistant

1. Use Home Assistant 2026.11 or later for native Marketplace. Make a backup, especially when adopting an existing manually installed integration. Do not delete the configured integration, devices or entities.
2. Open **Settings → Marketplace** (or **HACS**), search for **FRITZ!Box Network Insight**, and select it from the default catalog. Connect GitHub if prompted. If the result is not yet visible, refresh the catalog and try again. There is no need to add the repository from a link.
3. For stable use, disable **Include pre-releases** (German: **Vorabversionen einschließen**) in the repository's three-dot menu. Enable it only to deliberately select a tested pre-release. Use **Refresh information** (German: **Informationen aktualisieren**) if necessary. Confirm an appropriate published release is offered. If not, stop and inspect the message rather than installing an arbitrary source snapshot or deleting the setup.
4. Install the selected version and restart Home Assistant. For updates retain the existing integration entry and Lovelace resource path. Refresh the browser if an old card is cached.
5. Check further updates under Settings → Updates or in Marketplace. A compatible published stable version supersedes pre-releases with the same version base (for example 0.5.0 supersedes 0.5.0-dev.* once published); switching from a later development base may be a downgrade and is not guaranteed safe.
6. Manual fallback: download the release asset `fritzbox_network_insight.zip`, extract into `config/custom_components/fritzbox_network_insight/` so that manifest.json is directly there, and restart Home Assistant. Back up the old component directory and configuration before replacing it.

### Candidate installation for testers

Use the artifact from the exact successful Release-branch Validate run; the outer Actions ZIP contains the integration ZIP. Install the inner archive manually on a test HA instance. It has the planned final version in the manifest but is not yet a published stable release. Do not remove the integration entry to test an update. Restore the backup if needed. Documentation links point to main, so they may not yet be updated until the release branch is merged.

### Verified installation

On 2026-12-01, Marketplace adopted an existing manually installed integration using 0.2.0-dev.1520 without removing its configuration or requesting new credentials. Update to 0.2.0-dev.1522 and manual feature-branch release flow were subsequently confirmed. These tests cover one installation. On 2026-12-03 Marketplace offered stable 0.2.0 over its recorded 0.2.0-dev.1623 installation; update completed and the Marketplace displayed 0.2.0 installed. Post-update restart/log verification and a separate fresh installation are not documented.

See the [official release guide](https://contributors.home-assistant.io/marketplace/guides/releases/) and [Marketplace documentation](https://www.home-assistant.io/integrations/marketplace/).

On 2026-12-05, Marketplace offered stable 0.3.0 over its recorded 0.3.0-dev.1922 installation. The maintainer confirmed the update and Home Assistant restart. A separate post-update Marketplace screenshot and filtered log check are not yet documented. The manually installed 0.3.0 candidate had already passed its practical test.

On 2026-12-06, the maintainer published 0.4.0 after successful main and manual release validation. Marketplace subsequently offered and displayed 0.4.0 installed, with the updated stable badge and README. The manually installed candidate had passed its restart, scheduler and card checks. A separate restart and log check after the Marketplace installation are not yet confirmed.

On 2026-12-07, stable 0.5.0 was published after successful candidate and main checks. GitHub latest release, non-draft/non-prerelease status, ZIP asset and matching immutable tag were verified. Marketplace discovery and installation of this published version remain to be confirmed separately.

On 2026-12-11, stable 0.6.0 was published at 09:39:01 UTC after maintainer-approved candidate testing, main validation and manual release validation (run 48755718887). GitHub latest confirms a regular published release with tag 0.6.0 at 2e871802f61eed92c2c2c178885897d39586f6c5 and uploaded integration ZIP (917683 bytes; SHA-256 69a032f7481ee6673059cb52a59cd43756ff1e5fb82af40fa0da52c035908495). Marketplace discovery, installation and restart of the published package remain to be confirmed separately.

On 2026-12-18, stable 0.7.0 was published at 19:27:33 UTC after candidate testing, approved main merge, main checks and manual Validate 50371213781. GitHub latest and tag 0.7.0 at 127a68cadbe12feab0ec26d0ac5843681ef45048 confirmed; the uploaded ZIP is 926686 bytes. Marketplace screenshots confirmed version 0.7.0 installed and the updated README including both network map screenshots. Filtered core logs supplied after the requested post-install restart were empty. This verifies one installation, not an independent clean install.

On 2026-12-19, stable 0.7.1 was published at 07:20:42 UTC after candidate testing, approved main merge, main checks and manual Validate 50459040364. GitHub latest and tag 0.7.1 at 1d36f243f9be295672f9222784cd71207fee4a14 confirmed; the uploaded ZIP is 927269 bytes (GitHub-reported SHA-256 d77f22cec871edaeca4b42d444d710eb119f922eb3840c10d2b3195907f85685). The manually installed candidate was tested with an empty integration-filtered core log and all three existing switches recognized. The maintainer then selected the published 0.7.1 in the Marketplace's alternative-version menu because refresh retained the previously recorded, higher 0.8.0-dev.2524 version. After the reported restart, Marketplace displayed 0.7.1 installed and configured, the Network Map showed the same seven infrastructure components, 66 end devices, all three switches online and no unassigned devices, and the integration-filtered core log was empty. Verified on the existing installation; not an independent clean install.

On 2026-12-22, stable 0.8.0 was published at 15:00:51 UTC after maintainer-approved candidate testing, main checks and manual Validate 51089079606. GitHub latest confirms a regular published release with tag 0.8.0 at 4b0d3a266fe4bfcc50a323f5c0ea7a08d3f40d41 and uploaded integration ZIP (938649 bytes; GitHub-reported SHA-256 9da17b9fcb99ccedb616ebadc17d8d35d8d6fccfc93d4f203335222980e06c65). The manually installed candidate showed the expected topology, DNS reachability and camera symbol after restart; filtered integration logs were empty. Marketplace discovery, installation and restart of the published package remain to be confirmed separately.

On 2026-12-22, stable 0.8.1 was published at 18:13:11 UTC after a successful candidate test, main validation and manual Validate 51132608085. GitHub latest confirms a regular published release with tag 0.8.1 at 157a8eb2fe59052b8f3dc20037e226fea79bb266 and integration ZIP (939033 bytes; GitHub-reported SHA-256 bfc47b239585fc80f0b36d664402441b92fabf49d01ff3fc6c761aa92a3c0879). The maintainer's candidate showed 0.8.1 on disk after restart, 74 devices, 7 infrastructure components, no unassigned devices, responsive DNS and an empty integration-filtered core log. The reporter of #139 was notified of the published update; their confirmation and Marketplace discovery/installation of the published package are pending.

On 2026-12-29, stable [0.9.0](https://github.com/arator68/fritzbox-network-insight/releases/tag/0.9.0) was published after candidate runtime acceptance on Home Assistant Core 2026.12.3 and 2026.12.4, successful main validation and manual Validate 2645. GitHub confirmed the Latest label and matching commit `c827ef5f058b12b1867856d832c0ed9282b54cc9`; the integration ZIP was attached in the draft editor. The Network Map and Network Center showed consistent topology and the filtered Core logs had no matching errors. Marketplace discovery and installation of the published package remain to be confirmed separately. See the [release checklist](RELEASE_CHECKLIST.md) and [PR #157](https://github.com/arator68/fritzbox-network-insight/pull/157) for evidence and limitations.

On 2027-01-01, stable [0.10.0](https://github.com/arator68/fritzbox-network-insight/releases/tag/0.10.0) was published at 14:33:14 UTC after maintainer practical acceptance, main checks and manual Validate 2695. GitHub latest confirms a regular release with tag 0.10.0 at `f59a580d96b8ab4de8ee93cae69c0c436b28ed3b` and the uploaded ZIP (1030522 bytes; GitHub-reported `sha256:406d21b8bb0fc8ca3ac4f8afdedf1ab247fc9cf96dae2f91276b88693a175c1b`). Screenshots showed the holographic topology and repeater detail views, working SG3428 port monitoring and an empty integration-filtered Core log. Marketplace discovery and installation of the published package remain to be confirmed separately. Issue #153 awaits reporter feedback. See the [release checklist](RELEASE_CHECKLIST.md) and [PR #167](https://github.com/arator68/fritzbox-network-insight/pull/167).
