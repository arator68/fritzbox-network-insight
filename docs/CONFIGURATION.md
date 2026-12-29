# Configuration – FRITZ!Box Network Insight

[Deutsch](CONFIGURATION.de.md)

Open **Settings → Devices & services → FRITZ!Box Network Insight → Configure**. Choose a section and confirm. Basic TR-064 discovery works without additional options. The sections below supplement it; none assigns topology links manually.

## FRITZ!Box connection

Setup requires the local address and authorized TR-064 user of the FRITZ!Box. The connection is verified during setup. To change the username or password later, choose **Reconfigure** in the integration entry's three-dot menu under Settings → Devices & services. Home Assistant can also request reauthentication when the router rejects credentials. Enter the new password; it is never prefilled. The new credentials are saved only after a successful TR-064 request. The router address, entry ID, devices, entities and other options are unchanged. The FRITZ!Box connection options page points to this native reconfiguration flow. Do not remove the integration merely to change credentials.

## Manage repeaters

Direct TR-064 queries to compatible repeaters supplement WLAN information from the Mesh overview. A reachable local address, usable TR-064 interface and valid credentials for each repeater are required.

| Action | Meaning |
| --- | --- |
| Set up discovered repeaters | Select a detected repeater that is not configured and enter credentials. |
| Add repeater | Enter address, username and password manually. |
| Edit | Change settings; a blank password field retains the saved password. |
| Test connection | Retrieve the WLAN client list and report success or failure. |
| Enable / Disable | Turn additional queries on or off without deleting credentials. |
| Remove | Remove only the additional repeater configuration. |
| Back | Return to the main menu. |

WLAN clients are matched by MAC address. FRITZ!Box discovery remains independent of the additional repeater configuration. If no repeater is found, add it manually or check Mesh discovery.

## Manage SNMP devices

First configure SNMPv3 on a managed switch or another compatible network device. Use a user with read access, authentication and privacy (authPriv). The switch must be locally reachable from Home Assistant.

- **Add:** Select a known device. Configuration is associated with its MAC address. Enter the username, authentication protocol (SHA-1, SHA256 or MD5), authentication password, privacy protocol (AES-128 or DES) and privacy password matching the device. Prefer SHA256 and AES-128 over older algorithms when supported.
- **Edit:** Change settings; blank password fields retain saved passwords.
- **Test connection:** Verify SNMP access. A successful connection test does not guarantee every MIB is available.
- **Enable / Disable:** Turn queries on or off; credentials are retained.
- **Remove:** Delete additional SNMP configuration, not the known network device.
- **Back:** Return to the main menu.

Depending on the device, identity, LLDP neighbors, FDB reachability and IF-MIB port data are retrieved. An unmanaged switch does not need to be configured as an SNMP device. This dialog does not configure SNMPv1/v2c.

### Optional system resource monitoring (development)

Enable **Monitor system resources** under **SNMP devices → Edit** for each verified switch. Disabled by default; existing SNMP credentials remain unchanged. No restart is required. Discovery prefers HOST-RESOURCES-MIB (CPU per reported processor index, RAM only explicitly typed hrStorageRam entries); missing categories may use a matching vendor provider. The TP-Link provider was verified manually on SG3428 and SG3210. Periodic monitoring still requires a real-world test. No model list or fixed table indices.

After discovery a separate low-priority scheduler job reads the verified OID instances normally every five minutes. Actual intervals may be longer. Discovery is repeated on first valid target, target/configuration change, loss of verified instances, and normally after 30 minutes. Only valid values create measurement sensors; existing entities are not deleted when monitoring is disabled or values are missing. Indices from different sources are not merged. For TP-Link, periodic monitoring collects only five-minute CPU utilization and RAM; five-second and one-minute CPU remain available in manual diagnostics. Standard CPU metrics retain their actual one-minute interval. Existing short-window TP-Link entities from development builds are disabled, not deleted. Temperature, fans and other physical sensors remain diagnostic-only; resource warnings and card changes are outside this development step.

## ICMP presence checks

General ping checks supplement FRITZ!Box status reports. Devices with current positive FRITZ!Box or SNMP evidence are normally skipped. Eligible known devices without such evidence may be checked. A reply with verified device association can confirm online status; missing replies do not prove offline status.

| Mode | Usage |
| --- | --- |
| Disabled | No general ICMP presence checks. |
| Automatically check all known devices | Check eligible known devices as needed, including new devices. |
| Check selected devices only | Restrict checks to explicitly selected devices. |

The selection is retained when switching modes. An empty selection in selected mode checks no devices. New integration entries start in all-known-devices mode; existing entries without an explicit mode preserve their legacy opt-in behavior. Recovery pings for separately configured LAN port monitoring remain independent.

### Prioritized devices

In the same dialog, select up to eight devices by MAC address independently of the general check mode. Available intervals are 2, 5 (default), 10 and 15 seconds. The selection is empty by default. Even if general checks are disabled, prioritized devices with a known, unambiguous local IPv4 address are probed, including devices already online.

A successful ping with verified MAC/IP association is considered immediately for the existing status sensor. It does not start another TR-064, Mesh or SNMP scan. A missing reply does not create new offline evidence; the existing positive ICMP evidence lifetime and other status sources remain authoritative. A new IP address must first be known. Wi-Fi sleep and ICMP filtering can delay detection. Reachability alone is not proof of personal presence and should not be the only evidence for disarming an alarm. Already-online devices do not generate a new entity update for every ping.

## LAN port presence checks

Only for endpoints wired directly to a configured SNMP-readable switch with no alternate network connection. Examples include a fixed wired computer or a NAS with a single network connection.

- The user must know the direct cabling. FDB reachability alone does not prove it.
- Do not select WLAN devices, routers, repeaters, devices behind additional switches or devices with multiple possible network paths.
- The integration discovers port associations automatically and monitors only suitable, current and unambiguous observations for selected devices.
- An observed link loss may mark a device offline; additional ping checks help verify recovery. A failed query is not automatically a link loss.
- An empty selection disables additional LAN port presence monitoring. Normal device discovery remains active.

## How topology sources work together

AVM Mesh is the baseline. LLDP can establish a direct neighbor; FDB indicates which switch port reaches a MAC address, not necessarily a direct cable. IF-MIB provides port measurements. The integration evaluates these data centrally and distinguishes confirmed links from reachability. WLAN devices do not receive LAN port speeds. The card renders the results without calculating its own topology.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Repeater test failed | Local address, reachability and TR-064 credentials. |
| SNMP authentication or privacy failed | Compare the SNMPv3 user, both protocols and passwords with device settings. |
| SNMP timeout | Local reachability and enabled SNMP access. |
| Device does not reply to ping | Check ICMP support, firewall and other status sources; a missing ping alone does not prove offline status. |
| Port or WLAN value missing | Check supported MIBs or Mesh/repeater data. Missing values are not invented. |
| Unclear topology | Open Network Center, device details and diagnostics. Read-only diagnostics are available under Developer tools → Actions, including `fritzbox_network_insight.topology_diagnostics` and `fritzbox_network_insight.device_details_diagnostics`. |

Never share passwords or unredacted diagnostics publicly. Installation and update instructions: [Marketplace releases](MARKETPLACE_RELEASES.md).
