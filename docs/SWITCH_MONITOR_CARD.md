# Switch Monitor Card / Switch-Monitor-Karte (development preview)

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

## Installation / Einrichtung

Development branch only, not the stable 0.2.0 release. After a later test
installation and restart, add a JavaScript module dashboard resource:
`/fritzbox_network_insight/fritz-network-insight-switch-card.js`.

```yaml
type: custom:fritz-network-insight-switch-card
title: Switch Monitor
columns: 12
history_hours: 24
animate_leds: true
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
The selection uses MAC and explicit ifIndex attributes, not entity names.
An optional `port_rows` list of lists contains actual observed ifIndex
values in the desired physical order, never guessed port numbers. Unknown
indices are omitted and unlisted observed ports remain visible. By default
the card sorts observed labels naturally; this is not a claim about physical
front-panel placement.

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
  where available, history across multiple ports, backend-provided device
  relationships and aggregate throughput/utilization only with sufficient
  evidence. CPU/RAM/temperature are not available yet.

## Test status

Initial feature implementation passed Validate #1651. The branch now includes
the published 0.2.0 baseline and the 0.3.0 development base. Validate the
updated branch before a manual feature pre-release. Desktop/tablet rendering
and Recorder history still require a real HA test. Do not merge the feature
into develop until those tests are complete. Stable 0.2.0 is unchanged.

### Startup

Initial monitoring is requested as soon as a verified target is available, without blocking HA setup. Until actual port data arrive, the configured switch displays a neutral waiting message and its known backend name where available. No persisted rates are presented as live measurements.
