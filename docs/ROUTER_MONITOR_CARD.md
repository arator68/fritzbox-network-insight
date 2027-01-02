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
show_physical_link: false
show_throughput_history: true
show_errors: true
show_error_totals: false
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
| Sync and capacity / Synchronisation und Kapazität | Existing DSL synchronization or WAN synchronization as available; observed DSL attainable rate when synchronized, otherwise the established WAN maximum rate when reported. The actual source is identified by the label. |
| DSL line / DSL-Leitung | Explicit DSL access only; status, signal margin, attenuation and observed CRC/FEC activity. Local and remote counters stay separate. |
| Connection details / Verbindungsdetails | Physical WAN link, access type, firmware (AVM hardware-prefixed version formatted for display; raw string retained), IPv4, connection uptime and router uptime (separate durations), and reported byte totals in GB. |
| Throughput history / Durchsatzverlauf | Optional chart of observed download/upload throughput in Mbit/s across the preceding 60 minutes, enabled by default. |
| Error totals / Gesamtzähler | Optional TR-064 cumulative CRC/FEC, retrain, ES and SES counters (show_error_totals, off by default). Existing sensors remain unchanged. |
| Advanced / Erweitert | Optional separately reported WAN gross and tariff rates, hidden by default. |

No counter values are estimated or replaced with DTU statistics.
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
kein Nachweis der Erreichbarkeit des Internets. CRC und FEC werden als
beobachtete Fehlerentwicklung dargestellt. Die absoluten Fehlerzähler
sind in den optionalen Gesamtzählern verfügbar. Bei Nicht-DSL entfällt
der DSL-Bereich. Messzeit und Zahlen folgen der HA-Sprache; Datenraten
werden mit zwei Nachkommastellen dargestellt.

### WAN status / WAN-Status

The WAN session indicator is always reported separately. An explicit known
physical link state that matches the displayed DSL state is hidden by default.
Different, missing or unavailable states remain visible; the physical link is
also displayed when the DSL section is hidden or the access type is not DSL.
Enable `show_physical_link` to always show it in connection details. No
sensor or observation is removed.

**DE:** Der WAN-Sitzungsstatus bleibt oben sichtbar. Der physische WAN-Link
wird nur ausgeblendet, wenn sein bekannter Zustand mit der sichtbaren
DSL-Leitung übereinstimmt. Abweichungen, unbekannte Zustände und andere
Anschlussarten bleiben sichtbar. Ist der DSL-Bereich ausgeblendet, wird der
physische Link ebenfalls angezeigt. Mit `show_physical_link` kann er in den
Verbindungsdetails immer eingeblendet werden. Vorhandene Sensoren bleiben
unverändert.

### Throughput history / Durchsatzverlauf

The chart uses the existing router observation cadence (normally 60 seconds).
The coordinator retains at most one hour and 256 observed samples per entry
in memory, converts rates using the same conversion as the current
throughput, and prepares chart coordinates and the common dynamic Mbit/s
scale. Only observed values are plotted, including zero; missing values,
failed reads, excessive sampling gaps and detected router restarts break the
affected trace. No pre-start samples, interpolation over missing readings,
history persistence or additional polling. The chart is visible by default
under connection details; if details are hidden, it is displayed separately.
Disable it with `show_throughput_history: false`.

**DE:** Der Durchsatzverlauf zeigt die letzten 60 Minuten auf einer gemeinsamen,
dynamischen Mbit/s-Skala. Download und Upload werden anhand vorhandener
Messungen (normalerweise jede Minute) dargestellt. Fehlende Messwerte und
Erfassungslücken unterbrechen die Kurve, echte Nullwerte bleiben erhalten.
Nach Neustart oder Neuladen des Integrationseintrags baut sich das Zeitfenster
erneut auf. Das Backend ermittelt Messwerte, Zeitachse und Kurvenkoordinaten.
Die Karte zeigt sie nur an. Der Verlauf erscheint standardmäßig unter den
Verbindungsdetails oder separat, falls diese deaktiviert sind. Er kann
unabhängig über den Karteneditor oder `show_throughput_history: false`
ausgeblendet werden. Keine zusätzliche FRITZ!Box-Abfrage oder Recorder-Abfrage.

### Error activity / Fehlerentwicklung

The per-minute value is the mean counter increase between the last two
valid observations, normalized by their actual elapsed time. The rolling
15-minute view counts observed increases between actual samples inside
the last 900 seconds; each value displays the measured window duration.
It starts with two valid observations and grows to the available window,
without interpolation or pretending a shorter period is a full 15 minutes.
Missing counters, counter decreases, detectable router restarts/DSL
retrains, DSL loss, and sampling gaps exceeding 2.5 refresh intervals
invalidate the affected history. It is reset on Home Assistant restart or
entry reload. CRC/FEC observations are not DTU counters and no automatic
line-health verdict is inferred from them.

**DE:** Der Minutenwert ist der Durchschnitt aus den zwei letzten
gültigen Messungen und deren tatsächlichem Abstand. Das Messfenster
enthält ausschließlich beobachtete Differenzen innerhalb der letzten
900 Sekunden; die tatsächlich erfasste Dauer steht unter jedem Zähler.
Bei Start, Messlücken, einem zurückgesetzten Zähler, erkannten
Router-Neustarts/DSL-Neusynchronisationen oder DSL-Ausfall wird die
betroffene Historie neu aufgebaut. Fehlende Werte sind keine Nullen.
Die Erfassung erfolgt nur im Arbeitsspeicher, ohne zusätzliche FRITZ!Box-Abfragen.
Es handelt sich nicht um DTU-Statistiken oder eine automatische
Leitungsqualitätsbewertung.

## Architecture / Architektur

Each loaded integration entry has an independent cached Router Monitor
snapshot, updated by the already running router metrics coordinator.
The authenticated WebSocket subscription
`fritzbox_network_insight/subscribe_router_monitor` reads this cached
projection. Opening a card or adding another subscriber does not trigger
TR-064 requests. The card does not evaluate line health, calculate rates
or query Home Assistant entity history. The router coordinator maintains
bounded per-entry counter and throughput history only in memory. No new polling loop,
timer, sensor, persistent history store, network probe, or topology changes
are introduced.
The optional measurements are displayed from the backend even if the
corresponding diagnostic entities are disabled.

The existing router refresh cadence applies (normally 60 seconds). A
snapshot can be classified as stale when published beyond the existing
freshness tolerance. No independent freshness timer is scheduled;
the last observed timestamp is shown. See [router monitoring](ROUTER_MONITORING.md)
for sources and entity behavior.
