# FRITZ!Box Network Insight

[![Home Assistant Custom Integration](https://img.shields.io/badge/Home%20Assistant-Custom%20Integration-18BCF2?logo=homeassistant&logoColor=white)](https://www.home-assistant.io/)
[![Marketplace Custom Repository](https://img.shields.io/badge/Marketplace-Custom%20Repository-18BCF2)](https://github.com/arator68/fritzbox-network-insight/blob/develop/docs/MARKETPLACE_RELEASES.md)
[![Latest pre-release](https://img.shields.io/github/v/release/arator68/fritzbox-network-insight?include_prereleases&sort=semver&filter=*-dev.*&label=pre-release&color=orange)](https://github.com/arator68/fritzbox-network-insight/releases)
[![Validate develop](https://github.com/arator68/fritzbox-network-insight/actions/workflows/validate.yml/badge.svg?branch=develop&event=push)](https://github.com/arator68/fritzbox-network-insight/actions/workflows/validate.yml?query=branch%3Adevelop)
[![MIT License](https://img.shields.io/github/license/arator68/fritzbox-network-insight)](https://github.com/arator68/fritzbox-network-insight/blob/main/LICENSE)

A Home Assistant custom integration for FRITZ!Box networks, combining device discovery, network status, AVM Mesh topology and switch observations in one Network Center.

> **Development / pre-release:** the functionality described here belongs to the current development releases, not the older runtime on `main`. There is no stable release yet. Marketplace distribution, initial adoption of an existing installation, and a subsequent update have been verified in one Home Assistant installation. The manual feature-release flow has also been verified in one Home Assistant installation.

## Features

- **Device discovery and status:** TR-064 host discovery, MAC-based identity, IP addresses, DNS names, manufacturer/OUI data, device classification and status sensors.
- **Network topology:** AVM Mesh is the baseline. LLDP and SNMP/FDB observations refine the topology when supported by evidence. FDB reachability is kept distinct from a confirmed direct link. No manually defined topology links.
- **LAN information:** network partner, switch port, reported port speed, IF-MIB status, last-observed evidence and port history.
- **WLAN information:** signal strength, band, channel, channel width and reported data rates where available from AVM Mesh or repeater TR-064. LAN port speeds are not assigned to wireless clients.
- **Device identification:** supported Home Assistant device registry sources supplement known devices by matching network MAC addresses, without merging different devices or replacing authoritative protocol data. TP-Link Easy Smart switch discovery is also supported.
- **Additional presence evidence:** optional ICMP checks for all known devices or selected devices. A missing ping reply is not treated as proof that a device is offline.
- **Network Center:** searchable device overview, network map, network component groups, device detail dialogs and source-aware diagnostics. The frontend displays topology calculated by the integration.
- **Languages:** German and English configuration, card and entity translations.

Availability of individual measurements depends on the network equipment, supported protocols and configured access. Missing or ambiguous data is not invented.

## Installation and updates

### Home Assistant Marketplace (development pre-releases)

Requires Home Assistant 2026.11 or later for the native Marketplace.

1. Make a backup, especially when adopting an existing manually installed integration.
2. Open **Settings → Marketplace → Add from link** and enter this repository:

   `https://github.com/arator68/fritzbox-network-insight`

3. Connect GitHub if prompted. Enable the repository's **Pre-release** option and choose a published development version.
4. Install the selected version and restart Home Assistant. For a new installation, add **FRITZ!Box Network Insight** under **Settings → Devices & services → Add integration** and configure the FRITZ!Box address and an authorized TR-064 user.
5. Subsequent versions can be selected in Marketplace or under **Settings → Updates** after repository metadata is refreshed.

Do not delete an existing integration or its devices and entities when adopting Marketplace. If the repository cannot be added or no pre-release is offered, use the manual method below instead of installing the old default-branch runtime.

See the [Marketplace and development release guide](https://github.com/arator68/fritzbox-network-insight/blob/develop/docs/MARKETPLACE_RELEASES.md) for details and current limitations. This is a custom repository, not a claim of listing in the official Marketplace or HACS default catalog.

### Manual installation (fallback)

1. Select the desired [GitHub pre-release](https://github.com/arator68/fritzbox-network-insight/releases).
2. Download its asset `fritzbox_network_insight.zip` (not the generated Source code ZIP).
3. Extract the asset into `config/custom_components/fritzbox_network_insight/` so that `manifest.json` is directly inside that directory.
4. Restart Home Assistant and configure the integration if not already configured.

The release package includes the integration, card, translations and vendor data. The version in the packaged manifest matches the release tag.

Never share FRITZ!Box passwords, SNMP credentials or unredacted diagnostic logs.

## Configuration help

The options dialogs include localized explanations and direct chapter links in German and English. The help icon in the dialog header opens the [bilingual help page](docs/HELP.md). Read the configuration guide for repeater and SNMP setup, presence checks, topology sources and troubleshooting: [English](docs/CONFIGURATION.md) · [Deutsch](docs/CONFIGURATION.de.md).

## Network Center and network map

The Lovelace card is included with the integration. After installation and restart, add this JavaScript module under **Settings → Dashboards → Resources**, if it is not already registered:

```text
/fritzbox_network_insight/fritz-network-insight-map-card.js
```

Add the custom card to a dashboard:

```yaml
type: custom:fritz-network-insight-map-card
```

Select the appropriate integration instance in the card editor when necessary. The card uses the integration's read-only topology data; no independent topology inference is performed in the frontend.

## Development and quality checks

- `develop`: current tested development line; successful validation of the current head publishes a versioned GitHub pre-release.
- `feature/*` and `fix/*`: isolated changes, reviewed through pull requests to `develop`. Manual Validate runs can publish test pre-releases.
- `main`: protected default branch reserved for stable releases and public project metadata. No stable release has been published yet.

The [Validate workflow](https://github.com/arator68/fritzbox-network-insight/actions/workflows/validate.yml?query=branch%3Adevelop) runs Python compilation, JavaScript syntax checks, the complete regression test suite and Hassfest. New tests are discovered automatically.

Read the [development status](https://github.com/arator68/fritzbox-network-insight/blob/develop/docs/DEVELOPMENT_STATUS.md) for verified features, completed practical tests, limitations and remaining work.

## Language support and existing entity names

FRITZ!Box Network Insight uses Home Assistant's native entity translations. Entity names are resolved using the backend language when first registered; changing only the frontend language does not rename existing entities. Existing names and entity IDs are deliberately preserved so that dashboards and automations continue to work. Do not delete or recreate entities merely to test a language switch.

## License

This project is licensed under the MIT License. See [LICENSE](https://github.com/arator68/fritzbox-network-insight/blob/main/LICENSE).
