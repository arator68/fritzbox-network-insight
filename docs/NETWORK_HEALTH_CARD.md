# Network Health Card / Netzwerk-Gesundheitsübersicht (development preview)

Read-only summary of already published observations; no new entities, scans,
timers, polling, history storage, or topology changes. Independent cache per
config entry, updated on existing coordinator publications. The card receives
the backend projection through an authenticated passive WebSocket subscription.
It does not calculate health assessments.

## Setup / Einrichtung

Add dashboard resource (JavaScript module):
`/fritzbox_network_insight/fritz-network-insight-health-card.js`

```yaml
type: custom:fritz-network-insight-health-card
title: Network Health
# entry_id: <existing integration entry ID>  # required if several entries
```

German/English follows HA frontend language. Manual YAML in this first stage.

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
- Refresh diagnostics: counts by last recorded result per target and last
  successful timestamp. Optional sources without observations are neutral;
  ICMP no-response alone does not establish an outage.

No aggregate health score, port error trend, new device query or persistent
history in this stage. Existing monitoring and diagnosis remain unchanged.
