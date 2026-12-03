# Switch Monitor Card / Switch-Monitor-Karte (development preview)

Independent read-only Lovelace card for the existing SNMP monitoring entities.
No new SNMP requests, no additional entities, no topology inference, no
credentials in frontend data. Only explicitly observed physical connectors
are rendered as ports; logical/unknown interfaces are counted separately.
Port shape is generic: IF-MIB does not reliably distinguish RJ45 from SFP.

## Installation / Einrichtung

Development branch only, not the stable 0.2.0 release. After a later test
installation and restart, add a JavaScript module dashboard resource:
`/fritzbox_network_insight/fritz-network-insight-switch-card.js`.

```yaml
type: custom:fritz-network-insight-switch-card
title: Switch Monitor
columns: 12
history_hours: 24
```

With a single monitored switch it is selected automatically; with several
switches use the selector or set `switch_mac` to the observed MAC address.
The selection uses MAC and explicit ifIndex attributes, not entity names.
An optional `port_rows` list of lists contains actual observed ifIndex
values in the desired physical order, never guessed port numbers. Unknown
indices are omitted and unlisted observed ports remain visible. By default
the card sorts observed labels naturally; this is not a claim about physical
front-panel placement.

## Data / Daten

- Port status, speed, current RX/TX rates, utilization, duplex, errors,
  discards and FCS from the existing SNMP status entities. Agent uptime
  from the existing uptime entity. No fabricated zero, no stale rates marked live.
- Click a port or bar to select it; **Open entity / Entität öffnen** opens
  HA's standard more-info dialog. No switch control.
- Select 1/6/24 hours and load the selected port's history through the HA
  history endpoint with attributes. Recorder must retain these attributes;
  history may be absent. Missing readings and gaps are not interpolated.
  No polling of historical data in the background.
- German/English UI using the HA frontend language. Responsive generic
  port grid, no switch chassis or vendor-specific port table.
- Future work: visual config editor, verified hardware-specific port layout
  where available, history across multiple ports, backend-provided device
  relationships and aggregate throughput/utilization only with sufficient
  evidence. CPU/RAM/temperature are not available yet.

## Test status

Initial implementation for isolated feature branch. Node data-contract
tests and normal validation must pass; desktop/tablet rendering and
Recorder history require a real HA test. Do not install during the
0.2.0 stability observation. No merge or publication authorized.
