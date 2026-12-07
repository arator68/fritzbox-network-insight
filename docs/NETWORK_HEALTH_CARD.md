# Network Health Card / Netzwerk-Gesundheitsübersicht

Read-only summary of already published observations; no new entities, scans,
timers, polling, or topology changes. Warning episodes are stored locally as described below. Independent cache per
config entry, updated on existing coordinator publications. The card receives
the backend projection through an authenticated passive WebSocket subscription.
It does not calculate health assessments.

Included from version 0.3.0. / Ab Version 0.3.0 enthalten.

## Overview / Übersicht

![Network Health overview with ten summary tiles / Gesundheitsübersicht mit zehn Kacheln](images/health-overview.png)

**DE:** Die Kacheln fassen den letzten beobachteten Zustand zusammen. Unbekannte oder noch nicht bewertbare Messungen werden separat ausgewiesen. Eine Null bei Warnungen ist kein Nachweis für ein störungsfreies Netzwerk.

**EN:** Summary tiles show the last observed state. Unknown and not-yet-assessable observations are distinguished. Zero warnings does not prove a fault-free network.

## Setup / Einrichtung

Add dashboard resource (JavaScript module):
`/fritzbox_network_insight/fritz-network-insight-health-card.js`

```yaml
type: custom:fritz-network-insight-health-card
title: Network Health
# entry_id: <existing integration entry ID>  # required if several entries
```

German/English follows HA frontend language. Use the visual Lovelace card editor
to change the title, select a loaded integration entry and independently toggle
overview tiles and detail sections. The entry selector uses the existing
read-only integration entry list; it does not scan the network. All display
options default to true, including for previously saved cards.

In Home Assistant: edit dashboard → add card → FRITZ!Box Network Insight –
Network Health → select the desired sections. YAML remains optional.

In Home Assistant: Dashboard bearbeiten → Karte hinzufügen → FRITZ!Box Network
Insight – Network Health → gewünschte Bereiche auswählen. Übersichtskacheln
und Detailinformationen sind unabhängig schaltbar. Alle Bereiche sind zunächst
aktiviert. Ausgeblendete Bereiche ändern keine Backend-Auswertung und keine
bestehenden Diagnoseentitäten.

Optional YAML configuration keys:

| Option | Anzeige / Display |
| --- | --- |
| `show_router_tile` | FRITZ!Box-Status / FRITZ!Box status |
| `show_components_tile` | Netzwerkkomponenten / Network components |
| `show_fdb_tile` | FDB-Ergebnisse / FDB results |
| `show_wlan_tile` | WLAN-Signalqualität / Wi-Fi signal quality |
| `show_components_details` | Komponentendetails / Component details |
| `show_fdb_details` | FDB-Diagnose / FDB diagnostics |
| `show_wlan_details` | Schwache WLAN-Signale / Weak Wi-Fi signals |
| `show_source_details` | Abfragediagnose / Refresh diagnostics |
| `show_status_hints` | Statushinweise / Status hints |
| `show_port_errors_tile` | Portfehler / Port errors |
| `show_port_errors_details` | Portfehler-Details / Port error details |
| `show_freshness_tile` | Datenaktualität / Data freshness |
| `show_freshness_details` | Datenaktualität-Details / Data freshness details |
| `show_link_stability_tile` | Verbindungsstabilität / Link stability |
| `show_link_stability_details` | Verbindungsstabilität-Details / Link stability details |
| `show_topology_conflicts_tile` | Topologiekonflikte / Topology conflicts |
| `show_topology_conflicts_details` | Topologiekonflikte-Details / Topology conflict details |
| `show_rmon_utilization_tile` | RMON-Portauslastung / RMON port utilization |
| `show_rmon_utilization_details` | RMON-Portauslastung-Details / RMON port utilization details |
| `show_history_tile` | Gesundheitsverlauf / Health history |
| `show_history_details` | Gesundheitsverlauf-Details / Health history details |

Set any option to `false` to hide only that display area. Connection and
missing-data messages remain visible irrespective of these settings.

## Meaning / Bedeutung

- FRITZ!Box: most recent TR-064 result, last successful observation.
- Components: observed router/switch/repeater/access-point reachability;
  unknown when the host scan fails. Ordinary sleeping end devices are not alarms.
- FDB: last result for each known switch with enabled SNMP. A pending attempt
  is not a failure; unknown is not a success. The count is not a historical
  success percentage. No age-based freshness assertion.
- WLAN: online WLAN devices with an existing valid signal observation; uses
  the existing Network Center quality classification (poor), not a new
  threshold. Displays raw reported signal and its timestamp if available.
  Missing measurements do not count as good. Failed host scan hides WLAN assessment.
  A selected 0% signal requires a positive current link-rate observation from the same source and timestamp; otherwise it is unassessable. No fallback to an older or different signal source. Raw device observations remain unchanged.
- Refresh diagnostics: counts by last recorded result per target and last
  successful timestamp. Optional sources without observations are neutral;
  ICMP no-response alone does not establish an outage.

### Components / Netzwerkkomponenten

![Online infrastructure components / Erreichbare Netzwerkkomponenten](images/health-components.png)

**DE:** Beobachtete Erreichbarkeit von Routern, Repeatern und Switches. **EN:** Observed reachability of routers, repeaters and switches.

### FDB results / FDB-Ergebnisse

![Last FDB results for managed switches / Letzte FDB-Ergebnisse](images/health-fdb.png)

**DE:** Letztes Ergebnis je Ziel, keine historische Erfolgsquote. **EN:** Latest result per target, not a historical success rate.

### Weak Wi-Fi / Schwaches WLAN

![Weak Wi-Fi section with no weak signals among measured devices / Keine schwachen gemessenen WLAN-Signale](images/health-wlan.png)

**DE:** Nur gemessene Geräte werden bewertet. 0 % ohne positive aktuelle Datenrate aus derselben Quelle und demselben Messzeitpunkt gilt als nicht auswertbar. Bei 0 % und 0 Mbit/s entsteht keine neue Warnung; eine bestehende Warnung bleibt bis zu neuer belastbarer Information unbestätigt. Kein Rückgriff auf ältere Mesh-Signalwerte. Network Center und Gesundheitsübersicht verwenden dieselbe Auswahl: Ist der per AVM Mesh zugeordnete Access Point über MAC/Alias und eindeutige IP einem abgefragten Repeater zuordenbar, hat dessen Signalbeobachtung Vorrang. Höchstens 660 Sekunden alte Messwerte werden akzeptiert; bei unbestätigter oder abgelaufener Messung kein Rückgriff auf fremde Quellen. Zeitstempel stammen aus dem jeweiligen Repeater-Snapshot. Rohwerte und Sensor-IDs bleiben erhalten.

**EN:** Only devices with valid measurements are assessed. A 0% signal without a positive current link rate from the same source and timestamp is unassessable; it does not create a new warning. An existing episode becomes unconfirmed until valid evidence arrives. No fallback to older Mesh signal values.

### Refresh diagnostics / Abfragediagnose

![Results by data source / Ergebnisse je Datenquelle](images/health-diagnostics.png)

**DE:** Fehlende ICMP-Antworten allein belegen keinen Ausfall. **EN:** ICMP no-response alone does not establish an outage.

### Port errors and discards / Portfehler und Discards

![Measured error and discard increments / Gemessene Zählerzuwächse](images/health-port-errors.png)

**DE:** Fehlerzuwächse je gültigem Messintervall, FCS separat. **EN:** Counter increments per valid measurement interval, FCS shown separately.

Port errors / Portfehler: the existing periodic SNMP monitoring provides Counter32
increments for RX/TX errors, RX/TX discards and optional FCS errors. Only continuous,
verified physical interfaces with valid sampling intervals are assessed. The first
sample, restart, changed link, counter discontinuity, missing markers, decreasing
counters and failed/deferred monitoring do not establish a healthy interval.
A positive observed increment is a warning, not proof of an outage. FCS is not
added to RX errors; overlapping counters are displayed separately. The four
IF-MIB counters must be measured to report no new errors; FCS is optional when
not reported. Unknown or partially measured ports and switches without current
samples are explicitly counted. Administratively down or operationally down
ports and non-verified physical interfaces are not assessed. No new SNMP requests,
interval changes, entities or persisted baselines. No aggregate health score. Port counter baselines are not persisted; the separate warning-episode history is described below.

## Data freshness / Datenaktualität

![Last successful observations by source and target / Datenaktualität je Quelle und Ziel](images/health-freshness.png)

**DE:** Letzten Erfolg, Warnschwelle und letztes Abfrageergebnis getrennt betrachten. **EN:** Last success, age threshold and latest query result are separate observations.

The backend assesses the age of the last successful observation independently per periodic source and target. The warning limit is twice the existing scheduled interval plus 60 seconds: TR-064 180 s; Mesh and TP-Link 1860 s; SNMP, FDB and WLAN 660 s. These are health-only thresholds; scheduling remains unchanged. A successful result becomes stale only after exceeding the limit. The latest query outcome is displayed separately from the age of the last success. A pending query does not renew the observation. Missing, invalid and future timestamps remain unknown; empty WLAN/TP-Link observations are neutral. Disabled SNMP targets and targets no longer present are excluded. FDB is scoped to known switches. ICMP and live-port are excluded from this first policy because their scheduling depends on target selection. Evaluation takes place on existing coordinator publications, not on a new timer; a fully stopped coordinator cannot independently publish a freshness change. No extra scans, entities, persistent state or frontend health calculation.

## Link stability / Verbindungsstabilität

![Observed physical-port transitions during the observation window / Beobachtete Link-Wechsel](images/health-link-stability.png)

**DE:** „Beobachtung läuft“ ist nach dem Start normal, solange das Beobachtungsfenster noch nicht vollständig ist. **EN:** Observing is normal after startup until the observation window is complete.

The existing periodic switch monitoring supplies observed up/down transitions on verified physical ports with administrative status up. A warning means at least three observed transitions within the previous 600 seconds. A single observed transition is not a warning. A port without a full observation window is shown as observing, unless the threshold has already been reached. Unknown or invalid port measurements and unavailable switch snapshots are not classified as stable. A constant down state is not itself a link stability warning. The backend tracks a bounded, runtime-only window per switch MAC and interface index; invalid epochs, target changes, missing measurements, interface identity changes and sample gaps over 180 seconds reset the affected baseline. No transition is inferred between samples, including from an unchanged state with a different last-change timestamp. Detection times are observation times, not precise event times. Administratively down ports and unverified physical interfaces are excluded. Normal host presence changes, WLAN roaming and FDB port moves are outside this first policy. A sleeping device can still cause real physical link changes; a warning is not evidence of a fault. No extra SNMP queries, timers, persisted history, entities or topology changes.

## Topology conflicts / Topologiekonflikte

![Reported topology conflicts and unresolved Mesh links / Gemeldete Topologiekonflikte](images/health-topology-conflicts.png)

**DE:** Anzeige vorhandener Konfliktmeldungen, keine neue Topologieberechnung. **EN:** Existing conflict diagnostics, no additional topology inference.

Read-only projection of the existing central graph's conflict categories. Multiple WLAN parents reported for one client produce a warning; unknown connection types on explicitly connected Mesh links produce informational notices. Unresolved Mesh link count is a separate informational coverage indicator, not a count of physical faults. A failed, pending, stale or missing Mesh observation, or a failed host scan, yields unknown. Zero warnings means no reported conflicts of these supported categories, not proof of a fault-free topology. FDB reachability, multiple learned MAC addresses on one port and WLAN traffic traversing Ethernet are not conflicts. No new LLDP/FDB conflict inference, port reassignment, topology rules, network requests, entities or timers. The central conflict projection is cached per integration entry until the combined topology evidence changes. No change to existing card layout or other sections.

## RMON port utilization / RMON-Portauslastung

![Sustained RMON utilization assessment / Bewertung anhaltender RMON-Auslastung](images/health-rmon-utilization.png)

**DE:** Messintervallwerte, Maximum, Mittelwert und ausgewertete Dauer; keine Momentanlast. **EN:** Interval measurements, maximum, mean and evaluated duration; not instantaneous utilization.

The existing central RMON cache is read only on the already established coordinator publications. No new SNMP requests, cache jobs, timers, storage or entities are created, and RMON cache scheduling/publication remains unchanged. Consequently a newly read RMON history becomes visible on the next existing coordinator publication. Only active, explicitly mapped RMON history controls for the current target generation are eligible. A warning requires at least two consecutive confirmed buckets covering at least 300 seconds, with every bucket's reported utilization at or above 80%. A bucket is an interval average, not instantaneous link occupancy. An isolated high bucket does not establish sustained high utilization. Missing values and gaps are not filled; incomplete trailing buckets are ignored; unconfirmed time axes, stale history (older than 660 seconds), newer unsuccessful cache attempts and changed target generations yield unknown. No IF-MIB rates are substituted. Where several controls exist, prefer an assessable recording, then the latest completed interval and finer resolution; never merge controls. The denominator contains only interfaces with active RMON controls; switches without active controls or usable control data are counted separately. Unconfigured interfaces are not assessed. The warning threshold and minimum observation window are initial fixed diagnostic policy values, not card-specific thresholds. Both display options default to enabled and are independently configurable. An okay result means no sustained high utilization was observed in the evaluated interval, not that no transient congestion occurred.

## Health history / Gesundheitsverlauf

![Resolved weak Wi-Fi warning with original diagnostic details / Behobene WLAN-Warnung](images/health-history.png)

**DE:** Der behobene Vorgang bleibt nach dem Neustart mit ursprünglichen Zeitpunkten, Signalwert und Messunterbrechung erhalten (Praxistest 05.12.2026). **EN:** The resolved warning retained its original timestamps, signal measurement and interruption flag after a Home Assistant restart (practical test 5 Dec 2026).

The health publication records warning episodes, not periodic samples. The stable identity is category, target MAC (or router), and source or interface index where applicable. Supported warnings include failed router/FDB queries, offline infrastructure, weak WLAN, port errors/discards, stale data, frequent link changes, reported Mesh conflicts (aggregate), and sustained RMON utilization. Existing backend health assessments are the only evidence. A valid normal observation resolves an episode; missing, pending, disabled or otherwise unassessable evidence makes an existing episode unconfirmed, never resolved. Repeated warnings update no stored record. Initial diagnostic details are retained under What happened? / Was ist passiert? Detection timestamps are not precise physical event timestamps. A resolved episode reports elapsed time between detections only if there was no observed measurement interruption; a restart marks open episodes unconfirmed and duration uncertain. No historical warnings are fabricated before installation. For weak Wi-Fi only, explicit offline status from a successful host scan ends the episode as no longer applicable (not signal recovery). The original signal and detection times are retained; the card displays Ended / Beendet and Device offline / Gerät offline. A valid fair/good signal ends the episode with the separate signal-recovered reason. Missing devices, failed scans and unknown status remain unconfirmed. Existing history without an end reason stays readable; no retroactive reason is invented.

The entry-scoped HA Store retains at most 500 episodes, preserving open episodes and the newest resolved episodes. The newest 50 state changes are displayed. When all slots contain open episodes, new episodes cannot be recorded until capacity becomes available; the card reports this condition. Local persistence uses deferred writes on transitions (10 seconds) and flushes on normal entry unload. The store is removed only when its owning configuration entry is deleted. Unreadable stored history is not overwritten; runtime-only fallback is indicated. A sudden process/power failure before the deferred write can lose recent transitions. No new SNMP requests, polling, Recorder entities or topology changes. Both history display options are independently configurable and default to enabled.

**DE:** Administratoren können über „Verlauf leeren“ oben rechts nach Bestätigung alle behobenen Vorgänge der ausgewählten Integration dauerhaft entfernen. Aktive und nicht überprüfbare Vorgänge bleiben erhalten. Bei leerem oder nicht dauerhaft verfügbarem Verlauf ist die Schaltfläche deaktiviert. Die Löschung wird sofort gespeichert und zurückgelesen; alle geöffneten Karten derselben Integration werden aktualisiert. Bei einem Speicherfehler wird die Löschung nicht bestätigt. Keine Änderungen an Recorder, laufenden Warnungen, Messungen oder Abfrageintervallen.

**EN:** Administrators can use Clear history in the section header to permanently remove all resolved episodes from the selected integration after confirmation. Active and unconfirmed episodes remain. The button is disabled if no resolved episodes exist or persistent storage is unavailable. The backend saves immediately and verifies the stored data; subscribed cards update. Storage failures are reported. Recorder, current warnings, measurements and polling are unaffected.

## Screenshots / Bildschirmfotos

Practical development-build examples from Home Assistant, 5 December 2026. Local hostnames have been anonymized; the interface is German. / Praxisbeispiele aus dem Entwicklungsstand vom 05.12.2026. Lokale Gerätenamen wurden anonymisiert; die Oberfläche ist deutsch.

## Local timestamps / Lokale Zeitstempel

DE: Alle Mess-, Erfolgs- und Erkennungszeitpunkte der Gesundheitsübersicht werden wie im Switch Monitor mit vollständigem Datum einschließlich Jahr, Uhrzeit und Sekunden angezeigt. Die Home-Assistant-Profiloptionen für Sprache/Region, Datumsreihenfolge, Uhrzeitformat sowie lokale oder Server-Zeitzone werden berücksichtigt. Auch Warnungsvorgänge über einen Jahreswechsel bleiben eindeutig zuordenbar. Gespeicherte Zeitstempel und Backend-Bewertungen ändern sich dadurch nicht.

EN: All observation, success and detection timestamps in Network Health use the same formatting as Switch Monitor, including the full year and seconds. Home Assistant profile language/region, date order, clock format and local/server time zone are respected. Warning episodes spanning a year boundary remain unambiguous. Stored timestamps and backend assessments are unchanged.
