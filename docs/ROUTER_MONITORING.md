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
