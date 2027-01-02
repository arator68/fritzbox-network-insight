# Router Monitor Card / Router-Übersicht

The Router Monitor Card is a read-only dashboard card for the configured
FRITZ!Box. It is included in the development version of extended router
monitoring and is separate from the Network Center, Switch Monitor and
Network Health cards.

## Setup / Einrichtung

After updating and restarting Home Assistant, edit a dashboard, add a card
and select **FRITZ!Box Network Insight – Router Monitor**. If several
integration entries exist, select the desired entry in the visual editor.
Storage-mode Lovelace resources are registered by the integration. For
YAML-mode resources, add the JavaScript module manually if necessary:

```yaml
url: /fritzbox_network_insight/fritz-network-insight-router-card.js
type: module
```

Card configuration:

```yaml
type: custom:fritz-network-insight-router-card
title: Router Monitor
# entry_id: <integration entry ID>
show_dsl: true
show_details: true
show_errors: true
show_advanced: false
```

**DE:** Nach dem Update und Neustart von Home Assistant das Dashboard
bearbeiten, eine Karte hinzufügen und **FRITZ!Box Network Insight – Router
Monitor** auswählen. Bei mehreren Integrationseinträgen die gewünschte
FRITZ!Box im visuellen Editor auswählen. Die Ressource wird im
Lovelace-Speichermodus automatisch registriert; bei YAML-Ressourcen kann
die oben gezeigte Modul-Ressource bei Bedarf manuell hinzugefügt werden.
Titel und Anzeigebereiche können im visuellen Karteneditor eingestellt
werden. Sieben unterstützte Sprachen folgen der HA-Oberflächensprache.

## Measurements / Messwerte

| Section | Meaning |
|---|---|
| Current throughput / Aktueller Durchsatz | Router-reported WAN receive/transmit rates; B/s converted by the backend to decimal Mbit/s. |
| WAN L2 | Reported L2 bandwidth, matching the Internet overview of the tested FRITZ!Box 7590 AX / FRITZ!OS 8.55 when rounded. No universal model-specific guarantee. |
| Utilization / Auslastung | Current throughput divided by the positive reported L2 bandwidth of the same direction. If either measurement is missing, no utilization is displayed. The figure can exceed 100% (the visual bar stops at 100%). |
| Sync and capacity / Synchronisation und Kapazität | Existing DSL synchronization or WAN synchronization as available; established WAN maximum rate or observed DSL attainable rate. The actual source is identified by the label. |
| DSL line / DSL-Leitung | Explicit DSL access only; status, signal margin, attenuation and reported error counters. Local and remote CRC/FEC stay separate. Totals can reset. |
| Connection details / Verbindungsdetails | Physical WAN link, access type, observed firmware string, IPv4, connection uptime and router uptime (separate durations), and reported byte totals in GB. |
| Advanced / Erweitert | Optional separately reported WAN gross and tariff rates, hidden by default. |

No values are estimated or replaced with another bandwidth measurement.
The WAN session indicator is the router's reported session status, not
an active Internet reachability test. No thresholds for DSL line quality
are invented. Missing fields are shown as a dash; failed or stale
snapshots do not present old values as current. Non-DSL access does not
show DSL-only sections. The last measurement timestamp uses the HA locale
and configured time zone.

**DE:** Die Umrechnung nach Mbit/s und die Auslastung erfolgen im Backend.
Nur bei vorliegender positiver L2-Datenrate wird die Auslastung berechnet.
Fehlende Werte werden als Strich angezeigt. Die Karte vermeidet doppelte
Synchronisations- und Kapazitätsanzeigen, ohne Sensoren zu löschen.
Der Internet-Verbindungsstatus ist der gemeldete WAN-Sitzungsstatus,
kein Nachweis der Erreichbarkeit des Internets. Fehlerzähler sind
Gesamtzähler, keine Fehlerraten oder Qualitätsbewertung. Bei Nicht-DSL
entfällt der DSL-Bereich. Messzeit und Zahlen folgen der HA-Sprache.

## Architecture / Architektur

Each loaded integration entry has an independent cached Router Monitor
snapshot, updated by the already running router metrics coordinator.
The authenticated WebSocket subscription
`fritzbox_network_insight/subscribe_router_monitor` reads this cached
projection. Opening a card or adding another subscriber does not trigger
TR-064 requests. The card does not evaluate line health, calculate rates
or query Home Assistant entity history. No new polling loop, timer,
sensor, history store, network probe, or topology changes are introduced.
The optional measurements are displayed from the backend even if the
corresponding diagnostic entities are disabled.

The existing router refresh cadence applies (normally 60 seconds). A
snapshot can be classified as stale when published beyond the existing
freshness tolerance. No independent freshness timer is scheduled;
the last observed timestamp is shown. See [router monitoring](ROUTER_MONITORING.md)
for sources and entity behavior.
