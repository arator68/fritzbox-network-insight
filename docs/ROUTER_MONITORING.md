# Extended router monitoring — phase 1

**Development feature · Deutsch weiter unten.**

The existing independent router metrics coordinator also publishes the following new values when reported by the configured router:

- WAN access type and physical link status from the existing `WANCommonInterfaceConfig/GetCommonLinkProperties` response.
- Device uptime (seconds) from the existing `DeviceInfo/GetInfo` response, distinct from the existing internet connection uptime.
- An explicitly reported DSL WAN access type enables up to two extra local read-only TR-064 actions per existing router-metrics cycle (normally 60 seconds): `WANDSLInterfaceConfig/GetInfo` and, when synchronization is confirmed, `GetStatisticsTotal`.
- DSL status, current and attainable rates (converted from kbit/s to bit/s), signal-to-noise margin and attenuation (tenths of dB converted to dB), local/remote CRC and FEC counters, retrains, errored seconds and severely errored seconds.

The new DSL line measurements are only published for a currently synchronized (`Up`) line, not for unused DSL hardware on a non-DSL WAN. No zero values are substituted for missing data. Valid zero error counters are retained. The DSL counters are the router's reported totals; they are not error rates and may reset. Existing sensors retain their IDs and meanings. Unsupported/failing DSL actions do not invalidate otherwise available WAN data. No additional polling is scheduled in the host or topology cycle; the existing optional router cycle and its budget are used. Additional reads may increase that optional cycle's duration. No configuration is changed. No public network probe or event log is introduced in this phase.

Entities are registered once the corresponding values are observed, with stable MAC-based IDs, and become unavailable when the current measurement is missing. All seven existing entity languages are supported. Router card, active internet checks and non-DSL-specific deep diagnostics are future steps, after testing real router responses. Router/firmware-specific availability and units must be checked in practice before release.

References: [FRITZ! interfaces](https://fritz.com/pages/schnittstellen), [TR-064 DSL interface](https://fritz.com/fileadmin/user_upload/Global/Service/Schnittstellen/wandslifconfigSCPD.pdf), [Broadband Forum TR-098 model](https://cwmp-data-models.broadband-forum.org/tr-098-1-6-0.html).

## Erweitertes Router-Monitoring — Stufe 1

Der bestehende unabhängige Router-Messzyklus erfasst zusätzlich Anschlussart, physischen WAN-Linkstatus und die Router-Betriebszeit getrennt von der Internet-Verbindungsdauer. Bei ausdrücklich gemeldeter DSL-Anschlussart werden zusätzlich DSL-Status, Synchronisationswerte, Leitungskapazität, Störabstand, Leitungsdämpfung, lokale und entfernte CRC-/FEC-Zähler, Neusynchronisationen und Fehlersekunden ausgelesen.

Es werden höchstens zwei lokale, lesende Zusatzabfragen pro vorhandenen Router-Messzyklus ausgeführt; bei anderen Anschlussarten keine DSL-Abfragen. Nur bei bestätigter DSL-Synchronisation werden Leitungswerte und Fehlerzähler veröffentlicht. Fehlende Werte werden nicht durch Null ersetzt. Gemeldete Nullwerte bei Fehlerzählern sind zulässig; Zähler sind keine Fehlerraten und können zurückgesetzt werden.

Bestehende IDs und die Netzwerkerkennung bleiben unverändert. Nicht vorliegende Messwerte bleiben nicht verfügbar; neue Entitäten werden erst bei beobachteten Werten angelegt. Die Dauer des separaten Router-Messzyklus kann steigen. Keine Änderung der FRITZ!Box-Konfiguration, keine öffentlichen Internet-Probes und keine Auswertung des Ereignisprotokolls in dieser Stufe. Die Darstellung in einer eigenen Router Monitor Card folgt nach dem Praxistest. Modell- und Firmware-Unterstützung sind noch praktisch zu prüfen.

## Phase 2 — reported WAN bandwidth limits

The independent router cycle now also attempts the documented read-only
`WANCommonInterfaceConfig/X_AVM-DE_GetAddonInfos` action, at most once per cycle
if other router observations are available and the physical WAN link is not
explicitly reported inactive. It publishes only positive reported bit/s values:

- WAN synchronization rate (up/down)
- WAN gross rate (up/down): rate possible with the WAN access
- WAN tariff rate (up/down): reported ISP contract limit, when supplied
- WAN L2 rate (up/down): reported rate with shaping

These are distinct from the instantaneous/averaged WAN traffic throughput and
the separately observed DSL synchronization rate or attainable line capacity.
Zero, absent or malformed values do not create substitute sensors. Existing
maximum-rate and throughput sensors retain their sources and IDs. No conversion
from B/s or kbit/s is performed for these already bit/s fields; no deduction from
line capacity or percentage estimate is used. Values are not asserted to match
the FRITZ!Box overview until compared against a real response. Older or
unsupported firmware and permission failures for this optional action do not
erase the existing observations. There is no new external probe or change to
the main coordinator schedule. The additional read can increase optional
router polling time.

Reference: [FRITZ! WAN Common Interface Configuration](https://fritz.support/resources/TR-064_WAN_Common_Interface_Config.pdf)
(section 11, `X_AVM-DE_GetAddonInfos`).

### Stufe 2 — gemeldete WAN-Datenraten

Zusätzlich werden über eine einzige optionale TR-064-Abfrage pro vorhandenem
Router-Messzyklus die Synchronisations-, Brutto-, Tarif- und L2-Datenraten in
beiden Richtungen erfasst, sofern die FRITZ!Box positive Werte in bit/s liefert.
Bei ausdrücklich inaktivem WAN-Link wird nicht abgefragt. Nullwerte,
fehlende Daten und nicht unterstützte Abfragen führen nicht zu geschätzten
Ersatzmessungen. Die bisherigen DSL-Sensoren, Durchsatz- und Maximalraten
mit ihren Quellen und IDs bleiben unverändert.

Praxistest Stufe 1: Die FRITZ!Box 7590 AX mit FRITZ!OS 8.55 meldete alle 19
neuen Router-/DSL-Entitäten. DSL-Synchronisationswerte, Störabstand und
Leitungsdämpfung stimmten mit der DSL-Detailseite überein; die Leitungskapazität
variierte geringfügig zwischen Messzeitpunkten. Die Internetübersicht meldete
davon abweichende Datenraten.

## Phase 3 — bandwidth entity defaults

The phase 2 field test on a FRITZ!Box 7590 AX / FRITZ!OS 8.55 confirmed that
the reported L2 rates (107.455 / 45.512 Mbit/s) match the router's Internet
overview rounded to one decimal place (107.5 / 45.5 Mbit/s). This is an
observed match for this model and firmware, not a universal mapping for
other access types. The WAN and DSL sync rates matched in the same test;
the existing maximum rate and DSL attainable rate also matched.

The new defaults keep the established rates and the L2 readings in the
main sensor list. WAN gross and tariff rates are optional diagnostic entities.
On DSL, WAN sync is also optional when the corresponding DSL sync is
reported as a positive value. DSL attainable rates become optional when
the corresponding established maximum rate is positive. Each direction
is evaluated independently from current observations when constructing
the entity. Non-DSL or missing counterpart observations retain the
available sync/attainable sensor as a primary entity. The original sensor
identities and all measured values are retained; no sources are merged,
and units/rates are not inferred from other measurements.

Optional entities are registered with the diagnostic category and disabled
by default. Home Assistant applies the enabled default only on initial
registration. Already registered entities are not forcibly disabled,
enabled, deleted or renamed; enabled diagnostics appear in the diagnostic
section of the device page. Users may disable or enable them themselves.
All bandwidth and current traffic rate sensors suggest Mbit/s with three
display decimals for new registrations; HA performs the unit conversion
from unchanged native bit/s or B/s readings. Existing user and registry
unit preferences are preserved and can be adjusted in entity settings.
No registry migration, extra polling or topology changes are required.

### Stufe 3 — übersichtliche Datenraten

Der Praxistest mit der FRITZ!Box 7590 AX (FRITZ!OS 8.55) bestätigt:
Die L2-Raten von 107,455 und 45,512 Mbit/s entsprechen gerundet der
Internetübersicht (107,5 und 45,5 Mbit/s). WAN- und DSL-Synchronisation
stimmten ebenfalls überein, genauso die bisherige Maximalrate und die
DSL-Leitungskapazität. Für andere Anschlussarten wird die Zuordnung zur
FRITZ!Box-Oberfläche nicht vorausgesetzt.

L2-Raten und bisherige Maximalraten bleiben reguläre Sensoren. Brutto-
und Tarifraten werden optionale Diagnosesensoren. Bei DSL werden die
WAN-Synchronisationsraten optional, wenn die jeweils entsprechende
DSL-Synchronisation positiv vorliegt. Die DSL-Leitungskapazität wird
optional, wenn die jeweilige bisherige Maximalrate positiv vorliegt.
Download und Upload werden unabhängig bewertet; fehlt die entsprechende
Alternative oder ist sie null, bleibt der vorhandene Sensor regulär.
Alle Messwerte, Quellen und Entitäts-IDs bleiben erhalten.

Optionale Sensoren sind bei der erstmaligen Registrierung standardmäßig
deaktiviert. Bereits registrierte Entitäten werden nicht zwangsweise
deaktiviert, aktiviert, gelöscht oder umbenannt; aktive Diagnosesensoren
erscheinen im Diagnosebereich. Die Aktivierung lässt sich in Home Assistant
selbst einstellen. Für Datenraten wird Mbit/s mit drei Nachkommastellen
als Anzeigevorgabe verwendet, ohne die nativen bit/s- oder B/s-Werte zu
ändern. Bestehende Einheiteneinstellungen bleiben erhalten und können in
den Entitätseinstellungen angepasst werden. Keine Registry-Migration,
Zusatzabfrage oder Änderung der Netzwerktopologie.

## Phase 4 — Router Monitor Card

The [Router Monitor Card](ROUTER_MONITOR_CARD.md) presents existing
router measurements in a separate dashboard card. All rate conversion,
source selection, utilization, and duration decomposition are done in
the entry-scoped backend projection. There are no additional router
queries, changes to entity IDs or changes to the network topology.
