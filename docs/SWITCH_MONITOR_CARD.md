# Switch Monitor Card / Switch-Monitor-Karte

Independent read-only Lovelace card for the existing SNMP monitoring entities.
No new SNMP requests, no additional entities, no topology inference, no
credentials in frontend data. Only explicitly observed physical connectors
are rendered as ports; logical/unknown interfaces are counted separately.
Port shape is generic: IF-MIB does not reliably distinguish RJ45 from SFP.
Explicit logical IANA ifTypes override the connector flag. If ifHighSpeed=0
contradicts a nonzero legacy speed of at least 1 Mbit/s, the connector must be
corroborated by an observed exact BRIDGE-MIB port mapping or EtherLike-MIB
measurement; otherwise the interface is counted as unknown/other. This is
not proof that an unknown interface is logical. No name/model/port-count
heuristic is used. Raw interface status and counters remain available.

## Practical examples / Praxisbeispiele

### TP-Link SG3428 – RMON

![Switch Monitor with 28 physical ports and RMON traffic history / Switch Monitor mit 28 physischen Ports und RMON-Verlauf](images/switch-monitor-sg3428.png)

**DE:** Portübersicht, Datenraten, Portdetails und RMON-Mindestdatenrate des ausgewählten Ports. RMON liefert Intervallwerte; 32-Bit-Zähler können überlaufen. Keine RX-/TX-Trennung.

**EN:** Port overview, traffic rates, port details and RMON minimum rate for the selected port. RMON uses interval observations; 32-bit counters may wrap. No RX/TX split.

### TP-Link SG3210 – Home Assistant Recorder

![Switch Monitor with 10 physical ports and Home Assistant traffic history / Switch Monitor mit 10 physischen Ports und Home-Assistant-Verlauf](images/switch-monitor-sg3210.png)

**DE:** Recorder-Verlauf mit getrennten RX-/TX-Datenraten. Die dargestellte Portanzahl beruht auf den gemeldeten physischen Schnittstellen.

**EN:** Recorder history with separate RX/TX rates. The displayed port count comes from reported physical interfaces.

Both screenshots are from the development build tested on 5 December 2026; local hostnames are anonymized. / Beide Bilder stammen aus dem getesteten Entwicklungsstand vom 05.12.2026; lokale Gerätenamen sind anonymisiert.

## Installation / Einrichtung

Included from version 0.3.0. / Ab Version 0.3.0 enthalten. After installation and restart, add a JavaScript module dashboard resource:
`/fritzbox_network_insight/fritz-network-insight-switch-card.js`.

```yaml
type: custom:fritz-network-insight-switch-card
title: Switch Monitor
columns: 24
history_hours: 24
animate_leds: true
show_resources: false
```

Open the visual card editor, choose the switch by name, and save the
dashboard. The editor stores its MAC as `switch_mac` in the card configuration;
manual YAML remains supported. The normal card has no transient selector.
With a single monitored switch and no explicit configuration it still selects
that switch automatically; with several switches configure the card first.
A missing configured switch is not silently replaced. Duplicate names are
disambiguated by MAC. The editor also supports title, columns and history
period and **Animate port LEDs / Port-LEDs animieren**. The optional
`animate_leds` setting defaults to `true`; set it to `false` for static LEDs.
Only active ports with a reported link speed and positive RX/TX in the latest
observed monitoring sample blink. The CSS animation is decorative, not actual
packet timing; idle, down, unknown and deferred ports do not blink. No extra
polling, timers or entities. Reduced-motion preferences are respected.
Existing advanced YAML options are preserved.

### Optional system resources / Optionale Systemressourcen

**DE:** Im Karteneditor im Bereich **Angezeigte Bereiche** das Auge bei **Systemressourcen** aktivieren (YAML `show_resources: true`). Standardmäßig aus; vorhandene Karten behalten ihr Layout. Oberhalb der Ports zeigt die Karte kompakte CPU-/RAM-Prozentwerte aus den vorhandenen Ressourcenentitäten des gewählten Switches. Die Ressourcenüberwachung muss separat in den SNMP-Geräteoptionen aktiviert sein. Die Karte ordnet Werte über `switch_mac`, `resource_metric`, `resource_index` und Provider zu, nicht über Entitätsnamen. Mehrere gemeldete Indizes bleiben getrennt. Keine eigenen Mittelwerte, keine zusätzlichen SNMP-Abfragen, keine zusätzlichen Entitäten, keine erfundenen Nullwerte. Fehlende/ungültige Messwerte werden nicht dargestellt; ohne gültige Werte erscheint ein neutraler Hinweis. Messzeit und Quelle stehen im Tooltip.

**EN:** Enable **System resources** via the eye in **Displayed sections** in the visual editor (YAML `show_resources: true`). Off by default; existing cards retain their layout. Compact CPU/RAM percentages from existing resource entities for the selected switch appear above the ports. Resource monitoring must be enabled separately in SNMP device options. Values are matched by `switch_mac`, `resource_metric`, `resource_index` and provider, not entity names. Multiple reported indices remain separate. No derived averages, extra SNMP requests, extra entities or invented zero values. Missing/invalid samples are not displayed; a neutral notice appears if no valid samples are available. Observation time and source are available in the tooltip.

DE: Portkacheln sind maximal 80 CSS-Pixel breit und linksbündig. Je nach verfügbarer Kartenbreite brechen sie automatisch um. `columns` legt die maximale Spaltenzahl fest (2–24, Standard 24); explizit gespeicherte Werte bleiben erhalten. Höhe und Innenabstände bleiben unverändert.

EN: Port tiles are at most 80 CSS pixels wide and left-aligned, wrapping automatically to fit the available card width. `columns` caps the number of columns (2–24, default 24); explicit saved values are preserved. Tile height and padding are unchanged.
The selection uses MAC and explicit ifIndex attributes, not entity names.
An optional `port_rows` list of lists contains actual observed ifIndex
values in the desired physical order, never guessed port numbers. Unknown
indices are omitted and unlisted observed ports remain visible. By default
the card sorts observed labels naturally; this is not a claim about physical
front-panel placement.

## Section layout / Bereichsreihenfolge

**DE:** Im Karteneditor unter **Angezeigte Bereiche** lassen sich Systemressourcen, physische Ports, Statistik (aktive Ports/Betriebszeit/weitere Schnittstellen), Verkehr pro Port, Portdetails und Verkehrsverlauf am Griff verschieben und über das Auge ein- oder ausblenden. Die Pfeile funktionieren auch auf Touchscreens und per Tastatur. Titel/Gerätename und Quellenhinweis bleiben fest. **Standard wiederherstellen** setzt ausschließlich Reihenfolge und Sichtbarkeit zurück (Systemressourcen standardmäßig aus). Bestehende Karten ohne Layoutoptionen behalten ihre bisherige Reihenfolge und Sichtbarkeit. Ausgeblendeter Verlauf startet keine Recorder-Abfrage oder RMON-Kartenabonnements; zentrale SNMP-Erfassung bleibt unverändert. Bei ausgeblendeten Ports kann die Auswahl weiterhin über das Verkehrsdiagramm erfolgen; sind beide ausgeblendet, wird der erste aktive oder erste vorhandene Port automatisch ausgewählt.

**EN:** Under **Displayed sections**, drag the handle to reorder system resources, physical ports, statistics (active ports/uptime/other interfaces), per-port traffic, port details and traffic history; use the eye to show/hide each. Arrow buttons support touch and keyboard. Title/device name and source footer stay fixed. **Restore defaults** resets only order/visibility (resources off by default). Existing configurations retain their layout. Hidden history starts no Recorder request or card RMON subscription; central SNMP monitoring is unchanged. With ports hidden, the traffic chart can still select a port; if both are hidden the first active or first available port is selected automatically.

```yaml
show_resources: true
section_order: [ports, stats, resources, traffic, details, history]
hidden_sections: [details]
```

Unknown or duplicate section IDs are ignored, and omitted known sections are appended in default order. Resource visibility remains controlled by the backward-compatible `show_resources` option; other sections by `hidden_sections`.

## Data / Daten

- Port status, speed, current RX/TX rates, utilization, duplex, errors,
  discards and FCS from the existing SNMP status entities. Agent uptime
  from the existing uptime entity, shown as Betriebszeit / Uptime (days,
  hours, minutes; seconds for short durations). sysUpTime measures the SNMP
  management subsystem, not necessarily the device boot time. No fabricated
  zero, no stale rates marked live.
- Positive RX/TX bars have a minimum visual height of 2 CSS pixels in rate
  and utilization mode. The shared linear scale and measured values remain
  unchanged; zero values have no bar and missing values retain a dash.
- Click a port or bar to select it; **Open entity / Entität öffnen** opens
  HA's standard more-info dialog. No switch control.
- Select 1/6/24 hours and load the selected port's history through the HA
  history endpoint with attributes. Recorder must retain these attributes;
  history may be absent. Missing readings and gaps are not interpolated.
  No polling of historical data in the background. Switching history tabs
  keeps the selected port/period Recorder result; refresh explicitly to load
  a newer window. Once opened, the passive RMON cache subscription remains
  active for the selected port until port/configuration/connection changes
  or card disconnection. Hidden updates do not redraw the card or start device
  requests. The history section reserves minimum height while data loads.
  The graph uses a compact responsive height,
  rounded linear scale, separate RX/TX peak labels and actual sampled gaps.
- German/English UI using the HA frontend language. Responsive generic
  port grid, no switch chassis or vendor-specific port table.
- Future work: verified hardware-specific port layout
  where available, history across multiple ports, aggregate throughput/utilization only with sufficient evidence. CPU/RAM can be displayed from the optional backend resource sensors; temperature remains diagnostic-only.

## Device tooltips / Geräte-Tooltips

DE: Beim Überfahren eines Ports zeigt die Karte den zuletzt beobachteten LLDP-Nachbarn und separat per FDB erreichbare Geräte. Bei genau einem eindeutigen LLDP-Nachbarn wird die Anzahl weiterer erreichbarer Geräte angezeigt. FDB-Erreichbarkeit ist kein Nachweis einer direkten Kabelverbindung.

EN: Port tooltips show last observed LLDP neighbors separately from FDB-reachable devices. For a single unambiguous LLDP neighbor, only the count of additional reachable devices is shown. FDB reachability is not evidence of direct cabling.

DE: Durch Antippen oder Anklicken eines Ports erscheinen dieselben Geräteinformationen oben in den Portdetails. Der Tooltip bleibt bei Mausbedienung erhalten. Bei fehlender oder zurückgestellter Beobachtung wird kein Gerät als aktuell angezeigt. Keine zusätzlichen Abfragen.

EN: Tap or click a port to see the same device information at the top of its port details. Mouse tooltips remain available. Missing or deferred observations do not display a device as current. No additional queries.

## Deferred monitoring / Zurückgestelltes Monitoring

DE: Bei einer vom Backend zurückgestellten Abfrage bleiben die begrenzt gültigen Portzustände und Geschwindigkeiten mit Hinweis und ursprünglichem Messzeitpunkt sichtbar. LED-Animationen pausieren. Bei tatsächlichen Abfragefehlern oder abgelaufenen Messwerten werden keine alten Werte als aktuell dargestellt.

EN: During an explicitly deferred poll, backend-retained port status and speed remain visible with a notice and original observation timestamp. LED animation stops. Failed or expired measurements are not shown as current.

## Test status / Teststand

The development card was tested in Home Assistant with the SG3428 and SG3210, including desktop/tablet rendering, Recorder and RMON history, device tooltips (PR #89) and deferred port display (PR #90). The screenshots show the tested development build of 0.3.0. Deferred uptime (PR #94) passed automated tests; direct visual confirmation during a naturally deferred poll remains outstanding.

### Startup

Initial monitoring is requested as soon as a verified target is available, without blocking HA setup. Until actual port data arrive, the configured switch displays a neutral waiting message and its known backend name where available. No persisted rates are presented as live measurements.

## Local timestamps and deferred uptime / Lokale Zeitstempel und Betriebszeit

DE: Messzeitpunkte in Portdetails, Tooltips, dem Hinweis bei zurückgestellter Abfrage und den Verlaufsanzeigen folgen den Home-Assistant-Profiloptionen für Sprache/Region, Datumsreihenfolge, Uhrzeitformat und lokale bzw. Server-Zeitzone. Sekunden werden ohne Mikrosekunden angezeigt; die Backend-Zeitstempel bleiben unverändert. Bei einer explizit zurückgestellten Messung bleibt auch die vom Backend bereitgestellte letzte SNMP-Agent-Betriebszeit sichtbar, mit Hinweis „nicht aktuell“ und ursprünglichem Messzeitpunkt. Keine Hochrechnung oder lokale Zwischenspeicherung; bei fehlender, fehlerhafter oder abgelaufener Messung wird kein alter Wert angezeigt.

EN: Observation timestamps in port details, tooltips, deferred-poll notices and history displays follow the Home Assistant profile language/region, date order, clock format and local/server time zone. Full timestamps show seconds without microseconds; backend timestamps are unchanged. During an explicitly deferred sample, the last backend-retained SNMP agent uptime remains visible, labeled as not current with the original observation timestamp. No extrapolation or local caching of measurements; missing, failed or expired samples do not show a previous uptime.
