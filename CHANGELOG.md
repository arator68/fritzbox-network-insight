# Changelog

## 0.10.1 – Wired repeater LLDP identity correction

- Recognize an explicitly typed LLDP LAN port MAC when a known wired repeater/access point advertises a different, unregistered chassis MAC. Keep the existing exact chassis match first and the device MAC unchanged; never infer identity from names, vendors or MAC similarity.
- Preserve the original LLDP chassis and port identities and the verified match across observation storage. Resolve the specific conflicting AVM switch-parent report only when the independently matched LLDP port and the switch's observed FDB ingress corroborate the explicit mesh port; leave ambiguous or contradictory cases unresolved.
- Add seven regression tests covering the repeater case, persistent observations, conflicting evidence and identity safeguards. Existing regressions for virtual AVM segments (#153) and cascaded switches (#161) remain in place.
- Maintainer testing of 0.11.0-dev.2705 verified automatic recognition after restart, correct repeater switch port and speed, a separate FDB-reachable downstream switch, and the existing network map. No frontend or entity-ID changes, new dependencies or additional polling.
- Back up Home Assistant, update without removing the integration, and restart. See the [release checklist](docs/RELEASE_CHECKLIST.md).

## 0.10.0 – Embedded network map and more reliable switch topology

### Features
- Optional map-only mode embeds the network map in a dashboard card (with configurable height) using the existing renderer and navigation. The original Network Center and modal map remain available. Improve corner-panel placement in the embedded layout and provide translated configuration labels.

### Topology and switch monitoring
- Resolve switch attachments from verified LLDP/FDB observations even when AVM does not report the switch as a network component. Decode binary LLDP MAC addresses and bound LLDP and FDB table reads.
- Improve bridge-port mapping and recognition of reported TP-Link interface names; distinguish logical downstream attachments through cascaded SNMP switches from physical connections. Resolve LAN repeater uplinks independently from their downstream WLAN associations and avoid redundant upstream links where the evidence supports the corrected path.
- Recognize explicitly reported virtual AVM LAN segments and project logical paths through an independently identified switch only where the current observations uniquely support the association. Do not invent physical cabling, ports or identities.
- Add regression coverage for table reads, switch ports, cascaded topology, virtual segments and embedded map layouts. The reporter of #161 confirmed the corrected switch/repeater hierarchy, PS5 on port 1, and 28/8-port Switch Monitor displays using 0.10.0-dev.2685. The final develop build 0.10.0-dev.2687 passed Validate, HACS Validation and Codacy Security Scan.

### Updating and limitations
- Back up Home Assistant, retain the integration entry, registered devices, entities and dashboard resources, and restart Home Assistant after updating. Refresh browser assets if needed.
- Hardware and available observations limit topology resolution. Issue #153 (TL-SG105E and AVM virtual intermediate nodes) remains open pending independent confirmation; the candidate includes a regression-tested improvement, not a confirmed resolution on the reporter's hardware.
- No new dependencies or intentional entity-ID migration. See the [release checklist](docs/RELEASE_CHECKLIST.md) for the candidate validation and practical test status.

## 0.9.0 – Prioritized presence checks, WLAN corrections and seven languages

### Features
- Optional independent prioritized ICMP presence checks for up to eight MAC-selected devices at a configurable 2, 5, 10 or 15-second interval (default 5 seconds). Only verified positive replies can accelerate the existing status sensor's online transition; ordinary status resolution and offline detection remain authoritative. Disabled by default, with no new entities or full network scans.
- Add Dutch, Italian, French, Polish and Spanish alongside German and English in the integration, Network Center, Switch Monitor and Network Health cards. Native Home Assistant translations localize device-role and connection-evidence displays; existing registered entity names and entity IDs are retained.

### Fixes and maintenance
- Correct WLAN endpoint classification behind wired mesh repeaters using a fresh, unique, explicitly reported AVM WLAN association. Do not assign switch-port readings to verified WLAN endpoints. Preserve raw host-list transport and evidence for diagnostics.
- Restore missing WLAN signal indicators using a verified, current Mesh measurement when TR-064 has an unconfirmed zero reading. Preserve valid TR-064 measurements.
- Harden WLAN XML parsing with defusedxml (reject entity declarations and external references, enforce input limits) and record optional discovery failures at DEBUG level without credentials or raw payloads.
- Harden Marketplace ZIP packaging and add Codacy security scanning, translation completeness and regression checks.
- No speculative intermediate-switch topology fix is included; issue #153 is still under investigation.

### Important: device role state migration
The existing `*_connection_role` sensor retains its entity and unique ID, but its raw state is now language-neutral. Update automations, templates and Node-RED flows that compare the old raw strings:

| Previous state | New state |
| --- | --- |
| `Router` | `router` |
| `Switch` | `switch` |
| `Repeater` | `repeater` |
| `Access Point` | `access_point` |
| `Endgerät` | `end_device` |

The previous value remains available in the `legacy_state` attribute. Connection-evidence raw states are unchanged. Existing entity names are not renamed automatically when the UI language changes.

Back up Home Assistant, update the integration without deleting the existing entry and restart Home Assistant. See the [release checklist](docs/RELEASE_CHECKLIST.md).

## 0.8.1 – Device registry compatibility hotfix

- Fix the initial network scan failing with a ValueError when a Home Assistant device registry identifier contains more than two fields (issue #139). Continue processing valid registry evidence; only documented two-part MAC connections are accepted as identity evidence.
- Tolerate registry children without connection metadata and prevent unexpected identifier formats from authorizing automatic device cleanup. Existing shared-registry safeguards remain in place.
- No changes to authentication, entity IDs, topology, frontend cards, polling intervals or dependencies. Update and restart Home Assistant; no integration reinstallation is required.
- See the [release checklist](docs/RELEASE_CHECKLIST.md) for validation and practical test status.

## 0.8.0 – DNS monitoring and automatic device symbols

- Discover Home Assistant's configured DNS resolver endpoints from Supervisor DNS configuration or, without Supervisor, its own resolver configuration. Monitor supported plain IPv4/IPv6 DNS endpoints independently every five minutes, displaying response time and reachability in the Network Map and Network Health, including health history. Resolver symbols are separate from physical topology; hidden upstream resolvers and DNS usage by other clients are not inferred. A valid DNS response demonstrates endpoint responsiveness, not recursive resolution or internet access.
- Extend backend symbol selection with functional Home Assistant entity registry evidence from supported integrations and the same MAC-matched device. Recognize supported camera, vacuum, humidifier, explicitly typed media player, single-outlet and light roles without requiring a new model rule for every device. Keep explicit types and established model evidence ahead of this fallback; ambiguous or unsupported devices retain neutral symbols. The frontend consumes backend icon metadata and does not infer device categories.
- Improve TP-Link Easy Smart switch discovery and restoration of verified identity while background discovery completes; refresh Easy Smart-owned identity fields without overwriting stronger evidence. No manually defined topology links or local device addresses.
- Preserve existing devices, entity identifiers and topology evidence rules. DNS monitoring runs independently of the existing discovery and polling cadence. Add DNS, switch discovery, identity, map and health regression coverage; refresh English and German documentation.
- Restart Home Assistant after updating. See the [release checklist](docs/RELEASE_CHECKLIST.md) for validation and practical test scope.

## 0.7.1 – SNMP switch identification fallback

- Recognize otherwise unclassified switches using successful LLDP observations with multiple local ports and verified dynamic FDB learning across distinct active bridge ports and IF-MIB interfaces. Known conflicting roles block the fallback; the existing explicit switch-description path and its confidence remain unchanged.
- Keep manufacturer/model identification independent of switch classification. No additional SNMP requests, no changes to topology, entity identifiers, polling or frontend cards.
- The Zyxel GS1900-8 was confirmed working by the reporter of issue #131 with development version 0.8.0-dev.2524. Existing TP-Link SG3428, SG3210 and TL-SG1024DE were checked in the maintainer's installation; Network Map and managed Switch Monitor displays worked and filtered core logs showed no matching errors.
- Additional regression coverage for incomplete LLDP/FDB observations, conflicting roles and the existing explicit switch path. Classification is still evidence-based and cannot guarantee detection of every switch.
- Restart Home Assistant after updating. See the [release checklist](docs/RELEASE_CHECKLIST.md) for validation and practical test details.

## 0.7.0 – Individual network map device symbols

- Show device-specific category symbols in both Classic and Holographic map layouts. Unclassified devices use a neutral network-device pictogram instead of a computer; network infrastructure symbols retain their existing priority.
- Select symbols centrally in the backend from existing explicit device types or accepted Home Assistant device registry model evidence. Add narrow recognition rules for supported smart plugs (including Meross MSS305-UN), power strips, bridges, cameras, scanners, robot vacuums and other documented categories. Unknown or conflicting identity evidence does not justify a specific model icon.
- Show a simple π symbol for Raspberry Pi as a presentation-only fallback using an existing verified IEEE MAC vendor match. This does not identify a particular hardware model.
- Preserve topology calculation, device classification, entity identifiers, Recorder behavior and polling; no new dependencies or network queries. The map receives presentation-only icon metadata.
- Update setup documentation and screenshots in both languages; the integration is listed in the official HACS default catalog.
- Restart Home Assistant after updating. Refresh cached frontend assets if necessary. See the release checklist for validation and practical test status.

## 0.6.2 – TR-064 authentication handling

- Stop background repeater polling when TR-064 credentials are rejected. Persist the suspension across Home Assistant restarts, while other configured repeaters continue to be monitored.
- Report rejected repeater credentials through a localized Home Assistant repair issue. Associate the issue with the config entry where supported; retain the global repair on older Home Assistant versions. Changing the affected repeater settings clears the suspension and repair.
- Propagate authentication and security errors from router metrics, including fallback calls, and trigger Home Assistant's existing reauthentication flow. Unsupported optional actions remain non-fatal.
- Update the English and German installation guides to lead with Marketplace search, retaining the custom repository fallback until the integration is listed.
- Add regression coverage for authentication failure propagation, repeater isolation, restart persistence, recovery, repair association and router reauthentication. Practical tests verified repeater suspension and recovery, repair visibility, router authentication error reporting and restoration of the original credentials.
- No changes to entity identifiers, topology calculation, SNMP scheduling or frontend cards. Restart Home Assistant after updating.

## 0.6.1 – Automatic Lovelace card resources

- Automatically register Network Map, Switch Monitor and Network Health JavaScript modules in Lovelace storage mode on integration setup, including after updates and restarts.
- Preserve existing module resources and cache-busting URLs; skip YAML-managed resources. YAML users still configure resources manually.
- Track automatically created resource IDs and remove only matching owned entries when the integration is removed. Reloading does not remove resources.
- No changes to network discovery, entities, monitoring or dashboard layouts. Restart Home Assistant after updating. Automatic registration of all three missing resources was verified in Home Assistant; removal and YAML behavior have not been independently runtime-tested.

## 0.6.0 – Holographic network map, WAN status and Recorder improvements

- Optional holographic network map alongside the unchanged Classic layout: isometric device-category symbols, independently configurable legend, status, summary and traffic panels, automatic overview and detail fitting, responsive collapsible panels and manual zoom.
- Distinguish reported LAN and WLAN links; omit unknown media in holographic mode and preserve evidence tooltips. Efficient transform-based connection animation, optional static glow and merged shared path segments reduce rendering work. Animation is decorative, not a traffic measurement.
- Display infrastructure reachability, SNMP target counts and results, AVM freshness, WAN session status and measured WAN throughput using existing backend observations. WAN rates use averaged AVM utilization series from GetCommonLinkProperties in byte/s, with legacy fallback when necessary. Missing or stale values remain unavailable; WAN session status does not prove internet reachability. Existing refresh cadence is retained.
- Refine backend connection and device-detail evidence, including uniquely supported wired FDB refinement when interface type is missing but current Mesh LAN evidence is unambiguous. Preserve conservative MAC-based identity and topology rules.
- Exclude wlan_details, ha_registry and registry_identity_sources from new Recorder history of host status attributes while retaining live diagnostics and existing entities. Existing history follows normal retention.
- German and English interface and setup documentation updated; no dependency changes.

### Updating and limitations
- Back up Home Assistant and preserve integration configuration, entity registry and dashboard resources. Restart after update; refresh cached card assets if necessary. 0.6.0 supersedes 0.6.0-dev.* when published.
- WAN throughput is an averaged observation with a 60-second router refresh and existing publication cadence, not real-time traffic. Device-specific icons and faster WAN refresh are deferred. SNMP and AVM data depend on device support; missing data are not inferred.
- Historical raw diagnostic attributes listed above will no longer be newly recorded; custom dashboards relying on their history may be affected. Live attributes remain available. See release checklist for practical verification and remaining limitations.

## 0.5.0 – Switch resources, flexible card layout and WLAN health

- Add read-only SNMPv3 system-resource diagnostics for standard MIBs and a verified TP-Link enterprise provider; preserve reported indices and raw observations. Temperature remains diagnostic-only.
- Optional per-switch CPU/RAM sensors with standard MIBs preferred, vendor fallback for missing categories, shared low-priority SNMP scheduler and a five-minute polling interval. TP-Link periodic monitoring uses the five-minute CPU average and RAM; shorter CPU windows remain in manual diagnostics.
- Switch Monitor: optional compact system-resource display and independently reorderable/showable sections in the bilingual visual editor. Existing configurations retain their layout. Hidden history starts no extra card history requests; central monitoring is unchanged.
- Network Health: treat 0% Wi-Fi signal without a positive current link rate from the same source and timestamp as unassessable; preserve raw observations and do not fall back to older Mesh readings. Network Center and Network Health share signal selection: a fresh observation from an explicitly MAC/IP-matched Mesh peer repeater takes priority over conflicting router measurements; each repeater retains its own observation timestamp. End existing weak-Wi-Fi episodes on explicit offline evidence with a distinct localized end reason; missing evidence remains unconfirmed.


### Updating and limitations
- Back up Home Assistant, retain the integration entry, entity registry and dashboard resources; restart after updating and refresh cached card assets if necessary. 0.5.0 supersedes 0.5.0-dev.*. Only previously created TP-Link short-window resource sensors from development builds are disabled, not deleted.
- Resource monitoring is off by default. CPU/RAM availability depends on actual readable MIB data; TP-Link SG3428 and SG3210 were tested. Other devices are not guaranteed compatible. Temperature, fan and voltage are not published as monitoring sensors.
- Individual development features were practically tested; combined release-candidate checks are tracked in the release checklist. Long-duration resource scheduler and Recorder verification, and practical explicit offline termination of an already active WLAN warning, are not yet fully documented. No performance refactor or dependency update in this release.

## 0.4.0 – Central SNMP scheduler and Switch Monitor improvements

- Fix switch presence resolution: successful independent SNMP switch monitoring now contributes a separate, bounded 120-second reachability observation. Retain the original TR-064 inactivity flag, prefer verified current evidence, and never renew on deferred or failed measurements. A confirmed newer wired-port loss still retires older evidence. No additional queries or entities.
- Add an administrator-only Clear history button to Network Health with confirmation, entry-scoped deletion of resolved episodes, immediate verified persistence, and retention of active/unconfirmed episodes.
- Coordinate periodic and explicit SNMP operations through a common scheduler; fixed-rate monitoring/topology cadence, bounded admission and real-worker draining, independent RMON port cache and scheduler diagnostics. Preserve existing source intervals and evidence rules.

- Extend the existing scheduler diagnostic with per-kind counters, maximum wait times and last non-successful outcome; no new entities or polling changes.
- Show the existing localized LLDP/FDB device information in selected port details, including on touchscreens; preserve mouse tooltips and evidence distinctions.
- Compact responsive port tiles (maximum 80 CSS px), default column cap 24; existing explicit column settings, height and LED behavior remain.

### Updating and limitations
- Back up Home Assistant; retain the configuration entry, devices, entities and dashboard resources. Restart after updating; refresh cached card assets if necessary. 0.4.0 supersedes 0.4.0-dev.*.
- Development candidate verified overnight (10 h 02 min, 3431/3431 started groups successful), per-kind diagnostics and combined startup verified; desktop/tablet card tests confirmed on one installation. Dedicated real integration reload, injected fault, separate clean install and exhaustive entity-ID comparison are not documented. Scheduler queue expiry is not a network failure; RMON sampling intervals can vary. See the release checklist.
- Existing hardware-dependent data availability, conservative topology rules and SNMPv3-only configuration remain. The upstream PySNMP AES-CFB deprecation warning remains a separate dependency issue; no dependency change in this release.

## 0.3.0 – Switch Monitor and Network Health

### Added
- Dedicated read-only Switch Monitor Lovelace card with visual configuration, switch selection by MAC, observed physical port grid, link speed and status, traffic and utilization bars, port details and optional traffic LED animation.
- Home Assistant Recorder history with separate RX/TX rates, plus centrally collected RMON history where active controls and valid samples are available. RMON minimum rates are not exact throughput or separate RX/TX measurements; missing intervals remain gaps.
- Port tooltips with last observed LLDP neighbors and separately identified FDB-reachable devices. Compact count for additional reachable devices behind a single LLDP neighbor; no inferred direct cabling.
- Read-only Network Health card with independent overview/detail options for infrastructure reachability, query results, weak WLAN signals, port errors/discards, data freshness, link stability, reported topology conflicts and sustained RMON utilization.
- Entry-scoped persistent warning history with detected, unconfirmed and resolved states, original details and interruption-aware duration. At most 500 retained episodes, newest 50 displayed.
- Full localized timestamps in both new cards, including year, profile date/clock format and local/server time zone.

### Improved
- Retain bounded last valid port observations and SNMP-agent uptime during explicitly deferred monitoring; display original measurement time and a non-current notice, suppress animated activity for deferred samples. Failed or expired measurements do not show retained values as current.
- Responsive desktop/tablet card rendering, stable history tabs and visual configuration; passive subscriptions reuse existing backend data.
- Updated German/English documentation, help links and 13 anonymized practical screenshots.
- Marketplace metadata and independent HACS validation with no ignored checks. Stable candidate artifact upload uses the Node.js 24 action.

### Updating and limitations
- Back up Home Assistant before updating. Keep the existing integration entry, devices, entities and dashboard resources. Restart after installing the integration ZIP; refresh the browser if old card assets remain cached. 0.3.0 supersedes 0.3.0-dev.*.
- Add the optional new cards using their documented JavaScript resources and visual editors. Existing Network Center remains available.
- Practical development tests used one Home Assistant installation, including TP-Link SG3428 and SG3210. Independent clean installation and a dedicated 24-hour final-candidate run are not documented. Deferred uptime is regression-tested; direct HA visual confirmation of that specific deferred state remains outstanding.
- Hardware-dependent data availability, conservative topology evidence rules and SNMPv3-only configuration remain. No vendor-specific CPU/RAM/temperature metrics, no guaranteed complete topology and no fabricated measurements.
- Public Marketplace catalog listing is not yet established; installation via the custom repository remains supported.

## 0.2.0 – first regular release

- Local FRITZ!Box TR-064 device discovery, MAC-based identity, status and router metrics.
- AVM Mesh based network topology refined by evidence from LLDP and SNMP; searchable Network Center, map and device detail dialogs.
- LAN and WLAN observations, optional ICMP and targeted LAN-port presence checks, supported Home Assistant registry enrichment and TP-Link Easy Smart discovery.
- SNMPv3 managed-switch monitoring with one regular status entity per interface, traffic rates, utilization, counters, speed, duplex and separate agent uptime.
- Conservative automatic removal of confirmed absent devices and migration of redundant default switch entities. Existing customized legacy entities are protected.
- German/English UI, configuration help, illustrated documentation and versioned Marketplace ZIP packages.
- Release preparation: native credential reauthentication/reconfiguration, masked password fields, less verbose raw host logging, complete service and storage cleanup; modern DeviceInfo construction, reload ownership and exclusion of the large live device list from Recorder history.

- Two-phase startup with measured setup and follow-up diagnostics; optional enrichment continues after initial setup without changing polling intervals.
- Home Assistant registry API compatibility, Recorder exclusions for large diagnostic attributes, and preservation of existing WLAN entities across missing measurements and reloads. New WLAN measurement entities require actual observations; missing values are not fabricated.
- Reuse per-device connection projections across sensor reads within each published coordinator snapshot, including manual discovery; unchanged topology rules.

Known limitations: hardware-dependent data availability; no guaranteed full physical topology; SNMPv1/v2c not configured; no vendor-specific CPU/RAM/temperature metrics yet. Switch attributes do not create independent long-term statistics. Direct references to retired development-only rate sensors need manual migration. Only tested hardware is explicitly claimed in the documentation.
