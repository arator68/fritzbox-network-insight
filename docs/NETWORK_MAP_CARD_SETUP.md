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

Icons use existing explicit device types, independently accepted Home Assistant registry model evidence, or verified functional entity roles. The first implementation covers selected NAS, printer/scanner, camera/hub, smart plug, power strip, energy meter, smart-home bridge, vacuum, TV and audio/media devices. Existing specific model matches retain precedence. When a model has no matching rule, a functional Home Assistant entity on the same MAC-matched device and owning trusted config entry can supply a presentation-only role (source: `ha_registry_entities`). Camera, vacuum, humidifier, explicitly typed media player, single outlet and dedicated Hue/WLED light entities are supported. Diagnostic, disabled, unrelated and conflicting entries do not select a symbol. In particular a camera registered through a hub must have its own network MAC and camera entity; child roles are not inherited by the hub. No entity is polled or created. A hostname, unverified model or conflicting identity is not enough; unrecognised devices remain neutral. Raspberry Pi is a narrow exception for presentation only: an existing matched IEEE MAC-owner result (`Raspberry Pi Foundation`, `Raspberry Pi Trading Ltd` or `Raspberry Pi (Trading) Ltd`) selects a simple π symbol only when no explicit type or accepted registry symbol takes precedence and there is no conflicting identity. The prefix owner is not proof of the exact device model. There are no additional network probes. Shelly Power Strip 4 Gen4 is recognised through its exact registry product name or one of the model IDs `S4PL-00416EU`, `S4PL-10416EU` and `S4PL-00415US` listed by [aioshelly](https://github.com/home-assistant-libs/aioshelly/blob/main/aioshelly/const.py).

Meross MSH300HK-UN is recognised as a smart-home hub and MSS305-UN as a smart plug only from their accepted `meross_lan` registry models `msh300hk-un` and `mss305-un`. The Xiaomi air fryer is recognised from the accepted `xiaomi_miot` model `xiaomi.fryer.maf65`.

Die Symbolwahl erfolgt ausschließlich im Backend. Unbekannte Endgeräte erhalten ein neutrales Symbol, keine Darstellung als PC. Unterstützte Gerätearten werden in beiden Layouts angezeigt. Die bisherigen Entitäten und die Netzwerktopologie bleiben unverändert. Bei unbekannten Modellen kann eine eindeutige funktionale HA-Entität am zur MAC-Adresse passenden Registry-Gerät und zum selben vertrauenswürdigen Konfigurationseintrag das Symbol liefern (Quelle: `ha_registry_entities`). Explizite Typen und bestehende Modellregeln haben Vorrang. Widersprüche, deaktivierte oder fremde Entitäten bleiben unberücksichtigt; ein Hub übernimmt niemals die Rolle seiner Kindgeräte. Das Meross-Gateway MSH300HK-UN und die Steckdose MSS305-UN werden nur anhand ihrer bestätigten Registry-Modelle `msh300hk-un` und `mss305-un` von `meross_lan` erkannt. Die Xiaomi-Heißluftfritteuse wird anhand des bestätigten Modells `xiaomi.fryer.maf65` von `xiaomi_miot` erkannt.

Raspberry Pi erhält als reine Darstellung ein π-Symbol in beiden Layouts, wenn bereits ein passender IEEE-MAC-Hersteller verifiziert wurde. Ein expliziter Gerätetyp, ein bestätigtes Registry-Symbol oder widersprüchliche Identitätsdaten haben Vorrang. Der Präfixinhaber ist kein Nachweis eines konkreten Pi-Modells. Keine neuen Netzwerkabfragen, Entitäten oder Recorder-Attribute.

### Configured DNS services

On Supervisor-managed Home Assistant installations, the integration reads the
Supervisor DNS upstream configuration (the same information as `ha dns info`).
It displays only explicitly configured numeric resolver endpoints, separately
from the physical topology. Without Supervisor, HA's own `/etc/resolv.conf` supplies the effective resolver addresses. A loopback address is monitored as a local resolver/proxy only; it is not evidence of its upstream servers. If no resolver can be read, no server is guessed. No fallback to a local proxy is made when a configured Supervisor is temporarily unavailable.

A router capable of answering DNS is not
automatically a displayed DNS server. Local and additionally configured
upstreams are identified as configuration, not proof of actual client traffic.

An independent backend monitor tests plain DNS endpoints every five minutes
using a direct PTR query for the configured resolver's own IP address (recursion not requested; UDP with optional TCP completion). No external test domain is needed. A valid matching reply, including a negative response, demonstrates DNS service reachability and provides response time. PTR resolution and the DNS return code are reported separately; the test does not prove recursive internet name resolution or host online/offline state. TLS endpoints
and unscoped link-local IPv6 endpoints are shown as untested; unsupported
or unavailable configurations have no inferred resolver list. No port scanning,
vendor API, additional dependency, device creation, or topology changes
are performed. The map only renders backend data and keeps service icons
unlinked. DNS observations also appear in Network Health and its warning history.
