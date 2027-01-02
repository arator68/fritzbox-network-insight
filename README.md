# FRITZ!Box Network Insight

[![Home Assistant Custom Integration](https://img.shields.io/badge/Home%20Assistant-Custom%20Integration-18BCF2?logo=homeassistant&logoColor=white)](https://www.home-assistant.io/)
[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://hacs.xyz/)
[![Latest stable release](https://img.shields.io/github/v/release/arator68/fritzbox-network-insight?label=stable&sort=semver)](https://github.com/arator68/fritzbox-network-insight/releases/latest)
[![Latest pre-release](https://img.shields.io/github/v/release/arator68/fritzbox-network-insight?include_prereleases&sort=semver&filter=*-dev.*&label=pre-release&color=orange)](https://github.com/arator68/fritzbox-network-insight/releases)
[![Downloads](https://img.shields.io/github/downloads/arator68/fritzbox-network-insight/total)](https://github.com/arator68/fritzbox-network-insight/releases)
[![Validate develop](https://github.com/arator68/fritzbox-network-insight/actions/workflows/validate.yml/badge.svg?branch=develop&event=push)](https://github.com/arator68/fritzbox-network-insight/actions/workflows/validate.yml?query=branch%3Adevelop)
[![MIT License](https://img.shields.io/github/license/arator68/fritzbox-network-insight)](https://github.com/arator68/fritzbox-network-insight/blob/main/LICENSE)


**English** · [Deutsch](README.de.md)

**Your home network at a glance – devices, connections and network quality directly in Home Assistant.**

FRITZ!Box Network Insight is a free, open-source custom integration that combines the device information from your FRITZ!Box with additional network observations in one Network Center. See which devices are known, whether they are reachable, how they are connected and which technical details are available, without constantly switching between network device interfaces.

**Community:** Ask questions, share ideas and showcase your network or dashboard in [GitHub Discussions](https://github.com/arator68/fritzbox-network-insight/discussions). Please use [Issues](https://github.com/arator68/fritzbox-network-insight/issues) for reproducible bugs. English and German are welcome.

> **Release channels:** prefer the latest published regular release for everyday use. This documentation describes version 0.10.1. The `develop` branch may contain newer experimental features. Marketplace distribution, adoption of an existing installation, subsequent updates and manual feature releases have been verified in one Home Assistant installation. Screenshots are from practical tests, with local names and addresses anonymized; the example interface is in German.

## Network Center – your network at a glance

![Network Center with device overview, network components and offline devices](docs/images/network-center.png)

The included Lovelace card displays known devices, online/offline counts, network components and connections. Search or filter by device name, IP address or MAC address, expand network component groups, open the network map and inspect individual devices in detail dialogs.

### Optional holographic network map

![Holographic network map with router, repeaters, switches, LAN and WLAN links, and network status panels (anonymized)](docs/images/network-map-holographic.webp)

Choose Holographic / 3D or retain Classic in the visual card editor. The map offers responsive automatic fitting, optional glow and decorative connection animation, and four configurable information panels. Network status shows infrastructure reachability, SNMP results, AVM freshness and WAN session status; WAN throughput is measured and averaged, not real-time. See the [map setup guide](docs/NETWORK_MAP_CARD_SETUP.md).

**Individual device symbols:** Both map layouts display supported device categories such as robot vacuums, power strips, cameras and smart plugs. A verified Raspberry Pi MAC vendor can select a simple π symbol when there is no more specific or conflicting identity evidence. Devices without a reliable category retain a neutral symbol. Since 0.8.0, the backend can also select symbols from supported functional Home Assistant entity types (such as cameras, robot vacuums and humidifiers), provided they belong to the same MAC-matched device and trusted integration. Explicit device types and established model evidence take priority; ambiguous evidence stays neutral. No hardcoded local device names or IP addresses are required.

![Distinct endpoint symbols in the holographic network map (anonymized)](docs/images/network-map-device-icons.webp)

## Automatic device discovery and status

- Local FRITZ!Box TR-064 discovery and stable MAC-based identity, even when an IP address or device name changes.
- IP address, DNS name, manufacturer/OUI, device type, model and hardware/firmware details where available.
- Online, offline, unknown and not-found states. Optional ICMP checks supplement router information; a missing ping alone does not prove a device is offline.
- Optional prioritized ICMP checks for up to eight devices can accelerate verified online transitions without changing offline detection.
- Supported Home Assistant device registry sources (for example Shelly, Tapo, Meross LAN and Dreame) supplement known devices by matching MAC addresses without replacing authoritative observations. TP-Link Easy Smart switch discovery is also supported.
- Automatic cleanup of permanently removed devices, only after three consecutive successful scans and confirmed MAC absence. Normally powered-off devices are retained.

## Network topology, LAN and WLAN

AVM Mesh is the baseline. LLDP can prove a direct neighbor; SNMP forwarding databases (FDB) provide reachability through switch ports, not necessarily a direct cable connection. The integration resolves topology centrally and the card displays it. No manually defined topology links.

### LAN devices

![LAN device details with reported connection and link speed](docs/images/lan-details.png)

Depending on the available sources, the integration displays the network partner, switch port, reported link speed, IF-MIB status, last-observed evidence and port history. An optional LAN port presence check is available for suitable, directly wired devices without alternate network paths. Unmanaged switches cannot be inspected at individual port level.

### WLAN devices

![Wireless device details with signal strength, channel, frequency band and link rates](docs/images/wlan-details.png)

View signal strength in dBm, frequency band, channel, channel width and reported RX/TX link rates where AVM Mesh or compatible repeater TR-064 data is available. Link rates are not measured traffic throughput. LAN port speeds are never assigned to wireless clients. Compatible repeaters can be configured individually.

## Managed switches – detailed monitoring with fewer entities

![Compact SG3428 port list with link status](docs/images/switch-ports.png)

Known devices identified as switches with configured SNMPv3 access can be monitored using standard IF-MIB, EtherLike-MIB and SNMPv2-MIB data. A separate polling cycle normally runs every 60 seconds; actual measurement intervals may be longer. Each reported interface normally has one status entity containing its measurements as attributes, plus a separate SNMP-agent uptime entity per switch. Customized legacy entities may be preserved.

| Measurement | What it tells you |
| --- | --- |
| Link status, speed, duplex | Interface condition |
| RX/TX traffic rate (Mbit/s) | Average traffic from successive valid 64-bit counter samples |
| RX/TX utilization (%) | Traffic rate relative to reported interface speed |
| Received/sent bytes | Observed cumulative counters |
| Errors, discards, CRC/FCS | Possible transmission or port problems |
| SNMP-agent uptime | Time since the management subsystem initialized |

Physical ports are named compactly only when the evidence is sufficient; logical interfaces remain separate. Port measurements describe the interface, not necessarily an individual connected device. Missing or invalid rate inputs do not produce invented rates. A locally deferred poll may retain the last valid measurement for a bounded time with its original timestamp.

The TP-Link SG3428 and SG3210 have been tested in practice with the 0.3.0 development builds. Other compatible managed switches may work without manufacturer-specific code, but are not individually verified. Availability of measurements depends on the device and supported MIBs.

## Switch Monitor and Network Health

Both cards were introduced in version 0.3.0 and can be added independently to a dashboard. Version 0.4.0 adds touch-accessible LLDP/FDB port details, compact port tiles, safe clearing of resolved health episodes, centralized SNMP scheduling and per-kind diagnostics. Version 0.5.0 adds optional CPU/RAM monitoring, rearrangeable/hideable card sections and shared source-aware WLAN signal selection for Network Center and Network Health.

### Switch Monitor

![Switch Monitor with port grid, traffic, port details and RMON history](docs/images/switch-monitor-sg3428.png)

View physical ports, last observed LLDP neighbors and FDB reachability, RX/TX rates, port details and Recorder or RMON history. Deferred SNMP polls retain bounded last-valid port observations with a visible notice. Enable optional system resources for supported switches and customize the section order and visibility in the visual editor.

[Switch Monitor setup and practical examples (SG3428 and SG3210)](docs/SWITCH_MONITOR_CARD.md)

### Network Health

![Network Health summary tiles](docs/images/health-overview.png)

A read-only overview of infrastructure reachability, data-source results, Wi-Fi signal quality, port errors, data freshness, link stability, reported topology conflicts, sustained RMON utilization and persistent warning history. Configure overview tiles and details independently.

[Network Health setup, interpretation and illustrated details](docs/NETWORK_HEALTH_CARD.md)

### Router Monitor (development)

Read-only router overview: WAN session and measured throughput, reported
L2 bandwidth, synchronization and capacity, DSL line values, observed error
activity, optional total counters, connection details and a 60-minute
throughput chart. Uses the independent router metrics
cycle without additional router queries.

[Router Monitor setup and measured values](docs/ROUTER_MONITOR_CARD.md)

## What you get in Home Assistant

- Devices and status entities with technical attributes, plus additional relevant sensors where supported.
- Included Lovelace Network Center, network map and device detail dialogs.
- Configuration of repeaters, SNMPv3 devices, optional ICMP and targeted LAN port presence checks.
- Read-only diagnostic actions for topology, device information and switch measurements.
- Configuration, card and entity translations in German, English, Dutch, Italian, French, Polish and Spanish.

Use entities and attributes in dashboards, templates and automations. Individual attributes do not automatically create independent Home Assistant long-term statistics. Device polling is local, with no additional cloud monitoring service; the integration does not modify switch configuration.

## Requirements and limitations

A locally reachable FRITZ!Box with enabled TR-064 access and an authorized user is required. Additional sources are optional. Switch monitoring requires a compatible switch with a local read-only SNMPv3 user using authentication and encryption (authPriv). SNMPv1/v2c is not configured by the current integration.

The integration does not guarantee a complete physical topology, complete device information or uninterrupted measurements for every device. Unmanaged switches remain a blind spot at port level. Optional CPU and RAM sensors are available only when supported by readable standard or verified vendor MIBs. TP-Link SG3428 and SG3210 were tested. Temperature remains diagnostic-only; other hardware sensors are not published. The Switch Monitor displays only observed physical interfaces.

## Installation and updates

### Home Assistant Marketplace

FRITZ!Box Network Insight is listed in the [HACS default catalog](https://github.com/hacs/default/pull/15686). No custom repository or manual repository URL is required. The native Marketplace requires Home Assistant 2026.11 or later; installations using HACS can also search its default catalog.

1. Make a backup, especially when adopting an existing manually installed integration.
2. Open **Settings → Marketplace** (or **HACS**) and search for **FRITZ!Box Network Insight**. Select the integration from the search results.

3. Connect GitHub if prompted. For normal use, leave **Include pre-releases** disabled and select the published regular release. Enable pre-releases only if you deliberately want to test a development build.
4. Install the selected version and restart Home Assistant. For a new installation, add **FRITZ!Box Network Insight** under **Settings → Devices & services → Add integration** and configure the FRITZ!Box address and an authorized TR-064 user.
5. Subsequent versions can be selected in Marketplace or under **Settings → Updates** after repository metadata is refreshed.

Do not delete an existing integration or its devices and entities when adopting Marketplace. If the integration is not yet visible, refresh the catalog and try again. If no suitable published release is offered, inspect the repository information and use the manual method below if an appropriate release asset exists. Do not install an arbitrary source snapshot.

See the [Marketplace and release guide](https://github.com/arator68/fritzbox-network-insight/blob/main/docs/MARKETPLACE_RELEASES.md) for details and current limitations.

### Manual installation (fallback)

1. Select the desired [GitHub release](https://github.com/arator68/fritzbox-network-insight/releases).
2. Download its asset `fritzbox_network_insight.zip` (not the generated Source code ZIP).
3. Extract the asset into `config/custom_components/fritzbox_network_insight/` so that `manifest.json` is directly inside that directory.
4. Restart Home Assistant and configure the integration if not already configured.

The release package includes the integration, card, translations and vendor data. The version in the packaged manifest matches the release tag.

Never share FRITZ!Box passwords, SNMP credentials or unredacted diagnostic logs.

Before updating from a development version, create a backup, keep the existing config entry, and select a compatible regular version. The final version 0.5.0 is newer than 0.5.0-dev.*. Do not assume a downgrade from later development versions is safe. See [CHANGELOG](CHANGELOG.md) for migration notes.

## Configuration help

The options dialogs include localized explanations and direct chapter links in German and English. The help icon in the dialog header opens the [bilingual help page](docs/HELP.md). Read the configuration guide for repeater and SNMP setup, presence checks, topology sources and troubleshooting: [English](docs/CONFIGURATION.md) · [Deutsch](docs/CONFIGURATION.de.md).

## Network Center and network map

**DNS monitoring:** Configured HA DNS resolver endpoints are shown as separate service symbols in the map (no topology link). The backend tests plain IPv4/IPv6 DNS every five minutes and publishes measured response time and reachability (non-recursive PTR query of the resolver itself; no public test domain) to the map and Network Health. A valid negative DNS response also demonstrates that the endpoint responds; this is not a test of recursive resolution or internet reachability. The display is about HA's configuration, not DNS usage by other devices. Supervisor-managed installations use Supervisor DNS configuration; installations without Supervisor use the nameservers from HA's own `/etc/resolv.conf`. Loopback resolver/proxy endpoints are labeled separately; hidden upstream servers are not inferred. Unsupported transports are not tested.

The Lovelace card is included with the integration. After installation and restart, add this JavaScript module under **Settings → Dashboards → Resources**, if it is not already registered:

```text
/fritzbox_network_insight/fritz-network-insight-map-card.js
```

Add the custom card to a dashboard:

```yaml
type: custom:fritz-network-insight-map-card
```

Select the appropriate integration instance in the card editor when necessary. The card uses the integration's read-only topology data; no independent topology inference is performed in the frontend.

In the visual editor, use **Display mode** to choose the existing Network Center or **Network map only**. Map mode displays the topology directly on the dashboard with zoom, fit, component navigation and device details. The map height is configurable from 300 to 1200 px (default: 620 px). Both map layouts and all existing holographic options remain available. Existing cards keep the Network Center view unless explicitly changed.

Use **Infrastructure / All devices** in the network map toolbar to switch between the original component overview and the full backend-provided network. The full view includes unassigned and offline devices without inventing their connections; offline devices can be hidden. Drag the map background, use the mouse wheel to zoom, use smooth touchpad scrolling to pan, or pinch with two fingers; individual touchscreens support one-finger dragging and two-finger pinch zoom. The toolbar also includes fit, device search by name/IP/MAC, a minimap and full screen where the browser supports it. Search results center a device; click its symbol for details. Zoom and scroll stay fixed across data updates unless the map's actual topology changes. Animated connection pulses are disabled only in the full view to reduce rendering load. Input hardware and browser wheel events can differ; the zoom buttons are always available.

```yaml
type: custom:fritz-network-insight-map-card
display_mode: map
map_layout: holographic
height: 620
```

The optional [Switch Monitor](docs/SWITCH_MONITOR_CARD.md) and [Network Health](docs/NETWORK_HEALTH_CARD.md) guides explain their additional dashboard resources and visual editors.

## Development and quality checks

- `develop`: current tested development line; successful validation of the current head publishes a versioned GitHub pre-release.
- `feature/*` and `fix/*`: isolated changes, reviewed through pull requests to `develop`. Manual Validate runs can publish test pre-releases.
- `release/*`: frozen release candidates with full validation and installable CI artifacts; no automatic public release.
- `main`: protected default branch for stable releases and public project metadata. Stable release drafts are prepared only by explicitly requested, validated workflows and require approval before publication.

The [Validate workflow](https://github.com/arator68/fritzbox-network-insight/actions/workflows/validate.yml?query=branch%3Adevelop) runs Python compilation, JavaScript syntax checks, the complete regression test suite and Hassfest. New tests are discovered automatically. The independent HACS Validation workflow checks Marketplace metadata without ignored checks.

Read the [development status](https://github.com/arator68/fritzbox-network-insight/blob/develop/docs/DEVELOPMENT_STATUS.md) for verified features, completed practical tests, limitations and remaining work.

## Language support and existing entity names

The integration and its cards support German (`de`), English (`en`), Dutch (`nl`), Italian (`it`), French (`fr`), Polish (`pl`) and Spanish (`es`). Documentation is available in English and German; the additional languages link to the English documentation.

FRITZ!Box Network Insight uses Home Assistant's native entity translations. Entity names are resolved using the backend language when first registered; changing only the frontend language does not rename existing entities. Existing names and entity IDs are deliberately preserved so that dashboards and automations continue to work. Do not delete or recreate entities merely to test a language switch.

**Device role – raw state change:** The display is translated; the `*_connection_role` sensor now reports the language-neutral states `router`, `switch`, `repeater`, `access_point`, and `end_device` instead of `Router`, `Switch`, `Repeater`, `Access Point`, and `Endgerät`. The previous string remains available in the `legacy_state` attribute. Automations or templates comparing the raw role state must be updated accordingly. Entity ID, unique ID, and network classification remain unchanged. Connection evidence retains its existing raw states.

## License

This project is licensed under the MIT License. See [LICENSE](https://github.com/arator68/fritzbox-network-insight/blob/main/LICENSE). Independent community project; not an official AVM or TP-Link integration.
