# Standalone Network Insight Map (prototype)

This branch adds **only a Lovelace map**. It does not change topology calculations, discovery, sensors, or existing entity IDs.

## Resource

After installing this branch and restarting Home Assistant, add the following JavaScript module under Settings → Dashboards → Resources:

`/fritzbox_network_insight/fritz-network-insight-map-card.js`

Then add a manual card:

```yaml
type: custom:fritz-network-insight-map-card
design: lcars
height: 620
refresh_seconds: 60
```

If more than one FRITZ!Box configuration entry is present, set `entry_id` to select one.

## Data

The card reads the **existing** read-only service `fritzbox_network_insight.topology_view` using Home Assistant's websocket service response. It does not use truncated topology sensor attributes. The display only draws `confirmed_lan` edges with `physical_link_confirmed=true` and `mesh_wlan` edges with `evidence=avm_mesh`. Unassigned devices remain visible in a separate list; FDB reachability is never drawn as a physical cable.

## Limitations / testing

This is an **initial independent frontend implementation**, not a byte-for-byte port of the original 0.7.29 JS. The original styling inspired the LCARS/cyber themes; layout and interactions still need comparison against the uploaded reference. Browser integration and HA runtime tests are pending. Do not merge before a Home Assistant installation test.

## Current-device filtering (PR #48 update)

The existing read-only `topology_view` response now exposes the already-computed `known_host` flag from the internal graph. The card renders only `known_host: true` nodes and only links whose endpoints both occur in that current-host list. Saved LLDP/FDB-only identities are not shown as current devices. Component positions are grouped by reported device type; no graph traversal or physical topology inference runs in the frontend. The card does not remove Home Assistant device-registry entries or delete historical evidence.

## Optional holographic map layout

The existing card editor offers Classic (default) and Holographic / 3D independently of the card design. Optional YAML:

```yaml
map_layout: holographic
holographic_glow: true
holographic_grid: true
animate_connections: true
```

The isometric SVG symbols represent device categories, not exact hardware models. Connection animation is decorative, not a measured traffic rate. Existing backend relationships, details, zoom, and history are unchanged. The classic mode remains available for existing configurations.

The holographic overview also supports independent switches `holographic_legend`, `holographic_status`, `holographic_summary` and `holographic_traffic` (all default true). Status counts describe the last published device online observations. SNMP and AVM freshness use existing backend diagnostics; SNMP counts include configured enabled targets and the tooltip lists their outcomes. WAN session status comes from existing router observations and does not establish internet reachability. WAN throughput shows averaged measured receive/transmit rates in Mbit/s from the existing 60-second router measurement cycle (not aggregate LAN traffic or real-time measurements). Missing or stale rates remain unavailable. No additional card polling is performed.

In the holographic layout, a solid cyan line represents a backend-reported `medium: lan` and a dashed amber line represents `medium: wlan`, in both overview and component detail. Edges with missing or unknown medium are not drawn; device visibility and backend layout rows are unchanged. Evidence remains available in the link tooltip; a LAN line does not by itself prove direct physical cabling. Classic layout keeps its existing evidence-based styling.

### Responsive holografische Übersicht

Beim Öffnen der holografischen Übersicht wird die Karte automatisch eingepasst. Die vier optionalen Informationsfelder bleiben bei ausreichendem Platz in den Ecken. Wenn eine Überlagerung mit der Zeichnung oder anderen Feldern nicht sicher vermeidbar ist, werden stattdessen kompakte aufklappbare Bedienelemente an den vier Ecken der Karte angezeigt. Im kompakten Modus können alle vier Informationsfelder unabhängig voneinander geöffnet und geschlossen werden; mehrere dürfen gleichzeitig geöffnet sein. Der Öffnungszustand bleibt bei Datenaktualisierungen im kompakten Modus erhalten. Die manuelle Zoomsteuerung bleibt verfügbar. Die klassische Karte und die Backend-Topologie bleiben unverändert.

In der holografischen Komponentenansicht wird auch die Detailkarte beim Öffnen automatisch vollständig eingepasst. Bei sehr vielen Geräten kann die Schrift dadurch klein werden; manuelles Zoomen bleibt möglich. Gemeinsame Abschnitte der sichtbaren Verbindungspfade werden pro Verbindungsmedium nur einmal gezeichnet. Die einzelnen Backend-Verbindungen, ihre Tooltips und ihre Lichtimpulse bleiben erhalten.

Die holografische Detailansicht bewertet bei mehreren Reihen mögliche ausgewogene Spaltenzahlen anhand der verfügbaren Breite und Höhe. Maßgeblich sind die Schriftgröße nach Einpassung und die horizontale Flächennutzung; die mittlere Verbindungsgasse bleibt frei. Die klassische Detailansicht bleibt unverändert.

## Device icons / Gerätesymbole

The backend publishes a presentation-only `map_icon` and `map_icon_source` for each Network Center node. Both Classic and Holographic layouts render that symbol; an unclassified end device now uses a neutral network-device pictogram instead of a computer. Existing infrastructure icons and `kind`, topology, connectivity and entity IDs remain unchanged.

Icons use existing explicit device types or independently accepted Home Assistant registry model evidence. The first implementation covers selected NAS, printer/scanner, camera/hub, smart plug, power strip, energy meter, smart-home bridge, vacuum, TV and audio/media devices. Multi-purpose integrations require a matching model rule. A hostname, MAC vendor, unverified model or conflicting identity is not enough; unrecognised devices remain neutral. There are no additional network probes. Shelly Power Strip 4 Gen4 is recognised through its exact registry product name or one of the model IDs `S4PL-00416EU`, `S4PL-10416EU` and `S4PL-00415US` listed by [aioshelly](https://github.com/home-assistant-libs/aioshelly/blob/main/aioshelly/const.py).

Die Symbolwahl erfolgt ausschließlich im Backend. Unbekannte Endgeräte erhalten ein neutrales Symbol, keine Darstellung als PC. Unterstützte Gerätearten werden in beiden Layouts angezeigt. Die bisherigen Entitäten und die Netzwerktopologie bleiben unverändert. Modelle ohne eindeutige Zuordnung bleiben bis zur Erweiterung der Modellregeln neutral.

VeSync: if a VeSync entry is loaded, an isolated read-only adapter can use its existing `manager.devices` data (`mac_id`, `device_type`, `product_type`) to select icons for purifiers, humidifiers and air fryers. [VeSync in Home Assistant](https://github.com/home-assistant/core/tree/2026.12.0/homeassistant/components/vesync) does not publish MAC connections in its device registry. The adapter only matches complete unique MAC addresses to already discovered network hosts, respects existing trusted identity, rejects shared/sub-device MACs, and accesses no cloud or network services. `map_icon_source: vesync_runtime` identifies this fallback. No device metadata, classification, entity, status or topology changes result. If the optional runtime contract is unavailable or changes, the fallback supplies no evidence.

For VeSync troubleshooting, enable DEBUG logging for `custom_components.fritzbox_network_insight.discovery.vesync_map_identity` and `custom_components.fritzbox_network_insight.network_center_publication`. After the next snapshot, look for `VeSync map identity counters` and `VeSync map projection`. These report category/rejection counts and matching versus rendered counts, not account data, device names, model identifiers or MAC addresses. No additional entities or recorder attributes are created.

If the counters show accepted devices but no matched hosts, temporarily enable the dedicated local logger with the Home Assistant action below. Each subsequent snapshot logs the accepted VeSync category, model and normalized MAC address. The log does not include device names, account data, UUIDs or CIDs. Parent or root DEBUG logging alone never enables this additional output.

```yaml
action: logger.set_level
data:
  custom_components.fritzbox_network_insight.discovery.vesync_map_identity.mac_comparison: debug
```

Look for `VeSync MAC comparison` in the local Home Assistant log. MAC addresses are device identifiers; avoid publishing these logs publicly. After comparing them with the network device details, set this same logger back to `warning`. This diagnostic does not change matching, make additional requests, or create recorder data or entities.
