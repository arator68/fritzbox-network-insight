# Changelog

## 0.2.0 – first regular release

- Local FRITZ!Box TR-064 device discovery, MAC-based identity, status and router metrics.
- AVM Mesh based network topology refined by evidence from LLDP and SNMP; searchable Network Center, map and device detail dialogs.
- LAN and WLAN observations, optional ICMP and targeted LAN-port presence checks, supported Home Assistant registry enrichment and TP-Link Easy Smart discovery.
- SNMPv3 managed-switch monitoring with one regular status entity per interface, traffic rates, utilization, counters, speed, duplex and separate agent uptime.
- Conservative automatic removal of confirmed absent devices and migration of redundant default switch entities. Existing customized legacy entities are protected.
- German/English UI, configuration help, illustrated documentation and versioned Marketplace ZIP packages.
- Release preparation: native credential reauthentication/reconfiguration, masked password fields, less verbose raw host logging, complete service and storage cleanup; modern DeviceInfo construction, reload ownership and exclusion of the large live device list from Recorder history.

Known limitations: hardware-dependent data availability; no guaranteed full physical topology; SNMPv1/v2c not configured; no vendor-specific CPU/RAM/temperature metrics yet. Switch attributes do not create independent long-term statistics. Direct references to retired development-only rate sensors need manual migration. Only tested hardware is explicitly claimed in the documentation.
