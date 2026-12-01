# Development releases / Marketplace

This repository is currently under development; there is no stable release yet. Do not install the older default branch as a substitute for a tested development release.

## Release workflow

- A push to `develop` runs the complete existing Validate workflow (Python, JavaScript, all regression tests, Hassfest). Only a successful validation of the current develop head publishes a GitHub **pre-release**. Superseded push runs do not publish outdated builds.
- For a practical test before merging a PR: open GitHub **Actions → Validate → Run workflow**, select the updated `feature/...` or `fix/...` branch containing this workflow, and run it manually. This runs the full validation first and publishes that branch's tested commit as a pre-release on success.
- A regular feature push, pull request event, tag, or main run never publishes a development release. Only this project's repository publishes; forks are excluded by the job condition.
- The release job has separate write permission. The validation job remains read-only. No personal token or extra repository secret is required.
- The version comes from the development manifest base and the Validate run number, e.g. `0.2.0-dev.1510`. A retry uses an additional run-attempt suffix. Tags point to the exact validated commit and are never moved. The release asset is `fritzbox_network_insight.zip`, with the generated version in its packaged manifest, all integration files, vendor data, card and translations. The source manifest is not modified, and the automatically generated GitHub source archives are not the installable versioned package.
- Every published development build is public and marked as a pre-release, never as the stable/latest release. A manually published feature build shares the same pre-release channel as develop, so testers may be offered that build until a newer pre-release is published. Check its branch and commit in the release notes before installing. Older releases remain selectable; no automatic deletion.
- Stable releases from main are a separate future task. The first regular release must use a version newer than the development versions it replaces.

## Install / update in Home Assistant

1. Use Home Assistant 2026.11 or later for the native Marketplace. Make a backup before adopting an existing manually installed integration into Marketplace. Do not delete the configured integration, devices or entities.
2. Open Settings → Marketplace → Add from link, enter `https://github.com/arator68/fritzbox-network-insight`, connect GitHub when prompted, and select integration if needed.
3. Enable the repository's Pre-release entity (Settings → Devices & services → Marketplace → repository device), then turn on the Pre-release switch. Choose a published development version. If the Marketplace cannot adopt the manually installed package or does not yet list a pre-release, stop and inspect the message rather than installing the old main branch or deleting the setup.
4. Install the selected pre-release through Marketplace and restart Home Assistant. The existing domain and entity identifiers are unchanged. The Lovelace resource continues to use the integration's existing static path; no separate dashboard-card repository is needed. Refresh the browser if an old card is cached.
5. Subsequent updates appear under Settings → Updates after the Marketplace refreshes repository metadata. The official automatic refresh interval for custom repositories is 48 hours; immediate refresh/installation of newly published builds must be verified in the actual UI.

The default branch contains the Marketplace metadata for discovery, not the current development runtime. See the [official release guide](https://contributors.home-assistant.io/marketplace/guides/releases/) and [Marketplace documentation](https://www.home-assistant.io/integrations/marketplace/).
