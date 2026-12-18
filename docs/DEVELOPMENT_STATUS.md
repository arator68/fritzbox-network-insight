# Switch Monitor Card – Abgleich mit 0.3.0 (03.12.2026)

- Ursprüngliche Vorbereitung `83bcdbf`, Validate #1651 erfolgreich. Feature-Historie und neue stabile/develop-Historie werden zusammengeführt; Performance-Korrektur aus 0.2.0 enthalten. Manifest und Hilfe aus develop übernommen. Keine Änderung an main, stabilem Tag oder veröffentlichtem Paket.
- Karte ohne Switch-Gehäuse, explizit beobachtete physische Ports, generische Port-Symbole, dynamische Auswahl über MAC/ifIndex, aktuelle RX/TX- und Auslastungsbalken, Portdetails und Recorder-Verlauf 1/6/24h, de/en. Bestehende Status-Entitäten um Darstellungsmetadaten ergänzt; keine zusätzlichen SNMP-Abfragen, Entitäten oder Topologie-Berechnungen in JS.
- Neuer Merge-Stand separat validieren; anschließend manuelle Feature-Prerelease und realer HA-Test. Visueller Editor, Gesamtverlauf, Backend-Gerätezuordnung und Tablet-/History-Test offen. Noch kein Merge des Features nach develop.

- Praxistest neuer SG3210 (Hardware 3.30, Firmware 3.30.6): automatische SNMPv3-Erkennung mit AuthPriv SHA-1/AES-128 nach Konfiguration ohne erneuten manuellen Scan erfolgreich. Beobachtete sysObjectID 1.3.6.1.4.1.11863.5.338; sysDescr Omada Access 8-Port Gigabit Switch with 2 SFP Slots, sysName SG3210. LLDP 1 eindeutig zugeordneter Nachbar, FDB 62 Einträge, 11 IF-MIB-Schnittstellen (10 nummerierte Ports, 1 VLAN-Interface); 3 Ports up, 7 down. ENTITY-MIB leer; keine Firmware-/Hardwarewerte daraus ableiten. Klassifikation fehlte, da exakte Modell-OID nicht hinterlegt war. Verifizierte OID ergänzt, Regressionstests für exakte Erkennung und unbekannte benachbarte OIDs; keine Ableitung aus Namen, Herstellerpräfix oder generischem Beschreibungstext, keine Änderung der Topologie oder Pollinglogik. CI und erneuter Praxistest offen. Lokale MAC-/IP-Adressen und Zugangsdaten nicht dokumentiert.

- Nutzerentscheidung: keine fest codierten Modell-OIDs. Die gerade ergänzte SG3210-OID und die bisherige SG3428-Liste aus der Laufzeitklassifikation entfernt. Generische Rolle aus ausdrücklich gemeldeter Switch-Systembeschreibung ohne konkurrierende Geräteart, vollständiger erfolgreicher BRIDGE-/Q-BRIDGE-MIB mit verifiziert gelernten FDB-Einträgen und mindestens zwei unterschiedlichen Bridge-Ports, exakt über ifIndex/ifName mit aktiven IF-MIB-Schnittstellen verbunden. Keine Hersteller-, Modell-, Portnamens- oder Hostnamenregeln, keine zusätzliche Abfrage und keine Topologieänderung. Quelle snmp_switch_evidence; explizite AVM-Mesh-Rolle und manuelle Rolle haben Vorrang. Unvollständige/mehrdeutige Daten oder nur ein belegter FDB-Port ergeben keine neue Klassifikation; vorhandene verifizierte Identität bleibt bei fehlenden Beobachtungen erhalten. Modell/Hersteller nur aus separaten Identitätsquellen, kein Modell aus sysName erfinden. Regressionen für SG3210-/SG3428-Datenform, fremde OID/Interface-Namen, Router/AP, fehlende/inkonsistente Tabellen und AVM-/manuelle Priorität. CI und realer Test offen.

- DNS-Anzeigenamen: bisher fiel die Netzwerkkarte bei inaktiven Hosts auf den TR-064-Namen zurück, da dns_name absichtlich nur einen gegenwärtig vorwärtsbestätigten PTR bei eindeutig aktivem MAC/IP-Besitzer enthält. Neue pro Config Entry gespeicherte MAC-bezogene Namenshistorie (dns_identity) mit getrenntem last_verified_dns_name, display_name und display_name_source. Bestehende DNS-TTL, Eigentümerprüfung und PTR/Forward-Prüfung unverändert; begrenzte IP/PTR-Eigentümerhistorie über Neustart hinweg blockiert bekannte veraltete PTRs bei IP-Neuvergabe. Offline/fehlgeschlagene DNS-Abfrage: zuletzt verifizierten Namen nur anzeigen, nicht als aktuellen DNS-Nachweis ausgeben. Nie verifizierte Offline-Geräte behalten ihren Originalnamen, keine Domain- oder Bindestrich-Konvertierung. Kartenprojektion nutzt Backend-Anzeigenamen, Router-Spezialname hat Vorrang; JS, Topologie, Geräte-/Entitäts-IDs und rohe Gerätenamen unverändert. Entfernung eines Geräts löscht seine Anzeigenamenshistorie, begrenzte Schutz-Historie bleibt zur Vermeidung falscher IP-Neuzuordnung bestehen. Bei Entfernung des Integrationseintrags Store mitlöschen. Regressionen für Offline, Neustart, Namens-/IP-Wechsel, alte PTRs, Storage-Fehler, Löschung und Projektion; CI/Praxistest offen. Erst nach erstmaliger erfolgreicher DNS-Verifizierung steht der historische Name zur Verfügung.

- Schnellere Offline-Erkennung: Praxistest zeigte FRITZ!Box Active=true trotz ausgeschaltetem kabelgebundenem Gerät; optionaler Live-Port-Poll meldete down, presence_monitoring=true, transition_armed=false. Die tatsächliche direkte Verkabelung wurde vom Nutzer bestätigt, bleibt im Code jedoch ausschließlich dynamisch ermittelt. Eine frische eindeutige Live-FDB-/IF-MIB-Beobachtung mit up wird jetzt als initiale Transition-Basis verwendet, wenn der ausgewählte Ethernet-Host und Switch eindeutig sind und der Snapshot jünger als 180 s sowie neuer als der letzte Live-Pollversuch ist. Der erste bestätigte down-Poll kann dadurch bereits Offline-Nachweis liefern; keine zusätzliche up-Abfrage nötig. Alte, wiederhergestellte, mehrdeutige oder nach einem fehlgeschlagenen Poll bereits verbrauchte Snapshots nicht erneut als up verwenden. Bestehende Opt-in-, Konflikt-, Zeit- und positive ICMP/SNMP-Vorrangregeln bleiben; keine hartcodierten Links, keine Intervalländerung, keine Offline-Folgerung aus fehlender Antwort. Vier zusätzliche Regressionen plus angepasster Transition-Test. CI und praktischer Zeitvergleich offen; keine garantierte Offline-Latenz für alle Geräte.

- Zeitstempel Geräteerkennung/Geräteaktualisierung getrennt: DiscoveryTimestampSensor und gespeicherte last_run-Semantik bleiben unverändert (globale/manuelle bzw. gerätebezogene Erkennung). Vorhandener zentraler TR-064-Diagnosesensor erhält die eindeutige Übersetzung „Letzte Geräteaktualisierung (TR-064)“ / „Last device update (TR-064)“, ohne neue zentrale Entität oder Änderung seiner Unique-ID. Jeder Nicht-Router-Host erhält bei Setup und späterer erstmaliger Erkennung einen diagnostischen Timestamp-Sensor host_<mac>_update_timestamp mit stabiler MAC-ID. Er nutzt ausschließlich den tatsächlich vom aktuellen TR-064-Hostdatensatz gelieferten tr064_observed_at-Wert, auch bei inaktiven Hosts; bei nicht gelistetem Host, fehlendem/ungültigem Zeitstempel oder fehlender MAC-Übereinstimmung unbekannt. Keine Aktualisierung aus Ping, Discovery oder Uhrzeit der Sensorabfrage; kein zusätzlicher Netzwerkrequest, keine Persistenz eines künstlichen Zeitstempels. CoordinatorEntity-Verfügbarkeit folgt dem vorhandenen Update-Erfolg; Zeitpunkt ist kein Online-Nachweis. Neue Entitäten können Recorder-Historie vergrößern. DE/EN, Regressionstests; CI/Praxisprüfung offen.

- Switch-Monitor-Karteneditor: Auswahl im HA-Karteneditor über Backend-Gerätenamen, dauerhafte MAC-basierte switch_mac-Konfiguration mittels config-changed, Titel/Spalten/Verlaufszeitraum, de/en. Normale Karte ohne flüchtiges Dropdown; vorhandene YAML-Konfiguration einschließlich port_rows bleibt unterstützt. Doppelte Namen werden anhand MAC unterschieden, nicht verfügbare konfigurierte Switches nicht automatisch ersetzt. Tests für Konfigurationsereignis, Wiederherstellung, Namensauflösung, doppelte Namen und fehlende Geräte. Reale HA-Editor-/Reload-Prüfung offen.

- Switch-Monitor: SG3428 meldet eine VLAN-Schnittstelle mit ifType=6, ifConnectorPresent=true, ifHighSpeed=0, ifSpeed=1 Gbit/s ohne EtherLike-Werte. Die reine Connector-Klassifikation war daher unzureichend. Standardisierte logische IANA-ifTypes haben nun Vorrang; widersprüchliche Geschwindigkeitsangaben benötigen zusätzliche exakte BRIDGE-MIB-Portzuordnung (optionaler Walk im vorhandenen Monitoring) oder EtherLike-MIB-Evidenz, sonst interface_scope=unknown mit begründetem interface_scope_source. Unbestätigte Schnittstellen nicht als physische Ports zählen, Rohsensoren/IDs beibehalten, keine Namens-/Modell-/Portanzahl-Sonderregel. Keine Aussage, dass fehlende Bridge-/EtherLike-Daten allein einen logischen Port beweisen. Betriebszeit/Uptime in Karte lesbar formatiert, sysUpTime-Herkunft als Hinweis; Sensorwert unverändert. Regressionen und Dokumentation ergänzt, reale Portanzahl und zusätzliche Walk-Latenz noch prüfen.

- Performance: regelmäßige Zyklusmessung am vorhandenen TR-064-Diagnosesensor (refresh_cycle mit Gesamtdauer, Startintervall und Phasenzeiten; keine neue Entität). Automatische SNMP-Discovery liest maximal zwei unterschiedliche Ziele je Batch parallel mit getrennten Adaptern; Verarbeitung/Persistenz und Veröffentlichung bleiben seriell. Keine Änderung der Status-/Topologie-Regeln oder Intervalle; keine RMON-Abfragen. Die vorhandenen Einzelquellen-Dauern umfassen teilweise Verarbeitung, die reale HA-Laufzeit muss gemessen werden. Doppelte IF-MIB-Abfragen und vollständige Entkopplung noch offen, keine voreilige Wiederverwendung älterer Statusmessungen. Verlaufsgrafik: responsive Breite bei kompakter Höhe, lesbare Achsen, runde Skalierung, feinere Zeitticks, dezente Flächen und RX/TX-Spitzenwerte; Datenlücken erhalten, keine zusätzlichen Abfragen. CI/Praxistest offen.

- Performance-Praxismessung: einfacher Zyklus 11,811 s; erweiterter 37,125 s, davon WLAN 9,021 s, Repeater 8,882 s, SNMP 8,797 s. Optionale WLAN-, Repeater-, TP-Link- und periodische SNMP-Erkennung in pro Config Entry verwaltete, nicht überlappende Hintergrundaufgaben ausgelagert. Hauptzyklus wartet nicht auf deren Netzwerkreads; Ergebnisse werden kurz unter Lifecycle-Lock in aktuelle Cache-/Identitätsdaten übernommen und beim nächsten regulären Zyklus projiziert. SNMP-Ziel-IP, eindeutige IP-Zuordnung, aktuelle Optionen, MAC und neuere manuelle Ergebnisse vor Anwendung prüfen. SNMP-Zugriff weiterhin über vorhandenen Lock und maximal zwei Targets pro Batch. Ereignis-FDB und AVM Mesh bleiben zunächst im Hauptzyklus. Optionale Laufzeiten getrennt als optional_refreshes am bestehenden TR-064-Diagnosesensor. Keine RMON-Abfragen, keine zusätzlichen Entitäten, keine Intervalländerung. Effektive Messdauer, verzögerte Projektion, Status-/Topologie-Praxistest und mögliche Router-/SNMP-Konkurrenz noch zu prüfen.

- Switch-Monitor-Start: Erste Abfrage einmalig unmittelbar nach Verfügbarkeit verifizierter SNMP-Switch-Ziele über Config-Entry-eigene Hintergrundaufgabe und regulären Coordinator-Refresh. Keine Wartezeit im HA-Setup, keine zusätzlichen Entitäten, keine gespeicherten Zählerbaselines als Live-Daten. Karte verwendet bei konfiguriertem Switch vorhandenen Backend-Gerätenamen auch vor ersten Portdaten und zeigt neutral ausstehende Messwerte. Fehlende Messwerte bleiben fehlend; reguläre Wiederholungen unverändert. Tests ergänzt, tatsächliche Startlatenz noch messen.

- Langzeittest 04.12.: HA meldete sporadische WLAN-Kanalsensor-Aktualisierung 2,028 s (4-mal) und PySNMP-CFB-DeprecationWarning. WLAN-Projektion pro MAC nun einmal beim zentralen Publish über PublishedWlanViews (Rohbeobachtungen, numerische Metriken und Verbindungsmetadaten). Entitätserstellung, Sensorwerte/Attribute und Statusdetails lesen nur veröffentlichte Daten; bestehende Quellenwahl, Einheiten, Entity-IDs und Offline-/Unknown-Regeln bleiben. Cache vollständig pro Veröffentlichung ersetzt, keine zusätzlichen Netzwerkanfragen. Regressionen zu Wiederverwendung und Lebenszyklus. Ursache der sporadischen Laufzeitwarnung noch nicht abschließend belegt, tatsächliche Verbesserung nach Installation messen. PySNMP-Abhängigkeit separat prüfen; keine Warnungsunterdrückung.

- TR-064-Performance: FritzBoxClient verwendet eine eigene langlebige FritzConnection je Router statt erneuter API-Initialisierung pro Hostscan. Frische XML-Hostliste und Routermetriken weiterhin pro Zyklus, keine geänderten Intervalle. Synchroner Lock schützt auch nach Executor-Abbruch; Auth-/Transportfehler verwerfen die Instanz, nächster Zyklus verbindet neu, keine Wiederholung innerhalb eines fehlgeschlagenen Zyklus. Fehlende-Geräte-Verifikation unverändert separat. Diagnose tr064_phases unterscheidet Verbindungsaufbau, Hostliste und Routermetriken; kein erfundener Aufbauwert bei Wiederverwendung. PySNMP-Versionsanforderung unverändert (HA 7.1.27, cryptography 50.0.2; Upstream-CFB-Fix vorhanden, HA-Pin beachten). Regressions- und Praxistest erforderlich.

- Router-Messwerte vom TR-064-Hauptzyklus getrennt: unabhängiger RouterMetricsCoordinator (60 s, Config-Entry-eigener früher Start), eigene wiederverwendete TR-064-Verbindung mit eigenem Lock. Bestehende Router-Sensoren abonnieren direkt den Messwert-Coordinator; neue beobachtete Metriken werden unmittelbar registriert. Keine Wiederverwendung alter Messwerte bei Fehlern, keine Änderung der Einheiten/IDs/Quellen, Router-Metadaten weiterhin für Registry verfügbar. Gemeinsames Limit von zwei Zusatzabfragen; Router-Metriken in optional_refreshes.router_metrics diagnostiziert. ICMP und Online-/Offline-Regeln unverändert. Basiswerte 04.12.: TR-064 4,634 s (Hosts 2,688 s, Router-Metriken 1,942 s), Hauptzyklus 7,049 s; erwarteter Hauptzyklus ohne Metriken ca. 5,1 s, noch nicht im Betrieb gemessen. Separate Verbindung verursacht einmalig eigenen Aufbau.

- ICMP-Performance: Maximal acht bereits fair ausgewählte lokale IPv4-Ziele jetzt in einer parallelen Gruppe statt zweimal vier. Einzelprobe unverändert (ein Paket, Timeout 1 s, äußerer Timeout 3 s, Mindestabstand 60 s); ARP/MAC-Verifikation und ausschließlich positive ICMP-Evidenz unverändert. Keine zusätzlichen Ziele, Pakete oder Entitäten. Live-Port vor ICMP bleibt bewusst erhalten, da Portverlust die Probeauswahl beeinflusst. Messung vor Änderung 04.12.: Hauptzyklus 4,950 s, ICMP 2,009 s, TR-064 1,876 s, Router-Monitoring separat 1,524 s. Erwartet bei zwei bisherigen Timeout-Gruppen etwa 1 s Einsparung; im Betrieb noch prüfen. Barrieretest stellt sicher, dass alle acht Probes vor Abschluss einer Einzelprobe starten und Nichtantworten keine Statusevidenz erzeugen.

- SNMP-IF-MIB-Deduplizierung (erste Stufe): FDB und Port-Telemetrie teilen innerhalb derselben authentifizierten Discovery-Session einen frischen ifName-Walk. Gilt für vollständige und ereignisgesteuerte Discovery. Gemeinsamer Walk mit 3-s-FDB-Budget und Port-Telemetrie-Zeilengrenze, bei unvollständiger Tabelle kann FDB seinen bisherigen größeren Walk ausführen; Telemetrie behält bei Fehlschlag ihren separaten 6-s-Walk. Keine Wiederverwendung über Scans/Hosts, keine geänderte Evidenz oder Messwertalter. Live-Port-GET (ifName/ifOperStatus) und unabhängiges Switch-Monitoring bleiben bewusst separat; zeitversetzte Abfragen nicht durch alte Messwerte ersetzen. Regressionen zu einem gemeinsamen Walk, Fehlerfall und Scangrenzen ergänzt. Effekt auf SNMP-Dauer im Betrieb noch messen.

- SNMP gemeinsame Leseschicht: neuer begrenzter GETBULK-Spaltenleser für Switch-Monitoring und die fünf gemeinsamen IF-/BRIDGE-MIB-Spalten in der Topologie (ifName, ifOperStatus, ifHighSpeed, ifSpeed, dot1dBasePortIfIndex). Topologie versucht GETBULK innerhalb eines Teilbudgets und fällt bei Fehler, leerer oder zu großer Tabelle auf den bisherigen GETNEXT-Leser innerhalb des ursprünglichen Gesamtzeitlimits zurück. Keine Mischung von Teilantworten, keine Wiederverwendung älterer Messwerte. Monitoring-Raten, Zeitstempel, Sperren, Intervalle und Live-Port-GET bleiben unverändert. Tatsächliche Zusammenführung zeitlich zusammenfallender Monitoring- und Topologiescans ist noch offen; die gemeinsame Transportschicht ist die Voraussetzung, kein scanübergreifender Cache. Tests für Bulk-Erfolg, Fallback, Grenzen und Originalwerte ergänzt. Vorherige SNMP-Praxismessung 8,242 s, Hauptzyklus 4,813 s, ICMP 1,003 s.

- Gemeinsame periodische SNMP-Sitzung: Wenn das 60-s-Switch-Monitoring fällig ist und der reguläre 300-s-Topologiescan noch nicht gestartet ist, kann der Monitoring-Aufruf den fälligen Topologiescan unter der bestehenden SNMP-Sperre mit ausführen. Identische MAC/IP/Zugangsdaten erforderlich. Beide Verbraucher teilen nur fünf vollständige GETBULK-Spalten innerhalb desselben authentifizierten Worker-Loops, nach initialer Uptime-Messung; keine scanübergreifende Speicherung. Counter, Uptime und Live-Port bleiben eigene frische Messungen, gemeinsame Spalten behalten ihren Messzeitpunkt. Unvollständige gemeinsame Reads fallen auf die getrennten Leser zurück, erfolglose gemeinsame Monitoring-Snapshots auf reguläres Monitoring. Die bestehenden 15-s-Discovery-Grenzen, MAC-Prüfungen, konservativen Topologie-Zeitstempel und 60/300-s-Intervalle bleiben erhalten. Gemeinsames Monitoring ist auf 10 s pro Ziel begrenzt; bei bereits laufender Topologie wird separat gelesen. Diagnoseattribut shared_if_mib_columns zählt geteilte erfolgreiche Spalten. Tests für Sitzungstrennung, Fehler, separate Counter und Monitoring-Fallback ergänzt. Wirkung und Häufigkeit gemeinsamer Scans im Betrieb noch prüfen.

- SNMP-Performance-Diagnose: zentraler TR-064-Sensor erhält snmp_activity mit getrennten letzten Topologie- und gemeinsamen Worker-Ergebnissen je MAC, Monitoring-Dauer je MAC, Join-Annahme/Ersatzmessungen und Lock-Wartezeit. Gemeinsame Worker messen Topologie-Walk, Monitoring, Gesamtdauer, erfolgreiche gemeinsam genutzte Spalten, Spaltenergebnisse und Summe der Spaltenlaufzeiten (parallel, nicht additiv zur Gesamtdauer); tatsächliche GETNEXT-/Monitoring-Bulk-Fallbacks gezählt. optional_refreshes.switch_monitoring zeigt gesamte Monitoring-Zyklusdauer inklusive Wartezeit und ggf. Join. Gemeinsame Diagnose bleibt bei späteren unabhängigen Messungen erhalten; keine Credentials oder Rohdaten, keine Änderung an Abfragen, Intervallen oder Statuserkennung. Vorherige Praxismessung SNMP 15,862 s (Modus nicht nachgewiesen), Hauptzyklus 3,674 s. Tests für getrennte Diagnose, Kopien und Löschung ergänzt.

- RMON Stufe 1: manuell aufrufbare, ausschließlich lesende Aktion rmon_diagnostics für verifizierte SNMPv3-Switches. RFC 2819 historyControlTable und begrenzte etherHistoryTable-Vorschau; Zuordnung ausschließlich über gemeldete ifIndex-OID, gültige Control-Einträge und exakte Sample-Indizes. Leere/fehlende Tabellen nicht als Nachweis fehlender RMON-Unterstützung behandeln. GETBULK, begrenzte Zeilen und Laufzeit, gemeinsame SNMP-Sperre mit sofortigem snmp_busy bei Belegung. Keine SETs, keine zyklischen Zusatzabfragen, keine Entitäten, keine RX/TX-Schätzung, keine Änderung der bisherigen Karte. Deutsche/englische Aktionsbeschreibung und Regressionstests. Hardware-Unterstützung und tatsächliche History-Werte noch im Betrieb prüfen.

- RMON Stufe 2: Switch-Karte lädt auf ausdrücklichen Klick RMON-Verlauf für ausgewählten beobachteten ifIndex via bestehender rmon_diagnostics-Aktion (optional if_index); ohne Portparameter bleibt Diagnosevorschau unverändert. Backend bereitet bis zu den begrenzten auslesbaren History-Zeilen pro gültigem Control getrennte Kurven für gemeldete Auslastung und Mindestdatenrate (Counter32 kann überlaufen, Intervall durch benachbarte TimeTicks bestätigt) vor. Keine RX/TX-Aufteilung, keine erfundenen Zeitstempel; X-Achse echte Sample-Indizes, Lücken bleiben sichtbar. RMON-Auswahl erscheint erst bei verfügbaren Messwerten, sonst bleibt HA-Verlauf erhalten. Manuelle Lade-/Wiederholungsaktion, keine periodischen Abfragen oder SETs. Mehrere History-Controls getrennt auswählbar, keine Vermischung. Bei mehreren HA-Instanzen nur eindeutig zuordenbare MAC oder explizite entry_id. Deutsch/Englisch, Regressionstests. Praxistest SG3428 130/130, Port 49153, 60 s; SG3210 leere Controls. UI-Laufzeit noch zu prüfen.

- RMON-Kartenregression nach Installation: lokale Variable metric in _render überschattete die bestehende metric()-Funktion (Temporal Dead Zone); bei vorhandenen Ports brach der gesamte Render-Vorgang ab. Umbenennung in metricSelect, vollständiger Render-Regressionstest für zwei Switch-Karten in EN/DE mit Portdaten und RMON-Schaltfläche. Keine Änderung der Integrationserfassung oder der RMON-Abfrage. Erneuter Praxistest erforderlich.

- RMON Stufe 3: optionale zeitliche Rekonstruktion aus zwei zeitnahen sysUpTime-Abfragen derselben SNMP-Sitzung, UTC-/Monotonie-Abgleich und Prüfung auf konsistente Sample-Abstände, Aktualität und plausible Laufzeit. Bei unklarer Zeitbasis (Reset, Wrap, fehlende Antwort, unstimmige Abstände) unverändert Sample-Indizes. Zeitpunkte als rekonstruierter Intervallbeginn gekennzeichnet; HA-Zeitzone zur Darstellung. Backend berechnet Minimum, arithmetischen Mittelwert und Maximum je RMON-Messgröße aus gültigen Werten. Zeitraum, native SVG-Tooltips für echte Messpunkte, Flächendarstellung analog HA-Verlauf; HA-Verlauf zusätzlich Beobachtungsstatistik und Tooltips. Keine periodischen Zusatzabfragen; zwei optionale kurze Uptime-Abfragen nur beim manuellen RMON-Portabruf. Diagnose ohne Port unverändert. Tests für Zeitfallback, Statistik und vollständiges Kartenrendering. Praxistest offen.

- RMON-Zeitdiagnose: SG3428 mit rekonstruierter Zeitachse im Praxistest bestätigt, SG3210 fällt auf Sample-Indizes zurück. Bei manuellem Portabruf nun konkrete Ablehnungsgründe, Status der Uptime-Abfragen, beide Uptime-Zeitanker mit RTT, Differenzen zur Monotonie/UTC, erste/letzte Sample-Ticks, Alter und erste Abstandsabweichung inkl. Anzahl. Alle bisherigen Grenzwerte unverändert; keine zusätzlichen SNMP-Abfragen. Kennzahlen in beiden Verlaufsansichten auf maximal drei Nachkommastellen begrenzt, Backend-Werte unverändert. Diagnose des SG3210 noch ausstehend.

- RMON-Zeitachse differenziert: reale SG3210-Diagnose 91 Samples, 87/100 s statt 60 s an zwei Stellen, letzte Probe 41,47 s alt, Uptime-Anker konsistent. Positive Abstandsabweichungen bei sonst bestätigter Zeitbasis verhindern nicht mehr die gesamte UTC-Rekonstruktion. Vorangehende nicht eindeutig normgerechte Intervalle und letzte noch nicht bestätigte Probe bleiben als Zeitpunkte mit fehlenden Kurvenwerten und Qualitätsgrund erhalten; keine Division durch vermutete Intervalllänge, keine Einbeziehung in Statistik. Zeitbereich nur bestätigte Intervalle; Lücken und Hinweise in DE/EN, Tooltip mit Qualitätsgrund. Überlappende/rückläufige oder vollständig unbestätigte Abstände, fehlende/inkonsistente Uptime und zu alte Daten behalten konservativen Fallback. Regression anhand der 91 beobachteten Zeitstempel (88 gültige Intervalle erwartet), keine zusätzlichen Abfragen. Installation/Praxistest offen.

- RMON Stufe 4 (04.12.2026): Nutzer-Praxistest SG3210 Port 3: 104 Samples, 101 gültig, 2 unsichere Intervalle, 1 unbestätigt; Mindestdatenrate Mittel 0,255 / Maximum 1,108 Mbit/s, gemeldete Auslastung Mittel 0,022 / Maximum 0,11 %. Port 1: 126 Samples, 125 gültig, alle angezeigten RMON-Datenraten null; Rohdatenabgleich weiterhin offen. Automatischer RMON-Portabruf bei verbundener Switch-Karte und Portwechsel, Wiederholung 60 s nach Abschluss; bei verborgenem Browser-Tab pausiert, bei DOM-Trennung Timer entfernt. Pro Karteninstanz höchstens eine laufende RMON-Anfrage, veraltete Antworten nach Portwechsel/Trennung verworfen; bestehende Backend-SNMP-Sperre bleibt unverändert. Busy/Fehler behalten zuletzt geladene Daten, erneuter Versuch im nächsten Intervall; manuelles Refresh-Symbol bleibt. Explizite HA/RMON-Quellenwahl, Recording und Messgröße bleiben bei Aktualisierung erhalten, letzte erfolgreiche Abfrage als lokalisierter Zeitpunkt; Hinweis abhängig von Messgröße. Keine zusätzliche periodische Backend-Aufgabe, keine SETs, keine Topologie- oder IF-MIB-Änderung. Zusätzliche RMON-Leseabfragen nur bei aktiver Karte; mehrere Karten können getrennte Anfragen stellen, Backend-Sperre verhindert überlappende SNMP-Zugriffe. Frontend-Lifecycle-Regressionen ergänzt; CI und erneuter HA-Praxistest offen.

- HA-Recorder-Verlauf in Switch-Karte: automatisches Laden bei sichtbarer HA-Quelle, Quellenwechsel zu HA, Port- und Zeitraumauswahl (1/6/24 h). Ein laufender Recorder-Request pro Karte; veraltete Antworten bei Auswahlwechsel/Trennung verwerfen, erneuter Render löst keine doppelten Requests aus. Fehler sichtbar, manuelles Aktualisierungssymbol für Wiederholung. Keine neue periodische Recorder-Abfrage; RMON-Aktualisierung und Backend unverändert. Frontend-Regressionen ergänzt; CI/Praxistest offen.

- Switch-Karte Verlaufsbedienung: beide Quellen jederzeit auswählbar, Home Assistant initiale Standardquelle, Quellenwahl bleibt bei Portwechsel, RMON-Erfolg, leeren Daten oder belegtem SNMP erhalten. Ein gemeinsames manuelles Refresh-Symbol ruft nur die ausgewählte Quelle ab. RMON-Status und letzter erfolgreicher RMON-Abruf nur in RMON-Ansicht; bei belegtem SNMP keine irreführende Leermeldung. Automatische Abrufe und Backend unverändert. Regressionen zu Quellenwahl, Einzel-Button, Request-Routing und leeren RMON-Daten ergänzt; CI/Praxistest offen.

- RMON-Portabruf (04.12.2026): SG3428 Port 1, gültiger Control 1, 130 gewährte Buckets, alle vier History-Spalten row_limit und keine Samples. Ursache: globaler etherHistoryTable-Walk mit 512-Zeilen-Grenze. Portbezogene Abfrage beschränkt jetzt jede History-Spalte auf den OID-Unterbaum des tatsächlich aktiven, exakt zugeordneten History-Index; mehrere Aufzeichnungen getrennt, 512 Zeilen pro Spalte und Aufzeichnung sowie vorhandene SNMP-Zeitbudgets/Sperre bleiben. Spaltenstatus pro Aufzeichnung, globale Zusammenfassung bei unterschiedlichen Ergebnissen mixed. Ungefilterte Diagnose behält bisherigen begrenzten Tabellenwalk. UI unterscheidet fehlende/inaktive Aufzeichnungen, Lesefehler und row_limit in DE/EN. Regressionen für zwölf volle Aufzeichnungen, zwei Controls desselben Ports, getrennte Spaltenfehler und weiter wirksame Begrenzung. Keine SETs oder Zeitachsen-/Statistikänderung; CI und erneuter SG3428-Praxistest offen.

- RMON-Neuversuch (04.12.2026): Nutzer beobachtete verzögerten, schließlich erfolgreichen automatischen Abruf bei snmp_busy. Karten-Timer verwendet bei genau diesem Status 5 s statt 60 s; erfolgreiche Abrufe und sonstige Fehler weiterhin 60 s nach Abschluss. DE/EN-Hinweis nennt die Wiederholungszeit. Keine Änderung der SNMP-Sperre, kein paralleler Request pro Karte, bestehende Portwechsel-/Sichtbarkeits-/Disconnect-Regeln bleiben. Regression prüft 5-s-Neuversuch und Rückkehr zum 60-s-Takt. CI und Praxistest offen.

- FDB-Aktivitätsdiagnose (04.12.2026), Ausgangsbasis exakt dev.1723 (Rollback-Commit 7e2cdc7, Release dev.1742). Nutzer bestätigte Logbook-Testmeldung am bestehenden FDB-Zeitstempelsensor in HA-Aktivitätsdetails. Optionale Protokollierung über logbook.log je abgeschlossenem periodischen/ereignisgesteuerten FDB-Versuch, auch bei erfolglosen oder verworfenen Resultaten. Zuordnung über vorhandene Registry-Unique-ID des Refresh-Sensors je Config Entry, daher auch bei umbenannter Entität. Deutsche/englische Meldung nach HA-Systemsprache, vorhandene tatsächliche FDB-Eintragszahl/Quelle bei Erfolg, vorhandene gemessene SNMP-Gesamtdauer (nicht reine FDB-Dauer), sichere Fehlercodes bei Misserfolg. Kein Log bei fehlendem Dienst oder noch nicht registrierter Entität, kein permanentes Log bei nicht fälligen/busy Scans, keine zusätzliche Entität/Netzabfrage, unveränderte SNMP-Abfrage, Zeitstempel und Topologie; Logbook-Fehler isoliert. Manuelle Geräteerkennung nicht Bestandteil dieser ersten Erweiterung. Separate Aktivitätsereignisse, keine nachträgliche Ergänzung bestehender Zustandsereignisse. Regressionstests und Praxistest erforderlich.

- FDB-Aktivitätskontext (04.12.2026): Nutzer-Praxistest bestätigt periodische FDB-Meldungen SG3428 55 Einträge/2,630 s und SG3210 61 Einträge/6,160 s, jedoch separate HA-Aktivitätszeilen. Logbook-Aufrufe erhalten nun einen pro Coordinator bis zur nächsten regulären FDB-Sensor-Publikation gemeinsam genutzten Home-Assistant-Context. FDB-Zeitstempelsensor übernimmt diesen unmittelbar vor der regulären Zustandsveröffentlichung bzw. bei Anlage; Verbrauch einmalig, nachfolgende Publikationen erhalten keinen alten FDB-Kontext. Andere Sensoren, SNMP-Transport, Zeitstempelwerte, Scanintervalle und Entitäten unverändert. Fehler bleiben eigenständige Logbook-Ereignisse auch ohne neuen Zeitstempel. Zusammenhang im Backend getestet; ob HA-Frontend die Meldungen im Bereich Was ist passiert zeigt oder weiterhin separat auflistet, muss Praxis bestätigen. Keine Änderung des HA-Frontends.

- FDB-Aktivitätszusammenfassung (04.12.2026): Nutzer-Praxistest der Context-Zuordnung zeigt nur generische Aktion unter Was ist passiert, keine Switch-Texte; einzelne Meldungen bleiben in der Liste. Context-Verknüpfung und Sensor-Hook vollständig zurückgenommen. Je periodischem bzw. ereignisgesteuertem FDB-Durchlauf lokale Sammlung abgeschlossener Switch-Ergebnisse, genau ein gemeinsamer Logbook-Eintrag nach dem SNMP-Lock mit Erfolgsanzahl und individuellen Details einschließlich Fehlversuchen und verworfenen Resultaten. Keine Meldung ohne abgeschlossene Versuche; kein persistenter Puffer, keine zusätzliche Abfrage, unveränderte Zeitstempel-/Topologielogik und Entitätsanzahl. Regulärer Zustandswechsel bleibt eigener HA-Eintrag. Tests zu gemischten Resultaten, getrennten Zyklen, leerem Durchlauf, optionalem Logbook und Coordinator-Aufrufen angepasst. CI und Praxisprüfung offen.

- FDB-Performance-Diagnose (04.12.2026): Nutzer-Praxistest bestätigt eine gemeinsame Logbook-Meldung je Zyklus, jedoch wiederholt 0/2 akzeptierte FDB-Abfragen. Identische FDB-/SNMP-/Transport-Blobs gegenüber dev.1723; drei Sekunden je GETNEXT-Spalte und parallele andere SNMP-Walks als mögliche, nicht bewiesene Ursache. Ausschließlich Messinstrumentierung: pro tatsächlich gelesener FDB-Spalte Methode, Ergebnis, empfangene Zeilen (bei Timeout ausdrücklich nur Diagnose, keine Annahme der Teilwerte), Dauer und GETNEXT-Zeitlimit; gemeinsame ifName-Wartezeit separat. In bestehender TR064-Refresh-Diagnose unter snmp_activity -> topology/joint -> MAC -> fdb_read. Bestehende Logbook-Meldung unterscheidet tatsächliche Sitzung mit/ohne gemeinsamem Monitoring anhand Worker-Mode; fehlende Worker-Daten nicht erfunden. Keine Änderung der Transportart, Zeitlimits, Parallelität, FDB-Akzeptanz, Topologie, Entitäten oder Scanintervalle. Tests zu vollständigem Walk, Timeout mit Teilzeilen und Session-Modus ergänzt. Vergleich realer Zyklen noch ausstehend; erst danach gezielte Änderung für Stabilität.

- Architekturregel Karten/Abfragesteuerung (04.12.2026): Nutzer fordert strikt passive Karten. Netzwerkabfragen, Messwert- und Topologieauswertung ausschließlich im Backend; keine durch Karten ausgelösten Netzwerkabfragen, kein Frontend-Netzwerkpolling, keine Laststeigerung durch Anzahl Browser/Tablets. Lesender Zugriff auf bereits publizierte Daten/Recorder zulässig. Praxis-Diagnose joint: beide Switches vier FDB-Spalten Timeout nach 3 s, jeweils 46 BRIDGE-Port-/Status-Zeilen empfangen. Stufe 1: Switch-Karte entfernt sämtliche RMON-Serviceaufrufe und Timer, inklusive manueller RMON-Refresh; RMON-Tab bleibt mit ehrlichem Hinweis vorübergehend pausiert bis zentraler Bereitstellung. HA-Recorder unverändert. Monitoring verwendet ausschließlich unabhängige SNMP-Sitzung unter bestehendem Lock, kein Join mehr im Monitoring-Scheduler. FDB-Transport, Zeitlimits und Diagnosen unverändert für kontrollierten Vergleich; keine neuen Entitäten. Karten-Audit: Map-Karte liest topology_view und network_center_entries aus Backend (kein direkter Netzwerkgerätezugriff), besitzt jedoch eigenen Snapshot-Refresh-Timer; auf Backend-Publikation umstellen als eigene Folgestufe. Topologie-Dialog keine eigenen Netzwerkaufrufe gefunden. RMON-Service bleibt für explizite Diagnose in HA erhalten; zentrale RMON-Abfrage und passiver Datenvertrag folgen erst nach FDB-Stabilität. Tests für passive Switch-Karte, getrennte Sitzungen, vorhandene Recorder-Funktion und Counter-Baselines. CI/Praxis offen.

- Stabile FDB-Ausgangsbasis gesichert (04.12.2026): Commit 3b0eab6270fdd4b01ec9d813972c1c6562196a2f, Validate #1752 erfolgreich. Exakter Sicherungsbranch backup/fdb-stable-2026-12-04. Nutzer-Praxistest: 18:50/18:57/19:00/19:05 jeweils 2/2 FDB-Abfragen erfolgreich, SNMP ohne Monitoring; weitere sechs im Screenshot 20:17 bis 20:40 ebenfalls 2/2, einschließlich ereignisgesteuert 20:17. Insgesamt 20/20 beobachtete Switch-Abfragen in diesen beiden Stichproben, keine Aussage über nicht gezeigte Zwischenzyklen. Regelmäßige SNMP-Gesamtdauer SG3428 2,567–2,702 s, SG3210 5,690–5,903 s; ereignisgesteuert 1,965 bzw. 5,715 s. Getrennte Sitzungen und entfernte Karten-RMON-Abfragen gemeinsam als wirksame Entkopplung bestätigt; Einzelbeiträge nicht isoliert. FDB-Zeitlimits unverändert lassen. Entwicklungsreihenfolge: (1) zentrale Priorisierung und Serialisierung sämtlicher Netzwerkabfragen mit FDB-/Topologie-Vorrang, (2) Network Center auf backendgesteuerte Snapshot-Publikation ohne Karten-Polling, (3) RMON zentral und bedarfsunabhängig bereitstellen, mit sicheren Grenzen und ohne zusätzliche Last pro Browser, (4) passiven RMON-Tab reaktivieren und Datenvertrag testen, (5) Entitätsbudget erst danach separat optimieren. Jede Stufe einzeln validieren und im Betrieb FDB-Ergebnisse vergleichen. Keine Wiedereinführung gemeinsamer Monitoring-/Topologiesitzungen. RMON in Karte weiterhin vorübergehend pausiert. Dieser Commit dokumentiert ausschließlich den bestätigten Praxisstand, keine Laufzeitänderung.

- Zentrale SNMP-Priorisierung, Stufe 1 (04.12.2026): Ausgangsbasis gesicherter Praxisstand 3b0eab6. Coordinator reserviert den nächsten freien SNMP-Slot für fällige periodische/ereignisgesteuerte Topologiearbeit bzw. bereits geplanten Topologie-Task; nur aktiv konfigurierte, aktuell eindeutig adressierte Ziele bei erfolgreichem Hostscan. Laufende SNMP-Abfragen werden nicht abgebrochen. Automatisches Switch-Monitoring prüft Vorrang vor und nach Lock-Erwerb, verwendet vorhandene begrenzte Deferred-Snapshot-Logik (keine künstlichen Messwerte), Diagnose reason topology_priority. Explizite Standard-Monitoring- und RMON-Diagnoseaktionen respektieren Vorrang mit bestehendem snmp_busy-Resultat. Keine Änderung FDB-Abfrage, Zeitlimits, Intervalle, Sessiontrennung, Karten oder Entitäten. Fällige Topologie läuft über bestehenden Scheduler; kein neuer Timer. Manuelle Geräteerkennung und SNMP-Konfigurationstest besitzen noch eigene Netzwerkpfade; separate Folgestufe für gemeinsame Steuerung erforderlich. Tests für Priorität, ungültige Ziele, Vor-/Nach-Lock-Prüfung, Counter-Baseline und beide Diagnoseaktionen ergänzt. CI und Praxis offen.

- Zentrale SNMP-Abfragesteuerung, Stufe 2 (04.12.2026): Nutzer-Praxistest bestätigt stabile FDB-Abfragen und aktuelle Switch-Monitoring-Werte unter Stufe 1; RMON-Altanzeige verschwand nach Browser-Reload (alte JS-Version). Manuelle Geräteerkennung (global und je Host) sowie SNMP-Konfigurationstest laufen jetzt über denselben per-Config-Entry-Lock mit Prüfung des Topologie-Vorrangs vor/nach Lock-Erwerb, begrenzter Lock-Wartezeit 15 s und Ziel-/Konfigurationsprüfung vor/nach I/O. Nur aktiv konfigurierte SNMP-Geräte beim Discovery-Button; expliziter Verbindungstest auch für deaktivierte Konfiguration möglich wie bisher. SSDP bleibt unabhängig. Zurückgestellter manueller Discovery-Lauf wird nicht als vollständiger no_response-Lauf gespeichert; übersetzte HA-Fehlermeldung mit Wiederholungsmöglichkeit, keine Veröffentlichung partieller Resultate. Verbindungstest meldet busy/target_changed gesondert (DE/EN). Bei Abbruch oder bestehendem 10-s-Discovery-Limit wird der tatsächliche SNMP-Worker unter Lock zu Ende abgewartet, Ergebnis bei Timeout verworfen; keine konkurrierende Sitzung durch noch laufenden Thread. Automatischer FDB-Transport, Zeitlimits, Intervalle, Karten, Entitäten unverändert. Tests für Priorität, Lock, Zielwechsel, Abbruch, Timeout, manuelle Serialisierung und Verbindungstest ergänzt. CI und Praxis offen. Keine globale Serialisierung über mehrere Config Entries und keine Änderung der bisherigen automatischen Worker-Abbruchbehandlung in dieser Stufe. Nächste Schritte: passive Network-Center-Publikation, zentrale RMON-Datenbereitstellung.

- Praxistest und passive Network-Center-Publikation (04.12.2026): Validate #1758 nach Testkorrektur installiert. Nutzer bestätigt manuelle SG3428-Erkennung 21:19, SNMP-Verbindungstest erfolgreich, danach reguläre FDB 21:22 mit 2/2 Erfolg (SG3428 53 Einträge/2,545 s; SG3210 61/5,743 s). Konfliktfall bei gleichzeitigen Anforderungen noch nicht praktisch geprüft. Network Center erhält jetzt eine vom Coordinator bei Datenpublikation einmal zentral erzeugte und eingefrorene Präsentationsprojektion je Entry über authentifizierte HA-WebSocket-Subscription, unabhängig von Anzahl Karten/Browsersitzungen. Initialer Cache-Stand, nur geänderte Snapshots, saubere Abmeldung bei Kartenabbau/Entry-Wechsel, Entry-Unload/Reload und Mehr-Entry-Auswahl berücksichtigt. Kein Frontend-Netzwerkpolling; refresh_seconds wird nicht mehr verwendet. Bestehende manuelle topology_view- und network_center_entries-Dienste bleiben kompatibel; Editor liest Instanzliste nur bedarfsweise. Keine neuen Entitäten, keine Änderung der FDB-/SNMP-Netzabfragen, -Intervalle, -Zeitlimits oder Topologieauflösung. Tests für Cache, Subscriber-Anzahl, Lebenszyklus und Frontend-Subscription ergänzt. CI und Praxis offen. RMON weiter pausiert; zentrale RMON-Publikation folgt. Offener Wunsch des Nutzers: FDB-Aktivitätsmeldungen später deutlich kürzen (z. B. 2/2 erfolgreich), Details weiterhin separat verfügbar; lange Meldung füllt derzeit HA-Aktivitätsbereich. Keine Änderung der Aktivitätsformatierung in dieser Stufe. ICMP-Zeitstempel nach Neustart unbekannt, separat prüfen; keine Änderung ICMP-Logik.

- Switch-Monitoring-Anzeige (04.12.2026): Nutzer meldet verzögerten Start und kurzzeitig fehlende Live-Balken. Codeprüfung: Backend erhält bei lokal zurückgestellter Abfrage den letzten gültigen Snapshot mit originalem completed_at innerhalb MAX_SAMPLE_GAP (180 s), Karte filterte jedoch alle nicht-observed Messwerte aus. Korrektur ausschließlich Darstellung: explizit deferred_snmp_busy markierte, vom Backend noch bereitgestellte RX/TX- und Auslastungswerte für zuvor aktive Ports sichtbar, gedämpfte Balken, gelber Hinweis und Tooltip mit ursprünglichem Beobachtungszeitpunkt. Keine Anzeige bei failed/unavailable, kein eigener Karten-Cache, keine eigene Altersberechnung, keine Änderung der HA-Verlaufslogik, Portstatus-/Geschwindigkeits-/Uptime-Logik unverändert. Tests für zurückgestellte, fehlgeschlagene, inaktive und wieder aktuelle Messungen ergänzt. Ob der beobachtete Aussetzer tatsächlich ein deferred- oder ein unvollständiger SNMP-Zyklus war, bleibt praktisch zu prüfen. Startbeschleunigung und zentrale RMON-Publikation zurückgestellt bis Messdiagnose. Keine Änderung der FDB- oder Monitoring-Abfrageintervalle, Zeitlimits und Entitäten. CI/Praxis offen.

- Beschleunigte Switch-Monitoring-Initialisierung (04.12.2026): Nutzer priorisiert schnellere Live-Datenraten nach Neustart vor RMON. Bestehender HA DataUpdateCoordinator steuert eine begrenzte Startphase ab erstem verfügbaren Monitoring-Ziel. Nach erster Abfrage nächster Zyklus nach 10 s statt 60 s; bei Topologie-Vorrang/Lock-Zurückstellung nach 5 s ohne SNMP-I/O. Ende sobald jedes aktuell konfigurierte Monitoring-Ziel mindestens eine gültige berechnete RX/TX-Rate auf einem aktiven Interface liefert oder ein erfolgreicher Snapshot keine aktiven Interfaces enthält; alternativ maximal vier nicht zurückgestellte Abfragezyklen oder Ablauf von 120 s (geprüft an Zyklusgrenzen). Danach 60 s dauerhaft bis Reload. Keine zusätzlichen Timer, kein Frontend-Polling, keine parallele Topologie-/Monitoring-Sitzung, keine synthetischen Messwerte oder gespeicherte Zählerbasis. Bestehende CounterHistory, Lock, FDB-Transport, Zeitlimits und Entitäten unverändert. Messdauer zusätzlich zum Intervall; tatsächliche Zeit bis erster Datenrate im Betrieb zu prüfen. Tests für 10-s-Zählerdifferenz, Zurückstellung, fehlende Ziele, Fehlerbudget und Rückkehr zum 60-s-Intervall ergänzt. CI und Praxis offen.

- Zentrale RMON-Datenbereitstellung, Stufe 1 (04.12.2026): Nutzer bestätigt schnelleren Datenaufbau in dev.1766; gelegentliche Monitoring-Lücken akzeptiert, ausdrücklich keine Echtzeitüberwachung. RMON nur lesend im Backend; neue Cache-Instanz pro Config Entry, nach Monitoring-Publikation (erst nach beschleunigter Startphase) höchstens ein Job pro regulärem Zyklus und mindestens 60 s zwischen Jobstarts. Steuerdaten ohne History-Walk zuerst ermitteln, nur tatsächlich aktive beobachtete ifIndex-Aufzeichnungen, fair nach ältestem Versuch; Controls 900 s, Portverlauf frühestens 300 s, tatsächliche Aktualisierung bei vielen Ports entsprechend langsamer. RMON respektiert Topologie-Vorrang, gemeinsamen Lock und guarded worker; kein Warten auf belegten Lock beim Start, keine Karten-Abhängigkeit, keine RMON-Konfigurationsänderungen. Cache im RAM, maximale Gültigkeit 1800 s, Ziel-/Konfigurationswechsel und weggefallene Controls invalidieren Werte; Fehlschläge ersetzen keine gültige Historie. Rein lesende Aktion rmon_cached_history (MAC, optional if_index und entry_id), bisherige manuelle Diagnose unverändert. Kompakte RMON-Cache-Diagnose im vorhandenen TR064 snmp_activity, keine neuen Entitäten. RMON-Tab bleibt pausiert bis Praxistest; anschließende passive Veröffentlichung an Karte separat. Tests für controls-only, Scheduling, Priorität, Cache-Lesen, Zielwechsel, Fehler und Lifecycle ergänzt. FDB-Transport, Zeitlimits und Monitoring-Intervalle unverändert. CI/Praxis offen.

- RMON Stufe 2 (04.12.2026): Nutzer bestätigt zentrale Erfassung SG3428 Port 1 (130 Samples, 126 gültig, 3 spacing-unsicher, 1 Abschluss unbestätigt, beide Uptime-Anker ok). RMON-Tab reaktiviert über passive authentifizierte HA-WebSocket-Subscription subscribe_rmon_history, MAC + beobachteter ifIndex, optional entry_id; eindeutige Zuordnung über verifizierte Ziele, keine SNMP-Abfrage durch Abonnenten. Cache-Hub veröffentlicht bei Backend-Abfrage, Monitoring-Publikation, Zieländerung und Unload/Reload, unveränderte Projektion ohne tickendes Cache-Alter unterdrückt. Bestehende Grafik/Statistiken, letzter Abrufzeitpunkt, Wartehinweis und kein Verlauf / Zuordnungsfehler übersetzt. Kartenwechsel/Portwechsel/Disconnect entsorgen Subscription und ignorieren verspätete Events, HA-Recorder unverändert. Keine Änderung der RMON-/FDB-/Monitoring-Intervalle, keine neuen Entitäten. Cache-Ablauf wird bei nächster Backend-Publikation angezeigt. Mehrere Ports und langfristige FDB-Stabilität weiterhin praktisch zu prüfen. CI/Praxis offen.

- RMON Stufe 3 (04.12.2026): Nutzer bestätigt passive Darstellung und sofortigen Wechsel auf bereits gespeicherten Port; zehn Minuten Wartezeit für andere Ports zu lang. Zentraler Scheduler auf bis zu fünf sequenzielle RMON-Lesejobs pro regulärem Monitoring-Zyklus erweitert (Controls zählen mit). Budget 10 s pro Block; kein neuer Read bei weniger als 2 s Rest, Session-Timeout auf Restbudget begrenzt; Transportaufbau und sicheres Drain eines laufenden Workers können die nominelle Dauer überschreiten, niemals vorzeitige Lock-Freigabe. Lock pro Einzelabfrage, vor jeder weiteren Abfrage Prüfung auf Topologie-Vorrang, belegten Lock und Zielgültigkeit; Yield zwischen Jobs; Abbruch des Blocks bei Transportfehler oder zurückgestellter Abfrage. 60 s Mindestabstand zwischen Blockstarts, Ports frühestens 300 s, Controls 900 s und Cache-Gültigkeit 1800 s unverändert. Keine Änderung der Karte, FDB, normalen Monitoring-Intervalle oder SNMP-Parallelität. Tests für Joblimit, Zeitbudget, Priorität und Abbruch ergänzt. CI/Praxis offen.

- RMON Stufe 4 (04.12.2026): Nutzer wünscht alle fälligen RMON-Verläufe unmittelbar nach regulärem SNMP-Monitoring statt künstlicher Begrenzung auf fünf Jobs/10 s. Entfernt: Joblimit und gemeinsames Zeitbudget. Jeder fällige Job höchstens einmal je Durchlauf; neu erkannte Controls können im selben Durchlauf gelesen werden. Sequenziell, Lock pro Read, Yield zwischen Reads, Topologie-Vorrang/Lock-/Zielprüfung und Abbruch bei Transportfehler unverändert; Einzel-Session-Timeouts 12 s Controls/14 s Historie wieder unverändert gegenüber Stufe 1. Kein zusätzlicher Timer; 60 s Mindestabstand der Durchläufe, Controls 900 s, Historie 300 s, Cache-Alter 1800 s bleiben. Bestehende Diagnose snmp_activity.rmon_cache ergänzt um vollständige gemessene Read-Dauer, rmon_cache_batch mit Anzahl und Laufzeit des Durchlaufs/Abbruchgrund; keine neuen Entitäten. Tests für vollständige 20-Port-Befüllung bei zwei Switches, Wiederholungsgrenze pro Pass, 5-min-Refresh, Einzelzeitlimits und Priorität. Karte, FDB und normales Monitoring unverändert. CI/Praxis offen.

- 05.12.2026: Nutzer bestätigt nach Nachtbetrieb keine neuen Integrationsfehler; sichtbare sechs FDB-Zyklen jeweils 2/2 erfolgreich, RMON-Cache SG3428 10 Ports/letzter Read 0,493 s, SG3210 4 Ports/letzter Read 0,839 s, letzter Durchlauf ein Job 0,841 s. Vollständige Dauer einer Cache-Befüllung damit nicht gemessen. Nutzer wünscht optionale Port-LED-Animation. Nur Switch-Karte: animate_leds (Standard true, abschaltbar im DE/EN-Editor), CSS-Blinken ausschließlich für frische positive RX/TX-Messwerte aktiver Ports mit gemeldeter Geschwindigkeit, kein vorgetäuschter Echtzeitverkehr; Hinweis, prefers-reduced-motion, unveränderte Linkfarben, keine weiteren Abfragen/Timer. Tests und Karten-Doku ergänzt, Backend unverändert. CI/Praxis offen.

- 05.12.2026: Nutzer bestätigt LED-Animation. Auf Wunsch Mindesthöhe 2 CSS-Pixel für positive RX-/TX-Balken in Verkehr pro Port (Datenrate und Auslastung), damit geringe gemessene Werte bei gemeinsamer Skalierung sichtbar bleiben. Nullwerte bleiben 0, fehlende Werte Strich, vorhandene gemeinsame lineare Skalierung, Tooltips und Backend unverändert. Rein optische Mindesthöhe, keine Änderung der Messwerte. Frontend-Regressionstests und Karten-Doku ergänzt. CI/Praxis offen.

- **Abnahme und Sicherung 05.12.2026:** Validate #1778 erfolgreich; Nutzer bestätigt LED-Animation und positive Mindestbalkenhöhe im installierten Stand. Nachtbetrieb ohne neue Integrationsfehler laut Nutzer; sichtbare FDB-Zyklen 6/6 mit jeweils beiden Switches erfolgreich; zentrale RMON-Erfassung und passive Portwechsel praktisch bestätigt. Getesteter Code `ea47bef4f21a1e10cae8617404cfd2bcbab622c5` im Backup-Branch `backup/switch-monitor-stable-2026-12-05` gesichert. Nutzer hat Übernahme nach develop freigegeben. Fast-forward ohne Codeänderungen oder History-Rewrite (develop war 67 Commits zurück und nicht divergiert). Main, stabile Tags und Stable-Release bleiben unverändert. Separate Validierung auf develop nach Übernahme erforderlich. Nächste Arbeit: Entitätenoptimierung getrennt vom gesicherten Stand, mit Regressionstests und Kontrolle der FDB-/RMON-Stabilität. Weiter offen: kompakter FDB-Aktivitätstext, ICMP-Zeitstempel nach Neustart, PySNMP-Cryptography-DeprecationWarning, Langzeittests und Tablet-Darstellung, vollständige RMON-Befüllungsdauer nicht gemessen. Keine Behauptung einer vollständigen Release-Abnahme.

- 05.12.2026: Entitätenreduzierung nach Bestandsaufnahme (1120 Entitäten) bewusst beendet: Diagnose und direkt sichtbare Geräteinformationen haben Vorrang. Startzeitstempel FDB/ICMP werden bewusst erst nach erfolgreicher Beobachtung im aktuellen Lauf gesetzt. Nutzer meldet Flackern beim Umschalten HA/RMON. Separater Fix-Branch nur für Frontend: HA-Verlauf je ausgewähltem Port/Zeitraum beim Tabwechsel behalten, laufende Recorder-Abfrage nicht allein wegen Tabwechsel verwerfen, expliziter Reload weiterhin verfügbar. Bereits geöffnete passive RMON-Subscription für genau den aktuellen Port auch im HA-Tab behalten; bei Port-/Konfigurations-/Verbindungswechsel oder Disconnect freigeben. Verdeckte RMON-Aktualisierungen lösen keinen Render aus, Render-Signatur berücksichtigt nur aktive Verlaufsquelle. Mindesthöhe Verlaufsbereich 360 CSS-Pixel gegen Layoutsprünge bei Ladeanzeige. Keine Änderungen am Backend, Entitäten, SNMP, FDB, RMON-Cache oder Intervallen. Tests für Tabwechsel, ausstehende Requests und Lifecycle aktualisiert; CI/Praxis offen.

- 05.12.2026: Validate #1783 erfolgreich; Nutzer bestätigt deutlich verbesserten Wechsel zwischen Home-Assistant- und RMON-Verlauf im installierten Stand. Übernahme des Frontend-Fixes nach develop freigegeben. Ausschließlich Switch-Karte, Tests und Dokumentation geändert; keine Anpassungen an Backend, Entitäten, Topologie, SNMP/FDB/RMON-Abfragesteuerung oder Intervallen. Fast-forward ohne History-Rewrite; main und bisheriger Backup-Branch unverändert. Separate CI-Validierung auf develop nach Übernahme erforderlich.

- 05.12.2026: Nutzer bestätigt Tablet-Darstellung erfolgreich; FDB-Aktivitätsdetails im nativen HA-Dialog nicht zuverlässig möglich, ausführliche historische Meldungen unverändert. Neue Network Health Card auf separatem feature/network-health-card-Branch: erste Stufe ausschließlich lesende Projektion vorhandener Daten (TR-064, Infrastrukturstatus, letzte FDB-Ergebnisse bekannter SNMP-Switches, vorhandene WLAN-Signalqualitätsbewertung, Diagnosequellen). Unbekannt/ausstehend/nicht beobachtet getrennt; keine historische Erfolgsquote, kein Gesamt-Score oder erfundene Messwerte. Eigener passiver WebSocket-Cache pro Entry bei bestehenden Coordinator-Publikationen, Lifecycle über Entry-Unload, de/en, manuelle YAML-Einrichtung. Keine Änderung der Abfragesteuerung, Topologie, bestehenden Karten, Intervalle oder Entitäten; nur Registrierung und Paketierung ergänzt. Portfehlertrends und Langzeitstatistik später nach belegter Datengrundlage. CI/Praxis offen. Develop bleibt unverändert.

---

# Entwicklungsbeginn 0.3.0 (03.12.2026)

- Stabile Version 0.2.0 am 03.12.2026 um 15:34:37 UTC veröffentlicht; GitHub latest und reguläres Release bestätigt. Tag 0.2.0 und main: `5a475a88cf4de0754d61d82c5b1c08f0c2c625a9`, Validate #1658/#1659 erfolgreich, 556 Tests. Marketplace zeigte 0.2.0 als Update für den dort vermerkten Stand 0.2.0-dev.1623 und anschließend als installiert/eingerichtet. Separater Neustart und Logprüfung nach diesem Marketplace-Update nicht dokumentiert; vorheriger Kandidat mit identischem Integrationscode praktisch getestet.
- Develop übernimmt den stabilen Commit einschließlich vollständiger Historie und wechselt atomar auf Manifestbasis 0.3.0-dev.1; Entwicklungshilfe wieder auf develop. Stabiles main, Tag und Release unverändert. Release-Checkliste behält alle nicht nachgewiesenen Prüfungen offen.
- Nächste Funktion: separate Switch Monitor Card; kein Bestandteil von 0.2.0. Vorbereiteter Feature-Branch wird auf die neue Basis abgeglichen, anschließend isoliert validiert. Keine Änderung der Topologie-Auflösungsregeln.

---

# Release-Vorbereitung 0.2.0 (03.12.2026)

- Funktionsstand eingefroren auf develop `0546c48fc90ba328b59b4c5f0b859ac748d72c03`; release/0.2.0 übernimmt zusätzlich die Historie des geprüften main-Heads `556f6d86a5a7981f340de9c9a1366c1446abb5bd`. Drei main-exklusive Dateiunterschiede (hacs.json und beide Icons) bereits byteidentisch im develop; neuere zweisprachige README aus develop bewusst beibehalten.
- Stabiles Manifest 0.2.0 auf Release-Branch, eigener stabiler Paketierungsmodus, CI-Kandidatenartefakt, expliziter manueller main-Workflow mit exakter Versionsprüfung und unveränderlichem Tag. Release zunächst unveröffentlicht als Draft. Reguläre develop-Prereleases bleiben getrennt.
- Kleine Release-Korrekturen: alle registrierten Diagnoseaktionen beim letzten Unload entfernen; entry-spezifischen Switch-Port-Store bei endgültiger Entfernung löschen; Kennwortfeld der Ersteinrichtung maskieren; rohe TR-064-Host-Zeilen nicht mehr protokollieren. Andere lokale Diagnosedaten bleiben vertraulich. Native Reauth/Reconfigure prüft neue Zugangsdaten per TR-064, aktualisiert ausschließlich Benutzername/Passwort im bestehenden Eintrag und lädt diesen über die HA-API neu. Routeradresse und Optionen bleiben erhalten; Übersetzungen de/en, keine Vorausfüllung von Passwörtern.
- README de/en, Marketplace-Anleitung und CHANGELOG auf getrennte stabile/Entwicklungs-Kanäle vorbereitet; Hilfe verweist in der stabilen Version auf main. Release-Kandidaten vor Merge können daher noch ältere Hilfelinks anzeigen.
- Aktueller Stand: Release-Kandidaten-CI, Update/Neustart, native Reauth/Reconfigure und WLAN-Registry-Praxistest erfolgreich. Separate Neuinstallation, vollständiger ID-/Diff-/Paketvergleich, abschließende Cleanup-/Datenschutzprüfung, repräsentativer 24-Stunden-Lauf und finale UI-/Dokumentationskontrolle sind noch nicht vollständig belegt. Keine stabile Veröffentlichung ohne Freigabe. Details siehe RELEASE_CHECKLIST.md.

- Praxistest Kandidat #1630 (0.2.0): Update und Neustart bestätigt; 71 Geräte, 1020 Entitäten (vorher 1022, Differenz noch nicht identifiziert). Network Center 65 Verbindungen, 66 online/5 offline, Map und Komponentenansichten sichtbar; SG3428 Port 1 1000 Mbit/s Full Duplex, gültige RX/TX-Raten 2,07367/0,278446 Mbit/s, Fehler/Discards/FCS=0. Neukonfiguration: deutscher Dialog mit leerem maskiertem Passwort, falsches Passwort abgelehnt, bisher gültiges Passwort akzeptiert, Neuladen und unveränderte Anzahl 71/1020. SNMP-Konfigurationen Drucker/Scanner/SG3428 erhalten, Verbindungstest SG3428 erfolgreich; Repeater Küche TR-064 erfolgreich (9 WLAN-Geräte). Keine vollständige Prüfung aller IDs oder tatsächlicher geänderter Zugangsdaten; Reauth separat offen.
- Protokollkontrolle: Recorder-Limit 16384 Bytes beim Gerätezahl-Sensor, unnötige FDB/LLDP-Store-Warnungen ohne Filterverluste, HA-Warnungen zur DeviceInfo-Mapping-API und zum Update-Listener beim Reload. Korrektur: ausschließlich devices-Attribut des Zählsensors aus Recorder ausschließen (Live-Liste bleibt vollständig); DeviceInfo über normale kwargs erzeugen; bei geladenem Eintrag geänderte Zugangsdaten per async_update_and_abort und datenbewussten Listener neu laden, bei identischen Daten einmal explizit neu laden, ohne Listener native Reload-API beibehalten; Store-Zusammenfassungen Debug statt Warning. Regressionstests ergänzt. Erneuter Praxistest und Protokollkontrolle ausstehend; Topologie und Messlogik unverändert.

- Zweiter Kandidat #1634/#1635: 533 Tests erfolgreich. Nach Neustart bisherige fünf Warnungen im gezeigten Protokoll nicht sichtbar, Neukonfiguration noch nicht erneut getestet. Neue Meldungen: Recorder-Limit beim kombinierten Topologiesensor; DeviceEntry.config_entries veraltet; Zustandsaktualisierung connection_evidence 1,220 s; HA wartet auf Setup. Korrektur: ausschließlich große Topologie-Vorschauattribute von Recorder ausschließen, Live-Daten und Zählwerte erhalten. Registry-Zugriffe auf moderne config_entry_id und entry-spezifische Lookups umstellen, Legacy-Fallback und Schutz fremder Geräte beibehalten. Kombinierten Topologie-Snapshot zentral bei identischen Eingangsdaten wiederverwenden, mit Inhaltsvergleich auch bei In-place-Änderungen; keine Änderung des Resolvers. Port-Historie nicht in den Cache schreiben. Regressionstests für neue Registry-API und Cache-Invalidierung. Ob die Laufzeitwarnungen dadurch verschwinden, muss der Praxistest zeigen; keine pauschale Timeout-Erhöhung.

- Kandidat #1638: Discovery-Rohdaten von Recorder ausgeschlossen, Live-Daten unverändert; im Nutzerprotokoll nach Neustart keine erneute Recorder-Warnung. Verbleibende HA-Setup-Warnung: neue entry-spezifische Diagnose `startup_duration` misst Gesamtdauer, Setup-Phasen und die Abschnitte des ersten Coordinator-Refreshs; bleibt bis zum nächsten Setup unverändert. Messung rein diagnostisch, keine Änderung der Abfragereihenfolge, Intervalle oder Topologie. Phasen sind inklusive lokaler Verarbeitung und bei optionalen, übersprungenen Abfragen ggf. nahezu null; verschachtelte Refresh-Zeiten nicht zur Gesamtdauer addieren. CI und Praxismessung offen.

- Praxismessung #1641, FRITZ!Box 7590 AX: Setup 53,752 s, erster Refresh 52,114 s; TR-064 8,620 s, WLAN 11,772 s, Repeater 10,773 s, Mesh einschließlich Eventvorbereitung 10,025 s, SNMP 5,497 s, TP-Link 3,048 s, ICMP 2,003 s, Live-Port 0,285 s. Optimierung: erster Refresh beschränkt auf TR-064, Mesh und lokale Anreicherung; optionale Netzwerkabfragen anschließend über normalen Coordinator-Refresh in HA-ConfigEntry-Hintergrundtask (bei Unload automatisch abgebrochen). Einmalige erneute TR-064-Abfrage zur aktuellen MAC/IP-Validierung; Mesh folgt bestehender Intervalllogik. Inaktiv laut TR-064 und für unabhängige Prüfung ausgewählt: bis zur ersten ergänzenden Abfrage unbekannt statt vorläufig offline; Rohbeobachtung bleibt erhalten. Keine Cleanup-Zählung im Basisscan, keine künstlichen Statuswechsel-Events aus vorläufigem Snapshot. Diagnose misst Setup und Follow-up getrennt, Ergebnis completed bedeutet abgeschlossener Zyklus, nicht Erfolg jedes Protokolls; reguläre Intervalle unverändert. CI und Praxistest offen.

- Praxistest Kandidat #1643: Kaltstart 27,814 s statt 53,752 s (-48,26 %), Follow-up 38,972 s; im ersten Protokoll keine eigene Warnung sichtbar. Network Center 71 Geräte, 65 Verbindungen, 66 online/5 offline, vollständige gezeigte Komponentenansichten. Neukonfiguration mit Reload: 18,130 s, Follow-up 34,528 s, gleiche Geräte-/Verbindungszahlen. Nicht direkt vergleichbar mit Kaltstart. Weitere Warnung `device_registry.devices.values()` in `discovery/ha_registry.py`: laut HA-Entwicklerdokumentation direkte Iteration über DeviceEntry, ältere ID-Iteration via öffentlichem `async_get` auflösen. Regressionstests für moderne und alte Collection sowie leere/fehlende Einträge. Keine Änderung der Metadaten-/Topologielogik. CI und erneute Protokollkontrolle offen, native Reauth separat offen.

- Kandidat #1644/#1645: CI erfolgreich, nach Installation keine eigenen Warnungen im gezeigten Protokoll. Neukonfiguration mit tatsächlichem Benutzer-/Passwortwechsel erfolgreich; temporärer Testbenutzer, absichtlich ungültiges Passwort, native HA-Reauth ausgelöst und mit gültigem Passwort erfolgreich abgeschlossen. Nach Follow-up wieder 71 Geräte, 65 Verbindungen, 66 online/5 offline, 2 Switches und 3 Repeater; keine neuen Fehler nach Wiederherstellung sichtbar. Registry 1018 aktive Entitäten statt vorher 1020, keine deaktivierten. Gelöschte Registry-Einträge zeigen heute acht WLAN-Kanalbreitensensoren und vier bewusst entfernte redundante LAN-Sensoren; letzte zwei WLAN-Sensoren passen zeitlich zur Differenz, ohne historischen Registry-Snapshot kein exakter Vorher/Nachher-Nachweis. Ursache: Startup-Pruning in sensor.py löscht bei fehlender Beobachtung. Korrektur: bestehende unterstützte WLAN-Metrik- und Metadaten-IDs aus aktiver entry-spezifischer Registry erneut instanziieren, auch offline/vorläufig ohne Interface; kein Löschen bei fehlenden Werten, unknown bei erfolgreichem Coordinator ohne Messwert, unavailable bei Coordinator-Fehler/fehlendem Host. Erstmalige Entitäten weiter nur bei echter Beobachtung; absichtliche Legacy-/LAN-Bereinigung und endgültige Gerätebereinigung unverändert. Gelöschte IDs nicht blind wiederherstellen, erst bei neuer Beobachtung. Regressionstests für Reload, Recovery, Offline, neue Beobachtung und Retirement. CI/Praxistest offen.

- Kandidat #1646/#1647 (b2c2a8d): beide Validierungen erfolgreich; #1647 installiert und HA neu gestartet. Registry nach Neustart 1018 registriert/aktiviert, 0 deaktiviert, unverändert gegenüber vorher. Abfrage der gelöschten Registry-Einträge seit 08:00 UTC am 03.12.2026 ohne Treffer; Nutzer meldet keine Protokolleinträge der Integration. Damit WLAN-Lebenszyklus-Korrektur im beobachteten Neustart bestätigt; kein vollständiger historischer ID-Vergleich, kein separater Langzeitnachweis. Native Reauth/Reconfigure bereits auf #1645 praktisch bestanden. Keine weiteren funktionalen Änderungen vorgesehen; offene Freigabeprüfungen siehe RELEASE_CHECKLIST.md.

- Laufzeittest #1647 am 03.12.: 71 Geräte, Entitäten 1018 → 1020 → 1016 → 1018. Registry seit 08:00 UTC nur vier bewusst entfernte LAN-Sensoren von inzwischen per AVM Mesh als WLAN bestätigtem Gerät; keine gelöschten WLAN-Metriken. Protokoll 13:16:03 MEZ: einmalige Performance-Warnung connection_type, 2,037 s. Ursache nicht per Profiling nachgewiesen; Code zeigt wiederholte Cache-Inhaltsprüfung und vollständige Verbindungsprojektion bei Wert- und Attributabfragen. Optimierung: kombinierte Topologie einmal pro Veröffentlichung prüfen, bestehende connection_details-Logik einmal pro MAC aufrufen; atomar publizierte per-MAC-Views bei Basisscan, normalem Scan nach Cleanup und manueller Discovery vor Listenerbenachrichtigung; Status- und Verbindungssensoren lesen dieselben Views. Keine Änderung der Auflösungsregeln, Karte, Sensor-IDs oder Abfrageintervalle. Regressionstests für Aufrufzahl, neue/In-place-Beobachtungen, Retirement und Fehleratomarität. CI und erneuter Praxistest offen; keine Behauptung, dass 2,037 s vollständig durch diese Arbeit verursacht wurden.

- Abschlussprüfung Kandidat #1654 (`96180f2`): 556 Tests, Hassfest und Kandidatenpaket erfolgreich. Fehler in #1652/#1653 betraf fehlenden Mock der neuen Veröffentlichung im SNMP-Test; nur Test korrigiert, Reihenfolge zusätzlich abgesichert. Installation und Neustart bestätigt: 25,114 s Initialisierung (vor Optimierung 53,752 s); Network Center 71 Geräte, 65 online/6 offline, 64 Verbindungen, 1 Router/2 Switches/3 Repeater; Netzwerkkarte entspricht bekanntem Stand. 1022 Entitäten nach Neustart statt 1018 davor, genaue vier neue IDs nicht ermittelt. Gefiltertes HA-Protokoll nach Neustart ohne Probleme. Langzeitwirkung der Performance-Optimierung nicht nachgewiesen. Nutzer stimmt am 03.12.2026 Vorbereitung der ersten stabilen Release als unveröffentlichten Entwurf zu; kein weiterer mehrstündiger Test verlangt. Offene Prüfungen bleiben in RELEASE_CHECKLIST.md ausdrücklich offen (u. a. separate Neuinstallation, vollständiger ID-/Diff-/Backup-/Datenschutzvergleich, 24 h, finale UI-Kontrolle). Keine öffentliche stabile Veröffentlichung ohne ausdrückliche Freigabe. Switch Monitor Card bleibt separat.

---

# Dokumentation – zweisprachige Produktbeschreibung (03.12.2026)

- Branch `docs/bilingual-product-description` auf Basis develop. Englische und deutsche README mit Sprachnavigation, ausführlicher Produktbeschreibung entsprechend dem geprüften Stand nach PR #79, Installations-/Update-Anleitung, Grenzen und bestehender Hilfe. Hilfeseite verlinkt beide Sprachfassungen.
- Vier anonymisierte Praxisscreenshots vorgesehen unter `docs/images/` (Network Center, LAN-/WLAN-Dialog, kompakte Switch-Portliste). Alle vier PNG-Dateien wurden vom Repository-Inhaber hochgeladen. Git-Blob-SHA1 und Dateigrößen stimmen exakt mit dem vorbereiteten ZIP-Paket überein; alle vier Bildpfade in beiden README-Dateien und sämtliche lokalen Dateiverweise in README/README.de/HELP sind vorhanden. Browserdarstellung nicht separat visuell geprüft. Validate #1625 erfolgreich (519 Tests, Hassfest ohne Fehler). PR #80 nach develop gemergt (`0f25cdb59f7129828acf3ebe53ea374e918d2f45`). Validierung des Merge-/Dokumentationsstands separat prüfen. Keine Änderung der Integration oder Karte. `main` bleibt zunächst unverändert.

---

# Aktueller Entwicklungsstand – Kompakte Switch-Entitäten (02.12.2026)

- Branch `feature/compact-switch-entities` auf Basis develop nach PR #78. Nutzerwunsch: statt fünf Entitäten pro aktivem Port eine bestehende Status-Entität mit sämtlichen bereits verfügbaren Attributen; SNMP-Agent-Uptime bleibt separat. Keine Änderung der SNMP-Abfrage, Berechnungen, Topologie, Karte oder Intervalle.
- MAC/ifIndex/Status-Unique-ID und Entity-ID unverändert. Anzeigename aus tatsächlichem ifName/ifDescription und ifConnectorPresent=true; nur eindeutig erkannte numerische Ethernet-/Portnamen werden zu „Port N“ gekürzt. Doppelte Portnummern in Stack-/Slot-Pfaden behalten den vollständigen Pfad; mehrdeutige Pfade und logische/unbestätigte Schnittstellen behalten den gemeldeten Namen. Keine Modelltabellen, kein aus ifIndex errechneter Port. Übersetzungen de/en, Statuswerte unverändert.
- Keine automatische Neuanlage separater RX-/TX-Raten-/Auslastungsentitäten oder optionaler Rohzähler. Migration entfernt die vier bisher standardmäßig aktiven redundanten Metriken im eigenen ConfigEntry, sofern Standard-ID, keine Benutzeranpassung und disabled_by=None/integration; die früheren optionalen Sensoren weiterhin nur bei disabled_by=integration und unverändert. Benutzerdefinierte, explizit deaktivierte, freigegebene oder bewusst aktivierte frühere optionale Rohzähler bleiben erhalten. Bekannte HA-Standardaliase/-Optionen berücksichtigt, bei Datenraten auch interne Einheiten-Metadaten. Keine fremden Entitäten.
- Vorhandene Automationen/Dashboards, die direkt auf entfernte Rate-/Auslastungs-IDs zugreifen, müssen ggf. auf die Attribute der Status-Entität umgestellt werden; Referenzen werden nicht automatisch migriert. Keine Löschung von Recorder-Historie durch die Integration. Eigenständige HA-Langzeitstatistiken für die vier entfallenden Sensoren werden nicht weitergeführt. Attribute bleiben für Templates/Automationen/Karte verfügbar.
- SG3428 mit 29 beobachteten Schnittstellen + Uptime: 30 reguläre Monitoring-Entitäten statt 70 bei 10 Schnittstellen mit Rate-/Auslastungswerten; andere vorhandene Entitäten und geschützte Legacy-Sensoren nicht mitgerechnet. Praxistest #1618: kompakte Portnamen und Symbole sowie Verbindungsstatus am SG3428 bestätigt. Alte RX-/TX-Einzelentitäten noch als nicht verfügbar vorhanden. Tatsächlicher Registry-Auszug der Auslastungssensoren zeigt options.sensor.suggested_display_precision=2; dies entspricht der bisherigen _attr_suggested_display_precision=2 unserer Integration, nicht einer individuell gesetzten display_precision. Migration erkennt jetzt ausschließlich diese exakte Integer-Standardoption für die vier entfallenden Rate-/Auslastungsmetriken an; zusätzliche, abweichende oder explizit gesetzte Optionen bleiben geschützt. Regressionstest des 40-Entitäten-Bestands um reale Standardoptionen ergänzt; zwei weitere Tests für tatsächliche Registry-Struktur und Benutzerschutz. Der vollständige Bestand aller vier Sensortypen wurde nicht eingesehen. Praxistest #1621 erfolgreich: Port 1–9 mit kompakten Namen, Ethernet-Symbolen und Verbindungsstatus; bisherige RX-/TX-Einzelentitäten im gezeigten Bereich verschwunden. Port 1 mit monitoring_refresh_status=observed, 1000 Mbit/s, Full Duplex, physical_connector, RX 1,536235 Mbit/s (0,1536 %, 65,038 s), TX 0,20414 Mbit/s (0,0204 %, 65,015 s), vollständigen Zählern und Fehler/Discards/FCS=0. Gesamtzahl der tatsächlich entfernten Registry-Einträge nicht separat nachgezählt. [Validate #1619](https://github.com/arator68/fritzbox-network-insight/actions/runs/46917585306), [#1620](https://github.com/arator68/fritzbox-network-insight/actions/runs/46917603070) und [Marketplace #1621](https://github.com/arator68/fritzbox-network-insight/actions/runs/46917789163) erfolgreich: 519 Tests, Hassfest ohne Fehler. Getesteter Head `78fb0d8d6920a32e4e89431a06d62a300cf86bde`. [PR #79](https://github.com/arator68/fritzbox-network-insight/pull/79) nach develop gemergt (`b6ecf903219462e62a12869895aa0c764dbae179`), main unverändert. Develop-Validierung nach Merge/Dokumentation separat prüfen.

---

# Aktueller Entwicklungsstand – Standardisierte Switch-Überwachung (02.12.2026)

- Branch `feature/standard-switch-monitoring` auf Basis develop nach PR #77. Phase 1: gezielte, ausschließlich lesende Diagnose der tatsächlich verfügbaren Standard-MIBs; noch keine periodische Telemetrie, keine zusätzlichen Entitäten und keine neue Karten-/Topologielogik.
- Aktion `fritzbox_network_insight.switch_monitoring_diagnostics` mit MAC und optionaler Entry-ID (Deutsch/Englisch). Ausschließlich ein aktuell bekannter Host mit aktivierter SNMPv3-Konfiguration und eindeutiger privater IPv4; kein Zugriff bei fehlgeschlagenem letzten Coordinator-Scan. Vorhandene SNMPv3-Zugangsdaten werden verwendet, nicht ausgegeben. SNMP-Scan-Lock, unabhängige Worker-Eventloop, begrenzte parallele GETBULK-Walks, Zeilenlimits und Timeouts.
- Standard-MIBs: IF-MIB [RFC 2863](https://www.rfc-editor.org/rfc/rfc2863.html) (Schnittstellenidentität, Typ, administrativer/operativer Status, Geschwindigkeit, 32/64-Bit-Oktettzähler, Fehler, Discards, CounterDiscontinuityTime, Alias), EtherLike-MIB [RFC 3635](https://www.rfc-editor.org/rfc/rfc3635.html) (FCS-Fehler, Duplex), SNMPv2-MIB [RFC 3418](https://www.rfc-editor.org/rfc/rfc3418.html) (sysUpTime = Laufzeit des SNMP-Management-Subsystems, kein garantierter Hardware-Uptime-Wert).
- Nur beobachtete gültige Werte, keine Ersetzung fehlender Zähler durch 0, Counter64 als Dezimalstrings zur verlustfreien Übertragung. Zuordnung über tatsächlichen ifIndex, keine fest codierten Ports oder Hersteller. Logische Schnittstellen können in der Diagnose enthalten sein und sind nicht als physische Ports zu interpretieren. MIB-Spaltenstatus und Erfassungszeitpunkt explizit; keine RX-/TX-Raten aus einem einzelnen Snapshot.
- Praxis #1594 erfolgreich am SG3428: 29 Schnittstellen (28 gemeldete Ethernet-Ports + Vlan-interface1), 9 aktive Links (7 × 1000, 2 × 100 Mbit/s), alle aktiven Full Duplex, sämtliche Fehler/Discards/FCS-Zähler 0, 64-Bit-Oktettzähler und CounterDiscontinuityTime verfügbar, nur ifAlias ohne gültigen Wert. Laufzeit des SNMP-Agenten 3035254,01 s. Diagnose 4,6 s. Das VLAN meldet ebenfalls ifType 6; ifType allein beweist keinen physischen Port.
- Phase 2: separater HA-UpdateCoordinator mit 60 s Intervall für bekannte, als Switch identifizierte und bereits SNMPv3-aktivierte Geräte. Keine Änderungen an TR-064-/LLDP-/FDB-Topologie und deren Intervallen. Gemeinsames SNMP-Lock, maximal zwei Switch-Abfragen parallel, keine zusätzliche Abfrage für Geräte ohne SNMP-Konfiguration. HA-Polling-Einstellung und Unload werden berücksichtigt.
- Neue Standard-Spalten ifConnectorPresent und ifLastChange, Uptime vor/nach der Abfrage, monotone Zeitpunkte je Zählerspalte. RX/TX-Mbit/s ausschließlich aus zwei plausiblen Counter64-Samples derselben MAC/ifIndex bei unveränderter Schnittstellenidentität, Up-Status, Geschwindigkeit und Discontinuity/LastChange sowie konsistenter fortlaufender Agent-Uptime. Keine Rates nach Timeout, Neustart, Wrap/Reset, Änderung der IP oder SNMP-Konfiguration, Linkwechsel, unplausiblem Delta oder fehlender Evidenz. Counter32 nur Diagnose, kein Rate-Fallback. Auslastung getrennt je Richtung relativ zur gemeldeten Schnittstellengeschwindigkeit, keine Addition physischer und logischer Schnittstellen.
- Physischer Anschluss nur bei ifConnectorPresent=true nachgewiesen; false = kein physischer Anschluss laut Agent, fehlend = unbekannt. Keine Porttypen aus Hersteller/Portnummer ableiten. Alle Schnittstellenwerte bleiben separat. Sensor-IDs MAC + ifIndex + Messwert; aktueller Schnittstellenname in Attributen. Linkstatus-Sensor mit Eigenschaften/Zählern/Raten je Schnittstelle, Uptime sowie RX/TX-Rate/Auslastung als eigene Sensoren. Einzelne Rohzähler/Fehler/Discards/Duplex wurden im ersten Entwicklungsbuild zusätzlich standardmäßig deaktiviert angelegt; nach Praxistest wird diese redundante Neuanlage entfernt (siehe Phase 3). Fehlende Messwerte erzeugen keine neuen Entitäten, bereits angelegte werden unavailable. Keine persistierten Rate-Baselines; gelöschte Geräte nutzen bestehende Registry-Bereinigung. Deutsche/englische Übersetzungen. UI-Switch-Ansicht und herstellerspezifische MIBs folgen später. Praktischer Test der periodischen Messung erfolgreich: SG3428 mit deutschen Sensorbezeichnungen, Port 1 bei 1000 Mbit/s, ifConnectorPresent=true, Full Duplex, Fehler/Discards/FCS=0, gültige Discontinuity- und LastChange-Marker; RX 3,134593 Mbit/s (0,3135 %, 64,997 s), TX 0,30231 Mbit/s (0,0302 %, 64,989 s). Logisches VLAN-Interface separat mit Datenraten, unbenutzte Ports als getrennt, SNMP-Agent-Uptime sichtbar. Neustart-/Reset-/IP-Wechsel-Fälle bisher automatisiert getestet, nicht separat praktisch erprobt. Validate #1597: 494 Tests erfolgreich.
- Phase 3: 230 deaktivierte Entitäten im Praxistest waren redundante Einzelmesswerte. Neue Switches erhalten nur Uptime sowie Linkstatus und bei gültigen Messwerten RX/TX-Rate/Auslastung je Schnittstelle. Sämtliche Rohzähler, Fehler, Discards, Duplex und Eigenschaften bleiben unverändert in den Linkstatus-Attributen. Beim Setup werden ausschließlich exakt passende, von dieser Integration standardmäßig deaktivierte und nicht benutzerangepasste optionale Sensoren des aktuellen ConfigEntry entfernt; bereits aktivierte, vom Nutzer deaktivierte, umbenannte oder anderweitig angepasste optionale Entitäten bleiben mit ihrer bisherigen ID und Funktion erhalten. Keine Änderung der Topologie, Erfassung oder Berechnung. Keine Löschung fremder oder anderer ConfigEntry-Entitäten. Praxistest #1602: periodische Datenraten und Uptime weiterhin korrekt; 230 deaktivierte Entitäten blieben bestehen. Im HA-Core-Quellcode (helpers/entity_registry.py, dev) wird für neue Registry-Einträge standardmäßig aliases=[COMPUTED_NAME] gesetzt, das bisher als Benutzeranpassung geschützt wurde. SensorEntity.get_initial_entity_options kann außerdem sensor.private.suggested_unit_of_measurement initialisieren. Korrektur: ausschließlich den offiziellen COMPUTED_NAME-Sentinel per Identität und die exakt bekannte interne Einheiten-Metadatenstruktur bei Bytezählern als nicht angepasst behandeln; echte Aliase und sonstige Optionen weiterhin schützen. Keine generelle Lockerung der Entry-, Plattform-, MAC-/ifIndex-, ID- oder disabled_by-Prüfungen. Migrationsprotokoll mit Anzahl entfernter/geschützter Einträge. Vier neue Regressionstests mit realistischen HA-Registry-Defaults. Praxistest #1605: weiterhin 230 deaktivierte Entitäten. Anschließend tatsächlichen Registry-Auszug des SG3428 untersucht: Duplex-Eintrag hat erwartete ID, disabled_by=integration, aliases_v2=[null] (berechneter Standardalias), keine individuellen Namens-/Icon-/Label-Einstellungen, aber options enthält conversation, cloud.alexa und cloud.google_assistant jeweils exakt {should_expose: false}. Diese bisher geschützten Standardoptionen verhindern die Bereinigung. Korrektur: ausschließlich die drei beobachteten Namespaces mit genau einem booleschen false akzeptieren, auch zusammen mit erlaubter privater Einheiten-Metadatenstruktur. True, zusätzliche/abweichende Optionen, unbekannte Namespaces, benutzeraktivierte/-deaktivierte und individuell angepasste Einträge bleiben geschützt. Vier zusätzliche Regressionstests, darunter reale Duplex-Registry-Struktur (deserialisiert) und synthetischer Bestand mit 230 optionalen Einträgen. Der vollständige Registry-Bestand wurde nicht eingesehen. Praxistest nach fe149d2: Anzeige der 230 deaktivierten Entitäten verschwunden, Portstatus und Uptime vorhanden; RX/TX-Raten kehrten zurück, verschwanden jedoch kurzzeitig erneut. Im Coordinator war eine belegte lokale SNMP-Sperre fälschlich wie ein Messausfall behandelt worden (alle Snapshots und Baselines gelöscht). Konkreter Auslöser des beobachteten Aussetzers nicht anhand eines Logs verifiziert. Korrektur: bis zu 15 s auf die gemeinsame Sperre warten; bei weiterhin belegter Sperre nur letzte gültige, unveränderte Ziel-Snapshots innerhalb von 180 s behalten (ursprüngliches observed_at unverändert, monitoring_refresh_status=deferred_snmp_busy), sonst verwerfen. Rate bei der nächsten gültigen Abfrage über das tatsächliche Zeitintervall, weiterhin max. 180 s; echte SNMP-Fehler, Zielwechsel, Rücksetzungen und fehlende Messwerte unverändert ungültig. Neue Regressionstests für Freigabe der Sperre, begrenzte Retention, Ablauf und Ziel-/Fehlerisolierung. Keine Änderung der Topologie oder Registry-Bereinigung. Abschließender Praxistest: Nutzer meldet nach Korrektur der Sperrbehandlung „sieht gut aus“. Beobachtungsdauer und konkreter Auslöser des ursprünglichen Aussetzers nicht separat protokolliert. [Validate #1609](https://github.com/arator68/fritzbox-network-insight/actions/runs/46909154044), [#1610](https://github.com/arator68/fritzbox-network-insight/actions/runs/46909170480) und [Marketplace #1611](https://github.com/arator68/fritzbox-network-insight/actions/runs/46909335352) erfolgreich (510 Tests, Hassfest ohne Fehler). Getesteter Head `3829cfe5412c7aa11e9d698da3a9586577259f23`. [PR #78](https://github.com/arator68/fritzbox-network-insight/pull/78) nach develop gemergt (`12598cc559b4c223231fc7ba708f648e3582bd39`); main unverändert. Develop-Validierung nach Merge/Dokumentation separat prüfen. Herstellerspezifische SNMP-MIBs (CPU/RAM/Temperatur nur nach tatsächlichem Nachweis) und Switch-Ansicht im Network Center bleiben offen.

---

# Aktueller Entwicklungsstand – Automatische Gerätebereinigung (02.12.2026)

- Praxis #1585: TR-064 erfolgreich, aber `cleanup_unverified_host_list` blockierte jede Bereinigung. Der exakte abweichende Zähler wurde nicht erhoben. Korrektur: keine Zähler-Gleichheit als Löschvoraussetzung. Nach erfolgreicher nichtleerer Hostliste nur fehlende MACs per `GetSpecificHostEntry` verifizieren; ausschließlich expliziter SOAP-Fehler 714 (`FritzLookUpError` in fritzconnection) zählt, erfolgreiche Antwort (auch offline), alle anderen Fehler oder fehlender positiver Kontrollabruf vor/nach der Serie zählen nicht. Drei aufeinanderfolgende bestätigte Abfragen je MAC, maximal acht Kandidaten je Zyklus, faire Rotation. Keine IP-Abfrage, keine Änderung an der Hostlisten-/Statusverarbeitung. TR-064-Sensor zeigt `cleanup` mit Ergebnissen und Zählern. Quellen: [FRITZ! Hosts §2.2](https://fritz.support/resources/TR-064_Hosts.pdf), [fritzconnection Fehlerzuordnung](https://github.com/kbr/fritzconnection/blob/master/fritzconnection/core/exceptions.py). Korrigierter Praxistest erfolgreich (siehe unten).

- Branch `feature/automatic-device-cleanup`. Anlass: ehemaliges OpenCCU-Macvlan-Gerät `D8:3A:DD:BA:FD:84` nach Entfernen des Helpers nicht mehr in der FRITZ!Box vorhanden, HA-Gerät/Entitäten blieben als „Nicht gefunden“ erhalten.
- Zentrale, automatische Bereinigung nach drei aufeinanderfolgenden erfolgreichen TR-064-Abfragen mit expliziter MAC-Abwesenheitsbestätigung. Fehler, leere Liste, unbestätigte Abwesenheit und Wiederkehr setzen die Serie zurück; Neustart beginnt bei null. Alle noch gemeldeten Geräte (auch offline/unbekannt) bleiben. MAC als einziger Löschschlüssel, keine IP-basierte Löschung; zentraler Router und globale Entitäten geschützt.
- Registry-only Altgeräte werden auch nach Neustart erkannt. HA-Registry-APIs statt direkter .storage-Manipulation, ausschließlich eigene Entitäten und eigene Geräte; bei gemeinsamem Legacy-Gerät nur eigene Zuordnung lösen, fremde/Kind-Entitäten schützen. Registrierungs-Caches von Sensoren/Buttons zurücksetzen, erneutes Auftauchen legt stabile MAC-basierte Entitäten neu an. Fehler bei Speicherung verhindern Registry-Löschung und ermöglichen Wiederholung.
- MAC-bezogene Identifikationen, Discovery-Ergebnisse, LLDP-/FDB-Bezüge, Port-Historie, persistierte Switch-Port-Telemetrie und Laufzeit-Caches bereinigen; explizite Benutzeroptionen und begrenzte DNS-PTR-Konflikthistorie bewusst erhalten (Schutz neuer IP-Besitzer). Rohe Quellen-Snapshots bleiben Diagnosebeobachtungen, keine aktuelle Zuordnung. Kein Löschen der HA-Recorder-Historie. Keine neue Topologieberechnung oder neue Oberfläche/Übersetzungsstrings.
- Zusätzliche Regressionstests für Vollständigkeit, Ausfall, Offline/Unbekannt, Wiederkehr, IP-Wiederverwendung, Registry-Isolation, Persistenz und Coordinator-Lebenszyklus. Die ursprüngliche Diagnose `cleanup_unverified_host_list` ist durch die MAC-bezogene `cleanup`-Diagnose ersetzt. Erste CI #1581/#1582: 454/456 erfolgreich; zwei bestehende AST-Tests prüften noch den bisherigen Methodennamen, fachliche Assertions unverändert auf die ausgelagerte Datenerfassung umgestellt. [Validate #1586](https://github.com/arator68/fritzbox-network-insight/actions/runs/46870331236), [#1587](https://github.com/arator68/fritzbox-network-insight/actions/runs/46870340820) und [Marketplace #1588](https://github.com/arator68/fritzbox-network-insight/actions/runs/46871357497) erfolgreich: 466 Tests, Python, JavaScript, Hassfest. Geprüfter Head `5f918c3796995615625d908caa4f513144e19c36`.
- Praxis 02.12.2026: vier MACs zunächst mit `confirmed_absence` und Zähler 1. Ehemaliges OpenCCU-Gerät (.9) laut Nutzer automatisch verschwunden; Network Center zeigt 71 Geräte (66 online, 5 offline einschließlich PhilipsTV und Brother-Scanner). Anschließend TR-064 `result: success`, `cleanup.result: no_candidates`, `pending: {}`. Keine weiteren bereinigungsfähigen Kandidaten; die drei übrigen Altgeräte wurden nicht einzeln im HA-Geräteregister geprüft. IP-Neuvergabe und Wiederkehr derselben MAC bisher automatisiert getestet, nicht separat praktisch erprobt.
- [PR #77](https://github.com/arator68/fritzbox-network-insight/pull/77) nach `develop` gemergt (Merge-Commit `3464940c2b7d60cb435efa466f0b0efc8e216074`). `main` unverändert. Abschließende develop-Validierung zu prüfen.

---

# Aktueller Entwicklungsstand – AVM LAN-Geschwindigkeitsangaben (02.12.2026)

- Branch `feature/avm-lan-metrics` nach PR #75. Praxisausgabe des Home-Assistant-Geräts: TR-064 `InterfaceType=Ethernet`, `Active=1`, `X_AVM-DE_Port=2`, `X_AVM-DE_Speed=1000`; zentral ausgewählte AVM-Mesh-Verbindung zur 7590 AX, LAN:2. Die zuvor vorhandenen 1000 Mbit/s von SG3428 Port 1 sind lediglich dessen FDB-Erreichbarkeit, nicht die Geschwindigkeit dieses Geräts.
- Host-Port und Host-Speed mit TR-064-Provenienz in bestehendem Detailmodell; gemeinsamer Backend-Reader `avm_lan_metrics` für Statusattribute `avm_lan_details` und Network Center. Nur bei aktivem Ethernet-Gerät, ausgewählter CONNECTED LAN-Verbindung zum eindeutigen Mesh-Master und identischer Portnummer. Positive gültige Integer-Werte; fehlende/mehrdeutige/abweichende Daten werden nicht ergänzt. Keine Übernahme auf WLAN oder ausgewählte Switch-Verbindungen. Keine neue Topologie, keine Änderung bestehender Switch-Port-Sensoren, keine zusätzlichen Abfragen, keine Behauptung einer direkt verifizierten Kabelverbindung oder gemessenen Nutzdatenrate.
- Deutsch/Englisch: gemeldeter FRITZ!Box-LAN-Port und gemeldete LAN-Geschwindigkeit, Diagnose TR-064 und Rohdatenfeld. Keine LAN-RX-/TX-Werte ohne geprüfte Rohdaten. Fünf neue Backend-Regressionstests und erweiterter Frontend-Test. [Validate #1576](https://github.com/arator68/fritzbox-network-insight/actions/runs/46840062283) und [Marketplace #1577](https://github.com/arator68/fritzbox-network-insight/actions/runs/46840187054) erfolgreich (Python, JavaScript, Tests, Hassfest), geprüfter Head `f3ee4686e98484f542839a7ef63366f8f5f26d23`.
- Praxisprüfung 02.12.2026: Home Assistant mit gemeldetem FRITZ!Box-LAN-Port 2 und 1000 Mbit/s; Brother ADS-4700W weiterhin SG3428 Port 1/0/6 und gemeldete Switch-Portgeschwindigkeit (10 Mbit/s im Screenshot, zuvor 1000 Mbit/s; Ursache des Wechsels nicht verifiziert). Shelly 3EM HausEinspeisung weiterhin ausschließlich WLAN-Metriken (−42 dBm, 2,4 GHz, Kanal 7, 40 MHz, RX 54/TX 24 Mbit/s). Alle drei Anzeigevarianten praktisch bestätigt. Keine zusätzliche LAN-RX-/TX-Ermittlung.
- [PR #76](https://github.com/arator68/fritzbox-network-insight/pull/76) nach develop gemergt (Merge-Commit `9951a6068da0ffb0daa0fb2f39546ef9b726373f`). Main unverändert; abschließende develop-Validierung noch zu prüfen. Physischer Tablet-Praxistest bleibt offen.

---

# Aktueller Entwicklungsstand – DNS-/IP-Wiederverwendung (02.12.2026)

- Separater Branch `fix/dns-ip-ownership` auf Basis develop nach PR #74. Reproduzierter Fehler aus dem früheren PhilipsTV/Shelly-Praxistest: DNS-Cache und Zuordnung waren ausschließlich IP-basiert.
- Zentraler `DnsIdentityResolver` in `dns.py`: genau ein aktiver TR-064-MAC-Besitzer, andere IP-Ansprüche nur bei explizit inaktiven Geräten zulässig. Keine neue DNS-Zuordnung für inaktive/unklare Geräte; gemeldete IP, FRITZ!Box-Name, MAC, Entity-IDs und Historie bleiben unverändert. DNS-Anzeige fällt bei fehlendem aktuellen Nachweis auf bestehenden TR-064-Namen zurück. IPv6-Adressen kanonisch vergleichen.
- Positive und negative DNS-Cache-Ergebnisse (15 Minuten) nur für aktuelle MAC/IP-Bindung; bei Konflikt, Offline-Übergang, Verschwinden oder Wechsel sofort verwerfen. Vorwärtsbestätigten PTR weiterhin voraussetzen. Begrenzte lokale Historie zuletzt akzeptierter Namen pro IP verhindert Übernahme eines bekannten alten PTR durch neuen MAC-Besitzer; bei diesem Konflikt nächste Abfrage ohne Negativ-Cache. DNS beweist keine MAC-Zuordnung; unbekannte alte Upstream-PTRs nach Neustart sind ohne zusätzliche Quelle nicht sicher erkennbar. Keine zusätzliche Netzwerksuche, keine Änderungen an Topologie, SNMP/ICMP-Statusauflösung oder Frontend.
- 13 neue Regressionstests; erster CI-Lauf #1567/#1568 wegen ungültiger ausgeschriebener IPv6-Testadresse fehlgeschlagen (438/439 bestanden); Testfixture in Commit `edaaa9ae6353fd21af18c9095ce5c3da2df9ab26` korrigiert, produktive Logik unverändert. [Validate #1570](https://github.com/arator68/fritzbox-network-insight/actions/runs/46836102216) und [Marketplace #1571](https://github.com/arator68/fritzbox-network-insight/actions/runs/46836336031) erfolgreich, alle 439 Tests und Hassfest bestanden.
- HA-Praxistest 02.12.2026: aktive Shelly-Steckdose 192.168.178.23 mit korrektem DNS-Namen; inaktiver PhilipsTV 192.168.178.35 mit DNS null und erhaltenem Namen/IP. Brother-Scanner 192.168.178.71 zunächst offline (DNS null), nach Einschalten online (DNS Brother-Scanner.koch.local), MAC/IP/Name/Hersteller/Modell unverändert, LAN/FDB-Erreichbarkeit über SG3428 Port 1/0/6 wieder vorhanden. IP-Kollisionen und Besitzerwechsel durch Regressionstests geprüft, nicht künstlich im produktiven Netzwerk erzeugt.
- [PR #75](https://github.com/arator68/fritzbox-network-insight/pull/75) nach develop gemergt (Merge-Commit `ad6014e3bc3deff63f3dc5052db64893826018b3`). Main unverändert; abschließende develop-Validierung nach Merge/Dokumentationscommit noch zu prüfen.

## Weitere offene Arbeiten

- Physischer Tablet-Praxistest.

---

# Aktueller Entwicklungsstand – Weitere HA-Registry-Quellen (02.12.2026)

- PR #74 nach `develop` gemergt (Merge-Commit `9e62b346d34d79d1d069c8a8d2677b275f839496`), geprüfter Feature-Head `bbef99e791c492fb26f5b883477644b8dac998cc`. [Validate #1562](https://github.com/arator68/fritzbox-network-insight/actions/runs/46833014385) und [manueller Marketplace-Workflow #1563](https://github.com/arator68/fritzbox-network-insight/actions/runs/46833289083) vollständig erfolgreich. Main unverändert.

- Feature-Branch `feature/vacuum-xiaomi-registry-sources`, [PR #74](https://github.com/arator68/fritzbox-network-insight/pull/74): sieben zusätzliche verifizierte Registry-Domains (`dreame_vacuum`, `roborock`, `xiaomi_miot`, `xiaomi_miio`, `ecovacs`, `androidtv`, `tasmota`); insgesamt 20 explizit zugelassene Quellen. Upstream-Gerätemetadaten geprüft. MAC muss im Netzwerk und im HA-Register übereinstimmen, Hersteller sowie Modell oder Modell-ID müssen vorhanden sein; keine Übernahme aus eigenen/geteilten oder widersprüchlichen Datensätzen. Bestehende Protokollinformationen haben Vorrang. Xiaomi Miot: eindeutige kombinierte Versionsangaben trennen, Proxy-Untergeräte nicht als unabhängige Quellen verwenden. Android-TV-Softwareversion nicht als Firmware ausgeben.
- 18 zusätzliche Regressionstests im gesamten Feature-Branch. Keine zusätzlichen Cloud-Abfragen, Zugangsdaten, Bibliotheken, Änderungen an Topologie, Entity-IDs, Karte oder Konfiguration. VeSync, Tuya, LocalTuya und Tuya Local bleiben zurückgestellt.
- Validate #1556 für sieben neue Quellen erfolgreich. Marketplace-Praxistest Fire TV: Hersteller Amazon, Modell AFTSSS (Fire TV), Softwareversion 9 jeweils mit Quelle `ha_registry · androidtv` bestätigt. AVM-Mesh bleibt Topologienachweis. Gemeinsames Software-/Firmwarefeld im Network Center in Deutsch und Englisch einschließlich Diagnose als Softwareversion/Software version beschriftet; bestehende Frontend-Tests prüfen beide Übersetzungen. Validate #1559 und manueller Marketplace-Workflow #1560 erfolgreich; deutsche Softwareversionsbeschriftung am Fire TV praktisch bestätigt. Dreame-Praxistest: Dreametech™, dreame.vacuum.r5039h, Softwareversion 4.3.9_3999 mit Registry-Quellenangabe bestätigt. Upstream `hardware_version` liefert bei fehlendem `hw_ver` den Ersatzwert `Linux`; diesen nur für `dreame_vacuum` bei der Identitätsanreicherung verwerfen, Rohdiagnose und echte Hardwareversionen erhalten. Zusätzlicher Regressionstest. Abschließender Dreame-Praxistest via Marketplace: Ersatzwert Linux und zugehörige Diagnosequelle verschwunden, Hersteller, Modell und Softwareversion weiterhin vorhanden. AVM-Mesh-Netzwerkpartner wechselte sichtbar von 7560 zur 7590 AX. Android TV und Dreame praktisch bestätigt; fünf weitere Quellen anhand Upstream-Code und Regressionstests geprüft, kein separater HA-Praxistest. Abschließende develop-Validierung und Veröffentlichung nach Merge/Dokumentationscommit noch zu prüfen.

## Weitere offene Arbeiten

- DNS-/IP-Wiederverwendung: zentrale Zuordnung absichern.
- Physischer Tablet-Praxistest.

---

# Aktueller Entwicklungsstand – CI-Wartung Node.js 24 (01.12.2026)

- [PR #73](https://github.com/arator68/fritzbox-network-insight/pull/73) nach `develop` gemergt (Merge-Commit `6659d0d089d840e9c7df790f2cdd17a167d59ec5`).
- In `.github/workflows/validate.yml` Checkout v4 → v5 und Setup Python v5 → v6 in beiden Jobs aktualisiert. Offizielle Action-Definitionen verwenden Node.js 24. Hassfest ist eine Composite Action und bleibt unverändert.
- [Validate #1547](https://github.com/arator68/fritzbox-network-insight/actions/runs/46729465556) erfolgreich auf Feature-Head `a8d09bf5dd9d11414f56b617b3c2b13e9100f8d5`; Python-/JS-Validierung, Regressionstests und Hassfest bestanden. Pre-Release-Job im PR erwartungsgemäß übersprungen.
- Ausschließlich CI-Wartung; Python 3.12, Berechtigungen, Trigger, Paketierung und Integrationscode unverändert. Kein gesonderter HA-Praxistest erforderlich. Main unverändert. Abschließende develop-Validierung einschließlich Release-Job noch zu prüfen.
- Vorheriger Dokumentationscommit `d9fb599c` ebenfalls erfolgreich validiert ([Validate #1545](https://github.com/arator68/fritzbox-network-insight/actions/runs/46729095590)).

## Weitere offene Arbeiten

- DNS-/IP-Wiederverwendung: zentrale Zuordnung absichern.
- Physischer Tablet-Praxistest.

---

# Aktueller Entwicklungsstand – Kontextbezogene Hilfelinks (01.12.2026)

- [PR #72](https://github.com/arator68/fritzbox-network-insight/pull/72) erfolgreich nach `develop` gemergt (Merge-Commit `221e16fe97f85ec675327ed13b045059bae3e5fe`); geprüfter Feature-Head `6a67b309c76c76bc3e2d7b1d07ed5fa811261c6d`.
- [Validate #1541](https://github.com/arator68/fritzbox-network-insight/actions/runs/46727027070) und [Validate #1542](https://github.com/arator68/fritzbox-network-insight/actions/runs/46727047870) erfolgreich; Python-Kompilierung, JavaScript-Syntax, Regressionstests und Hassfest bestanden.
- HA-Praxistest des korrigierten Feature-Branches über Marketplace am 01.12.2026: Nutzer bestätigt alle zuvor besprochenen Funktionen als erfolgreich. Keine separate Screenshot-Prüfung in diesem Chat. [Manueller Validate #1543](https://github.com/arator68/fritzbox-network-insight/actions/runs/46727601238) erfolgreich.
- Main unverändert. Automatische develop-Validierung und Pre-Release nach dem Merge bzw. Dokumentationscommit separat prüfen.

## Weitere offene Arbeiten

- DNS-/IP-Wiederverwendung: zentrale Zuordnung absichern.
- Physischer Tablet-Praxistest.
- GitHub Actions Node.js-20-Abkündigungswarnung: mit PR #73 bearbeitet (siehe aktueller Stand).

## Verlauf der Umsetzung

- Zweisprachige [Hilfeseite](HELP.md) bereits als reine Dokumentationsänderung auf develop veröffentlicht, damit die Links auch während des Feature-Praxistests erreichbar sind und nach Löschen des Feature-Branches gültig bleiben.
- Native Hilfe-Schaltfläche verwendet bei Custom-Integrationen `manifest.json.documentation`: verweist nun auf die zentrale Hilfeseite mit Deutsch/English und Kapitelübersicht. Keine Änderung der HA-Oberfläche oder automatische Spracherkennung am Fragezeichen.
- Alle 16 Optionsdialoge und der initiale Einrichtungsdialog erhalten sprachabhängige Markdown-Links zum passenden Kapitel; bei fehlgeschlagenen Verbindungstests zur Fehlerbehebung. Vorhandene Beschreibungstexte, Platzhalter und Selektorwerte bleiben erhalten. Englische Übersetzung und `strings.json` identisch.
- HA-Praxistest nach grünem Validate #1539 (407 Tests, Hassfest erfolgreich): Fragezeichen öffnet die zweisprachige Hilfeseite. Deutscher SNMP-Dialog zeigte jedoch englische Beschreibung. Ursache im HA-Quellcode `homeassistant/helpers/translation.py` bestätigt: `_validate_placeholders` verwirft lokalisierte Texte mit abweichenden Platzhalternamen. Korrektur: ein gemeinsamer `help_base_url`-Platzhalter in beiden Sprachen, sprachabhängiger Dateiname und Kapitelanker in der Übersetzung; zusätzlicher Test vergleicht die Platzhaltermengen aller 17 Beschreibungen nach der HA-Formatter-Regel. 408 Tests vorgesehen; abschließende CI und erneuter Praxistest erfolgreich (siehe oben).
- Validate #1537: sieben Fehler in bestehenden AST-basierten Management-Tests, da die isoliert ausgeführten Methoden ihre neue Hilfsfunktion nicht importierten. Testumgebungen laden nun die tatsächliche Funktion; SNMP-Erfolg und -Fehler prüfen die kombinierten Platzhalter. Keine Regressionstests entfernt oder abgeschwächt. Erneute CI inzwischen erfolgreich.
- Validate #1535: 405 Regressionstests erfolgreich; Hassfest beanstandete direkte URLs in Übersetzungen. Korrektur: zentrale URL-Erzeugung in `configuration_help.py`, native `description_placeholders` für beide Sprachen, alle Formaufrufe über eine kleine Hilfsfunktion; bestehende Formargumente und Ergebnisplatzhalter bleiben erhalten. Vier zusätzliche Regressionstests prüfen Ziel der Hilfe-Schaltfläche, Sprachzuordnung, Kapitelanker, Platzhalterweitergabe und Abdeckung aller Formaufrufe. README aktualisiert. Keine Änderung an Konfigurationslogik, Topologie, gespeicherten Einstellungen oder Entitäten. CI, Feature-Release und HA-Praxistest inzwischen erfolgreich.

---

# Aktueller Entwicklungsstand – Mehrsprachige Konfigurationshilfe (01.12.2026)

- [PR #71](https://github.com/arator68/fritzbox-network-insight/pull/71) nach develop gemergt (`5aad258a1808001ff887915e9ec3aab94696cafb`), geprüfter Feature-Head `74a4c46a7f9f0adce301064f360561415347b442`.
- Native Optionsdialoge mit deutsch- und englischsprachigen Beschreibungen im Hauptmenü, Repeater-/SNMP-Verwaltung, ICMP, LAN-Port-Status und FRITZ!Box-Hinweis sowie Feldhinweisen. Selektoren, Werte, Navigation, gespeicherte Einstellungen, Runtime, Topologie und Entity-IDs unverändert. `strings.json` entspricht `translations/en.json`.
- Benutzerhandbuch [Deutsch](CONFIGURATION.de.md) und [English](CONFIGURATION.md), mit Voraussetzungen, Aktionen, Prüfmodi, Topologie und Fehlerbehebung; README auf develop verlinkt beide Fassungen.
- Vier neue Regressionstests für Hilfeabdeckung, Übersetzungsstruktur, Platzhalter, Selektorwerte und Handbuchlinks. [Validate #1529](https://github.com/arator68/fritzbox-network-insight/actions/runs/46719171334) und [manueller Validate #1530](https://github.com/arator68/fritzbox-network-insight/actions/runs/46719966066) erfolgreich; 403 Tests, keine Fehler.
- Manueller Feature-Release praktisch bestätigt: Workflow auf `feature/configuration-help` manuell gestartet; Validierung und Veröffentlichung erfolgreich, [Pre-Release 0.2.0-dev.1530](https://github.com/arator68/fritzbox-network-insight/releases/tag/0.2.0-dev.1530) enthält Installations-ZIP und verweist auf den getesteten Feature-Head. Marketplace erkannte das Update von 0.2.0-dev.1526 und die neuen Dialoge waren nach Installation sichtbar.
- HA-Praxistest: Hauptmenü, Repeater-Verwaltung, Auswahl- und Bearbeitungsdialog mit Feldhinweisen anhand von Screenshots geprüft. Nutzer bestätigt die übrigen Dialoge als erfolgreich getestet. Deutsche Dialoge praktisch bestätigt; englische Fassung automatisiert geprüft und auf Wunsch ohne separaten englischen UI-Praxistest übernommen.
- Vorheriger HA-Praxistest: Pre-Release 0.2.0-dev.1526 installiert. Neues Integrationssymbol im Marketplace und in Geräte & Dienste sichtbar. Nach Browser-Reload beide Versionsanzeigen 0.2.0-dev.1526. Kein Versionsfix erforderlich.
- Reguläre automatische develop-Releases und manuelle Feature-Releases über Marketplace sind praktisch bestätigt. Neue develop-Pushes erzeugen nach erfolgreicher Validierung weitere Pre-Releases. Main-Runtime unverändert.

## Weitere offene Arbeiten

- DNS-/IP-Wiederverwendung: zentrale Zuordnung absichern.
- Physischer Tablet-Praxistest.
- Separate englische UI-Prüfung bei Gelegenheit.
- GitHub Actions Node.js-20-Abkündigungswarnung bei Gelegenheit bereinigen.


---

# Aktueller Entwicklungsstand – Marketplace-Releases (01.12.2026)

- [PR #65](https://github.com/arator68/fritzbox-network-insight/pull/65) nach develop gemergt (`53d6f1bc689cc4c6733452be284e8636606c3c74`), [PR #66](https://github.com/arator68/fritzbox-network-insight/pull/66) nach main gemergt (ausschließlich `hacs.json`, keine Runtime-Änderung). Beide CI-Validierungen erfolgreich; develop 398 Tests, davon vier neue Paket-/Versionierungstests.
- [Validate #1515](https://github.com/arator68/fritzbox-network-insight/actions/runs/46710701058) hat auf develop das erste [Pre-Release 0.2.0-dev.1515](https://github.com/arator68/fritzbox-network-insight/releases/tag/0.2.0-dev.1515) erfolgreich veröffentlicht; Tag zeigt auf den exakt validierten Merge-Commit, Installationsasset `fritzbox_network_insight.zip` vorhanden.
- Automatische Veröffentlichung nach erfolgreicher Validierung des aktuellen develop-Heads; manuelle Validierung/Veröffentlichung für aktualisierte feature/fix-Branches per Actions → Validate → Run workflow. Reguläre PRs und Feature-Pushes, Tags sowie main veröffentlichen nicht. Kein stabiler Release. Separater Release-Job mit contents:write; Validierung lesend.
- Installations-ZIP enthält die gesamte Integration einschließlich Netzwerk-Karte und Übersetzungen; Version im Paket aus CI-Laufnummer (Retry-Suffix), Source-Manifest unverändert. Kein Eingriff in Integrationskonfiguration, Entity-IDs oder Runtime.
- Automatischer Release praktisch auf GitHub bestätigt. Marketplace-Übernahme der bestehenden manuellen Installation mit Pre-Release `0.2.0-dev.1520` am 01.12.2026 erfolgreich. Manueller Feature-Dispatch und Marketplace-Update auf eine neuere Version weiterhin offen. Jeder weitere validierte develop-Push, auch ein Dokumentationscommit, kann einen neueren Pre-Release erzeugen.
- Anleitung: [MARKETPLACE_RELEASES.md](MARKETPLACE_RELEASES.md).

## HA-Praxistest – Marketplace-Installation (01.12.2026)

- Öffentliches Repository über Marketplace hinzugefügt; keine zusätzlichen Zugangsdaten abgefragt. Integration zunächst als nicht installiert angezeigt, obwohl sie manuell installiert war. Ohne Vorabversionen wurde der alte main-Commit angeboten, nicht installieren.
- Im Drei-Punkte-Menü der Repository-Detailseite „Vorabversionen einschließen“ aktiviert. Danach wurde `0.2.0-dev.1520` zur Installation angeboten. „Informationen aktualisieren“ ist ebenfalls in diesem Menü verfügbar.
- Installation ohne vorheriges Entfernen der Integration, anschließend HA-Neustart. Marketplace meldet „Version 0.2.0-dev.1520 installiert“ und „FRITZ!Box Network Insight ist installiert und eingerichtet“.
- Network Center mit 72 Geräten, 65 Verbindungen, 66 online und 6 offline angezeigt; Netzwerk-Map und Gerätezuordnung sichtbar. Bestehende Konfiguration nutzbar; bisheriger Lovelace-Ressourceneintrag mit `?v=45` unverändert und funktionsfähig. Kein vollständiger Vergleich aller Entity-IDs oder sämtlicher Einstellungen durchgeführt.
- README-Badges werden auch im Marketplace korrekt angezeigt. Update von `0.2.0-dev.1520` auf `0.2.0-dev.1522` im Marketplace angeboten; Nutzer bestätigt anschließend funktionierende Installation. Kein vollständiger separater Vergleich aller Einstellungen/Entitäten. Manueller Feature-Release-Test steht aus.
- Eigenes Integrationssymbol in `brand/icon.png` (256×256) und `brand/icon@2x.png` (512×512) ergänzt, auch im Standardbranch vorgesehen. Release-Paketprüfung verlangt beide Dateien; zusätzlicher PNG-Regressionstest prüft Format, Maße, Prüfsummen und Bilddaten. Kein Eingriff in Runtime. CI und sichtbare Symbolanzeige in HA/Marketplace noch zu prüfen.

## README und Projektstatus

- README auf main und develop auf aktuellen Funktionsumfang, Marketplace-Pre-Releases und manuelle ZIP-Installation ausgerichtet. Dynamische Badges für Pre-Release-Version, Validate auf develop und MIT-Lizenz; Home Assistant und Marketplace als Custom-Integration/Custom-Repository gekennzeichnet. Keine Behauptung einer offiziellen Kataloglistung. Testanzahl nicht statisch als Badge hinterlegt; aktuelle Zahl steht im CI-Protokoll. Screenshots der privaten Installation erst nach Anonymisierung ergänzen. Keine Änderung an Runtime, Tests oder Release-Workflow.

## Weitere offene Arbeiten

- Manuelles Feature-Release praktisch verifizieren.
- Anzeige des neuen Integrationssymbols in HA/Marketplace praktisch prüfen.
- DNS-/IP-Wiederverwendung: zentrale Zuordnung absichern.
- Physischer Tablet-Praxistest.


---

# CI-Wartung – 01.12.2026 (nach PR #64)

- [PR #64](https://github.com/arator68/fritzbox-network-insight/pull/64) nach `develop` gemergt (`aed59581991f14499476bfa2d78829c6977be38d`). Ausschließlich redundanten Workflow `.github/workflows/internal-topology-tests.yml` entfernt.
- Zentraler Workflow `validate.yml` unverändert: Python-Kompilierung, JavaScript-Syntaxprüfung, vollständige Testsuite inklusive `test_internal_graph.py`, Hassfest. Alle 46 Testdateien unverändert; [Validate #1508](https://github.com/arator68/fritzbox-network-insight/actions/runs/46708370568) erfolgreich, 394 Tests ohne Fehler oder übersprungene Tests.
- Reine CI-Wartung; keine Änderung am Integrationscode, kein HA-Neustart und kein gesonderter HA-Praxistest erforderlich. Main unverändert.

---

# Aktueller Entwicklungsstand – 01.12.2026 (nach PR #47)

**Branch:** `develop` · **Letzter Feature-Merge:** [PR #47](https://github.com/arator68/fritzbox-network-insight/pull/47), Merge-Commit `170ddcbcd4c59dd2a3e56cf096c84f54b6b3060b`. Geprüfter Feature-Head `a944e6fb16bb64f20cca4114323a8f4f2a4b8653`. Main unverändert.

## Abgeschlossen: Unabhängige LLDP-/FDB-/IF-MIB-Aktualisierung

- PR #47 auf aktuellem develop nach PR #44 neu aufgebaut; alte Branch-Historie erhalten. Keine Änderung der MAC-Identitäten, Entity-IDs, Karte oder Abfrageintervalle.
- LLDP unterscheidet ok/empty/timeout/snmp_error/incomplete. Fehlgeschlagene, begrenzte oder unvollständige Abfragen erhalten bisherige LLDP-Beobachtungen mit ursprünglichen Zeitstempeln. Vollständig erfolgreiche leere LLDP-Tabelle darf Links entfernen.
- Regulärer SNMP-Refresh verarbeitet LLDP, FDB, Geräteidentität und IF-MIB unabhängig. FDB-Ausfall verwirft keine gültigen LLDP-Daten; FDB-Ereignisse werden nur nach akzeptiertem Snapshot aufgelöst. Automatischer Schutz gegen leere FDB-Walks bleibt erhalten.
- Verwertbare IF-MIB-Snapshots werden unabhängig von FDB gespeichert. Fehlerhafte Portabfragen erhalten letzte brauchbare Messwerte mit unverändertem Beobachtungszeitpunkt. Versuch und historische Messung getrennt; keine alten Werte als neuer Online-Nachweis. Fehlende Einzelwerte eines verwertbaren neuen Snapshots werden nicht aus alten Werten ergänzt. Frische Port-Bindungen benötigen akzeptierte FDB- und gültige aktuelle IF-MIB-Daten.
- Automatische Abfragen veröffentlichen erst den finalen Host-Snapshot; manuelle Abfrage veröffentlicht nach Verarbeitung.
- Zentrale Verbindungsauflösung berücksichtigt nach einer bereits zulässigen AVM/FDB-Elternkorrektur den stärkeren LLDP-Nachweis, wenn Switch-MAC und exakter Port übereinstimmen und nur eine direkte LLDP-Verbindung vorliegt. Keine Änderung der Elternauswahl, keine Umgehung der AVM-Pfadprüfung, keine Aufwertung bei mehrdeutigen oder widersprüchlichen LLDP-Nachweisen. WLAN bleibt ausgeschlossen.
- [Validate #1502](https://github.com/arator68/fritzbox-network-insight/actions/runs/46699206185) und abschließender [Validate #1504](https://github.com/arator68/fritzbox-network-insight/actions/runs/46701713245) erfolgreich (Python, JavaScript, Regressionstests, Hassfest). Regressionstests für fehlgeschlagene, begrenzte und leere LLDP-Abfragen, unabhängige Aktualisierung, historische Zeitstempel, Publikation und LLDP-Nachweis nach AVM/FDB-Elternkorrektur.

## HA-Praxistests – 01.12.2026

- Installation und Neustarts erfolgreich. Erster Feature-Head `517e9a1`: SG3428 meldete in zwei automatischen Zyklen (17:09:33 und 17:15:16 UTC) jeweils vier eindeutig per MAC zugeordnete LLDP-Nachbarn, darunter Server-3 an Port 16. FDB 54/53 Einträge, IF-MIB 29 Schnittstellen, Port 16 up/1000 Mbit/s. Sensor und Network Center zeigten zunächst nur FDB als ausgewählten Nachweis.
- Folgekorrektur `a944e6f` praktisch bestätigt: Server-3 (MAC 2C:CF:67:EF:3B:60) mit SG3428 als Netzwerkpartner, LAN, Endgerät, Port 16, 1000 Mbit/s und `lldp_last_observed`. Portattribute: `direct_connection: confirmed`, `interface_name: gigabitEthernet 1/0/16`, `speed_source: ifHighSpeed`, `oper_status: up`.
- HA-Verlauf am 01.12.2026 von ca. 18:23 bis 18:45 MEZ: Port 16, 1000 Mbit/s und LLDP-Nachweis rund 22 Minuten stabil; keine sichtbaren Wechsel auf unbekannt oder FDB. Portgeschwindigkeit im gesamten dargestellten Zeitraum 17:00–18:45 MEZ stabil. Keine absichtlich provozierten SNMP-Ausfälle im laufenden Netz; Fehlerfälle automatisiert abgedeckt. Kein separater vollständiger Verkabelungs- oder Tablet-Test.

## Weitere offene Arbeiten

- DNS-/IP-Wiederverwendung: zentrale Zuordnung absichern.
- Physischer Tablet-Praxistest.

PR #37 und #49 als überholt geschlossen, PR #44 und #47 erfolgreich übernommen.


---

# Aktueller Entwicklungsstand – 01.12.2026 (nach PR #44)

**Branch:** `develop` · **Letzter Feature-Merge:** [PR #44](https://github.com/arator68/fritzbox-network-insight/pull/44), Merge-Commit `ab2fb78d95afbc6f7b9591756f82bc2c2990f95f`. Geprüfter Feature-Head `894081b333cf0e42885c9564119474642253ab8d`. Main unverändert.

## Abgeschlossen: Entfernung manueller Topologieverbindungen

- PR #44 auf Basis des develop-Standes nach PR #61 neu aufgebaut, alter Branch-Verlauf erhalten.
- Manuelle Topologiespeicherung, Laden/Speichern/Aktualisieren, HA-Dienste `confirm_topology_link` und `remove_topology_link`, entsprechende Diagnosefelder und manuell abgeleitete Verbindungen/Downstream-Zweige entfernt. Alte manuelle Speicherdateien werden weder geladen noch ausgewertet noch automatisch gelöscht.
- Interner Graph Modellversion 13. Generische Branch-Felder bleiben aus Kompatibilitätsgründen leer. FDB-Kandidaten sind lesende, unverifizierte Beobachtungen, keine bestätigten direkten Kabel. Automatische AVM-/LLDP-/FDB-Erfassung, Elternauflösung, Port-Historie, ICMP, Registry-Identifikation und Network Center bleiben erhalten.
- [Validate #1498](https://github.com/arator68/fritzbox-network-insight/actions/runs/46694881335) und [Internal topology tests #209](https://github.com/arator68/fritzbox-network-insight/actions/runs/46694881285) erfolgreich. Regressionstests prüfen, dass alte manuelle Einträge keine Auswirkungen auf die automatische Topologie haben.

## HA-Praxistests – 01.12.2026

- Installation und Neustart erfolgreich. Beide manuellen Dienste fehlen im HA-Aktionsmenü; alle fünf übrigen Dienste sind verfügbar.
- Topologiediagnose mit Modellversion 13: 74 Knoten, 58 Links, 53 FDB-Beobachtungen, acht Portgruppen. LLDP-Nachbarn am SG3428: FRITZ!Box 7590 AX (Port 1), FRITZ!Box 7560 (Port 8), Desktop-PC (Port 13), Server-3 (Port 16). FDB-Reichweite am Port 2 (TL-SG1024DE), 3 (NAS), 7 (Drucker), 10 (Hue) weiterhin vorhanden.
- Netzwerk-Map: 23 zugeordnete WLAN-Geräte der FRITZ!Box 7560, Verbindungslinien und Gerätdetails im Dialog bestätigt. Network-Center-Gerätedialog funktioniert; WLAN-Werte vorhanden, keine LAN-Port-Geschwindigkeit bei geprüften WLAN-Geräten. Keine sichtbaren Regressionen in den geprüften Ansichten. Kein separater vollständiger Verkabelungs- oder Tablet-Test in diesem PR.

## Weitere offene Arbeiten

- PR #47: LLDP-/FDB-Aktualisierung und stabile Switch-Port-Sensoren auf Basis des aktuellen develop prüfen und neu aufarbeiten. Fehlgeschlagene LLDP-Abfragen dürfen vorhandene Beobachtungen nicht fälschlich entfernen.
- DNS-/IP-Wiederverwendung: zentrale Zuordnung absichern.
- Physischer Tablet-Praxistest.

PR #37 und #49 als überholt geschlossen.


---

# Aktueller Entwicklungsstand – 01.12.2026 (nach PR #61)

**Branch:** `develop` · **Letzter Feature-Merge:** [PR #61](https://github.com/arator68/fritzbox-network-insight/pull/61), Merge-Commit `e3b20bf7737029ee95be3a9c43c1efff300e87ab`. Geprüfter Feature-Head `b36faea2f0e4838ee499f0d3bd73f4fbe46a0124`. Main unverändert.

## Abgeschlossen: Globale ICMP-Prüfmodi und lokalisierte Konfiguration

- Drei ICMP-Modi: deaktiviert, alle bekannten Geräte automatisch prüfen, nur ausgewählte Geräte prüfen. Neue Konfigurationen starten mit automatisch; vorhandene Konfigurationen ohne expliziten Modus behalten das bisherige Verhalten. Gespeicherte MAC-Auswahl bleibt unabhängig vom Modus erhalten.
- Automatischer Modus verwendet bekannte Hosts; keine IP-Bereichsscans. Maximal acht Ziele je Zyklus, vier gleichzeitig und mindestens 60 Sekunden zwischen Versuchen je Gerät. Lokale IPv4, eindeutige IP/MAC-Zuordnung und verifizierte ARP-Nachbartabelle sind erforderlich. Keine negative Statusaussage bei ausbleibender Antwort. Separate LAN-Port-Wiederherstellungsprüfung bleibt auch bei deaktiviertem allgemeinem ICMP-Modus erhalten.
- Hauptmenü, ICMP-Modus, Repeater- und SNMP-Aktionsauswahl sowie Verbindungstestergebnisse verwenden native Home-Assistant-Übersetzungen DE/EN statt Serversprache. Repeater/SNMP: Aktion und Zielgerät getrennt, Aktivieren/Deaktivieren bietet passende Geräte an. Gerätebezeichnungen, gespeicherte Zugangsdaten und sonstige Optionen bleiben unverändert. Alle 13 Registry-Quellen aus PR #62/#63 erhalten.
- [Validate #1495](https://github.com/arator68/fritzbox-network-insight/actions/runs/46666171661) erfolgreich: Python, JavaScript, Regressionstests und Hassfest. Vorherige CI-Fehler durch veraltete SNMP-Testaufrufe und unzulässige Selector-Schlüssel korrigiert.

## HA-Praxistests – 01.12.2026

- Hauptmenü, ICMP-, Repeater- und SNMP-Dialoge auf Englisch bestätigt. Repeater-Flur (192.168.178.63): zweistufige Auswahl und Verbindungstest erfolgreich, 13 WLAN-Geräte. SG3428: SNMP-Verbindungstest erfolgreich und englische Ergebnismeldung.
- Automatische ICMP-Prüfung: Diagnose enthielt sieben Ziel-MACs, sechs ohne Antwort und eine erfolgreiche, MAC-verifizierte Antwort des TL-SG1024DE. Keine Antwort wird nicht als zusätzlicher Offline-Nachweis gewertet.
- TL-SG1024DE (EC:75:0C:C2:68:F7, 192.168.178.49): alle drei Modi anhand der tatsächlich publizierten Statusattribute bestätigt.

| Modus | TR-064 Active | Aufgelöster Status | Quelle | Nachweis |
|---|---|---|---|---|
| Automatisch | false | online | icmp | 16:18:57 UTC, neighbour_mac_verified=true |
| Deaktiviert | false | offline | tr064 | 16:20:08 UTC, kein ICMP-Nachweis |
| Ausgewählte Geräte | false | online | icmp | 16:23:29 UTC, neighbour_mac_verified=true |

- Erhalt der gespeicherten Einzelauswahl nach Wechsel auf automatisch vom Nutzer abschließend bestätigt. Selektive Zielauswahl am TL-SG1024DE praktisch bestätigt; vollständiger Ausschluss aller anderen Probeziele nicht separat anhand neuer Zeitstempel geprüft. Deutsche UI, sämtliche Repeater-/SNMP-Mutationen und Fehlerdialoge nicht separat praktisch geprüft; automatisierte Regressionstests ergänzen die Praxistests.

## Weitere offene Arbeiten

- DNS-/IP-Wiederverwendung: zentrale Zuordnung absichern.
- Physischer Tablet-Praxistest.


---

# Aktueller Entwicklungsstand – 01.12.2026 (nach PR #63)

**Branch:** `develop` · **Letzter Feature-Merge:** [PR #63](https://github.com/arator68/fritzbox-network-insight/pull/63), Merge-Commit `7811d2f0746b2418031639610a8c3d58a2900c78`. Geprüfter Feature-Head `b069185958a714650dd3e031f6127af417a85ca0`. Main unverändert.

## Abgeschlossen: Erweiterte Registry-Geräteidentifikation

- 13 explizit freigegebene Quellen für Geräteidentifikation: `shelly`, `meross_lan`, `reolink`, `tapo_control`, `tplink`, `synology_dsm`, `hue`, `brother`, `sonos`, `esphome`, `wled`, `androidtv_remote`, `samsungtv`.
- Hersteller und Modell oder Modell-ID erforderlich; fehlende Modellnamen werden nicht erfunden. Bei reinen Modell-ID- und Modellnamen-Datensätzen ohne gemeinsamen Nachweis keine widersprüchliche Kombination. Protokollinformationen haben Vorrang. Unabhängige übereinstimmende Quellen werden feldweise ausgewiesen; geteilte oder widersprüchliche Registry-Identitäten bleiben ausgeschlossen.
- Ausschließlich Anreicherung bereits erfasster Netzwerkgeräte anhand einer expliziten übereinstimmenden Netzwerk-MAC. Keine Hostanlage aus Registry-Datensätzen, keine Zuordnung über Namen/IP/Hub-Identifier/Bluetooth-MAC, keine Übernahme MAC-loser Child-Geräte. Hue-Bridge statt Zigbee-Kinder; mehrere vom NAS gemeldete MACs führen nicht zur Zusammenführung der Netzwerkhosts. ESPHome-Metadaten können die konfigurierte Projektidentität bezeichnen.
- Quellenanzeige durch das vorhandene zentrale Modell und die bestehende Karte. Keine zusätzliche Netzwerkabfrage, keine Topologie- oder Kartenänderung.
- 24 neue Testmethoden in PR #63 einschließlich MAC-Zuordnung, Hub-/Child-Trennung, Modell-ID ohne Modellnamen, Konfliktprüfung, Protokollvorrang und Quellenzuordnung. [Validate #1483](https://github.com/arator68/fritzbox-network-insight/actions/runs/46659096085) für den letzten Feature-Head erfolgreich.

## HA-Praxistests – 01.12.2026

Sieben der 13 Quellen sind anhand von Nutzer-Screenshots praktisch bestätigt:

| Quelle | Gerät | Nachgewiesene Registry-Angaben |
|---|---|---|
| shelly | Shelly-Gerät (PR #62) | Hersteller, Modell, Modell-ID, Hardware, Firmware |
| meross_lan | MSS305-UN (PR #62) | Hersteller, Modell, Hardware, Firmware |
| reolink | Video Doorbell WiFi | Hersteller, Modell, Hardware, Firmware |
| tapo_control | TP-Link C200 | Hersteller, Modell, Hardware, Firmware |
| synology_dsm | DS224+ | Hersteller, Modell, DSM 7.4.1-90080 Update 2 |
| hue | Hue Bridge BSB002 | Hersteller, Modell, Modell-ID, Firmware |
| brother | HL-3040CN series | Modell-ID HL-3040CN, Firmware 1.18; vorhandene Hersteller-/Modellinformationen bleiben erhalten |

Alle neuen Praxistest-Screenshots zeigen die jeweilige `ha_registry · <domain>`-Quelle für die tatsächlich ergänzten Identitätsfelder. MAC-Hersteller bleibt separat; Verbindungs- und Statusdiagnosen werden unverändert dargestellt. Die sechs weiteren Quellen `tplink`, `sonos`, `esphome`, `wled`, `androidtv_remote` und `samsungtv` sind durch automatisierte Regressionstests abgedeckt; ein praktischer HA-Nachweis steht dafür noch aus.

## Weitere offene Arbeiten

- [PR #61](https://github.com/arator68/fritzbox-network-insight/pull/61): globale ICMP-Prüfmodi bleiben unabhängig; vor Merge aktuellen develop-Stand sowie CI und Praxistest prüfen.
- DNS-/IP-Wiederverwendungsfehler: zentrale Zuordnung absichern.
- Physischer Tablet-Praxistest.


---

# Aktueller Entwicklungsstand – 01.12.2026 (nach PR #62)

**Branch:** `develop` · **Letzter Feature-Merge:** [PR #62](https://github.com/arator68/fritzbox-network-insight/pull/62), Merge-Commit `35f76f6461a243af2c9b7e2e833b25da41e49094`. Technischer PR-Head `f5c6ea7a90dce4d449015c12b4851ff19aff364c`. Main unverändert.

## Abgeschlossen: Meross-LAN-Geräteidentifikation und Identitätsdiagnosen

- `meross_lan` ist neben Shelly eine explizit vertrauenswürdige Registry-Quelle. Netzwerk-MAC und Hersteller/Modell/Hardware/Firmware stammen aus dem Geräte-Descriptor der [Meross-LAN-Geräteverwaltung](https://github.com/krahabb/meross_lan/blob/master/custom_components/meross_lan/helpers/device.py). Keine Erweiterung auf Meross Cloud. Fehlende Modell-ID und Seriennummer werden nicht erfunden.
- Bestehende MAC-basierte Zuordnung, Ausschluss eigener/geteilter Registry-Datensätze, Konfliktprüfung, Vorrang vorhandener Protokolldaten, feldweise Quellenangaben und kontrollierte Projektion bleiben unverändert. Keine zusätzlichen Netzwerk- oder Cloud-Abfragen, keine Topologieänderung.
- Das zentrale `network_center`-Modell liefert feldbezogene `identity_sources` für tatsächlich dargestellte Werte mit expliziter Quellenangabe (Registry samt Integrationsname, explizite Protokollquellen, IEEE MAC-Präfix). Vorhandene Firmware wird angezeigt, falls keine Softwareversion vorliegt. Keine Quellenableitung aus bloßer Geräteklassifizierung. Die Karte rendert nur die gelieferten Quellen mit DE/EN-Beschriftung; keine eigene Quellenauflösung.
- Zehn neue Regressionstests (sechs Registry-Tests, drei Modelltests, ein Frontend-Test). [Validate #1474](https://github.com/arator68/fritzbox-network-insight/actions/runs/46654429237) für den letzten Feature-Head erfolgreich.
- HA-Praxistest am 01.12.2026: Meross-Steckdose zeigt Modell mss305-un, Hardware 8.0.0, Firmware 8.3.15. Screenshots bestätigen Hersteller, Modell, Hardware und Firmware mit `ha_registry · meross_lan`; Shelly zeigt diese vier Quellen und zusätzlich Modell-ID mit `ha_registry · shelly`. MAC-Hersteller bleibt `ieee_prefix`, Status und Verbindungsdiagnosen behalten ihre separaten Quellen. Beide Registry-Quellen praktisch bestätigt.

## Weitere offene Arbeiten

- ICMP-Prüfmodi bleiben ein unabhängiger Arbeitsstand in [PR #61](https://github.com/arator68/fritzbox-network-insight/pull/61); nicht Bestandteil von PR #62. Vor dessen Merge den aktuellen develop-Stand und die Tests prüfen.
- DNS-/IP-Wiederverwendungsfehler weiterhin offen, zentrale Zuordnung absichern; keine Frontend-Korrektur.
- Weitere offene Punkte einschließlich physischem Tablet-Praxistest siehe vorherige Entwicklungsstände.


---

# Aktueller Entwicklungsstand – 01.12.2026 (nach PR #60)

**Branch:** `develop` · **Letzter Feature-Merge:** [PR #60](https://github.com/arator68/fritzbox-network-insight/pull/60), Merge-Commit `69b37080e41a98dd983153024106a6e2acc10d9b`. Technischer PR-Head `45064cf562ab8120352cb484d8f60bf2ea8ad5f7`. Main unverändert.

## Abgeschlossen: Kartenlokalisierung und Instanzauswahl

- Network Center, Netzwerk-Map, Gerätedialoge und Karten-Editor verwenden die DE/EN-Sprachdateien; HA-Oberflächensprache entscheidet, Englisch als Rückfall. Sprachwechsel aktualisiert auch offene Dialoge. Zahlenformat sprachgerecht; technische Rohdaten, Gerätenamen, Topologie und Messwertlogik unverändert.
- Frontend-Sprachmodule über den bestehenden Integrationspfad registriert. Vollständige Aktualisierung der Integration und HA-Neustart für die neue statische Registrierung erforderlich.
- Karten-Editor: übersetzte Instanzauswahl statt manueller entry_id-Eingabe. Lesender Dienst `network_center_entries` liefert ausschließlich IDs und Anzeigenamen geladener Instanzen; Modellname aus vorhandener Routeridentität, sonst Konfigurationstitel. Automatische Auswahl bei genau einer Instanz; bei mehreren explizite Auswahl erforderlich. Gespeicherte IDs werden bei Ladefehlern nicht verworfen. `ha-form.computeLabel` übersetzt die Feldbeschriftungen. Automatische Auswahl wird ohne entry_id gespeichert.
- Regressionstests für DE/EN, Sprachwechsel, Rückfallsprache, Instanzauswahl, Ladefehler und datensparsame Liste. [Validate #1464](https://github.com/arator68/fritzbox-network-insight/actions/runs/46615556341) für den letzten Feature-Head erfolgreich.
- HA-Praxistest am 01.12.2026: englische Kartenvorschau und englische Editor-Feldbeschriftungen sichtbar; Auswahlliste zeigt Automatic selection und FRITZ!Box 7590 AX (192.168.178.1). Vorschau mit 72 Geräten und LCARS-Design sichtbar. Nutzer bestätigt, dass alles gut aussieht. Kein separat dokumentierter physischer Tablet-Test oder vollständiger manueller Test sämtlicher Sprachwechsel.

## Nächster Einstieg

- Zurückgestellter DNS-/IP-Wiederverwendungsfehler: zentrale Zuordnung absichern, keine Korrektur im Frontend; siehe vorherigen Entwicklungsstand. Separater Branch auf Basis von develop.
- Weitere offene Punkte einschließlich physischem Tablet-Praxistest bleiben bestehen.


---

# Aktueller Entwicklungsstand – 01.12.2026 (nach PR #59)

**Branch:** `develop` · **Letzter Feature-Merge:** [PR #59](https://github.com/arator68/fritzbox-network-insight/pull/59), Merge-Commit `2794b01315a8040f59dd36b789b3dc73edf7e06a`. Technischer PR-Head `fd1bbe1c97b81722341f1db7327c321f94ede01c`. PR geschlossen und gemergt; develop enthält den zuletzt getesteten Dateistand unverändert. Main unverändert.

## Abgeschlossen: Network Center und grafische Netzwerk-Map

- Zentrales, versioniertes Darstellungsmodell `network_center` im Dienst `topology_view`: MAC-basierte Geräteidentitäten, Komponenten- und Endgerätezuordnung, Statistik, gemeldete Netzwerkpartner, Kanten, Layout-Reihen und Detailgraphen. Vorherige Servicefelder bleiben erhalten. Bestehende zentrale Topologieauflösung nicht verändert.
- AVM-Mesh bleibt Grundlage; LLDP/SNMP nur mit belastbarer Evidenz, FDB-Erreichbarkeit nicht als direkte Verkabelung ausgeben. Keine hartcodierten Links oder Gerätezuordnungen anhand von Namen/IPs in JavaScript. Karten führen ausschließlich Darstellung, Navigation, geometrische Anordnung und Zoom aus; keine eigene Netzwerktopologie-, Messwert- oder Signalqualitätsberechnung.
- Network Center: Suche nach Gerätename, IP oder MAC, Filter, aufklappbare Gerätegruppen, Offline- und nicht zugeordnete Geräte. Vollständige IPv4-Suchanfragen liefern nur passende Geräte. Gleich breite, dynamisch angeordnete Komponentenkacheln; Startwert und ResizeObserver korrigieren das einspaltige Layout bei zunächst unsichtbarem HA-Anzeigebereich.
- Netzwerk-Map als Dialog: Gesamtübersicht der Komponenten mit animierten Verbindungen, Unterscheidung bestätigter und gemeldeter Beziehungen. Detailgraph einer Komponente zeigt nur die zentral zugeordneten Endgeräte. Gleichmäßige Reihen, zentraler Linienkorridor bei mehreren Reihen, vollständige Namen mit Umbrüchen und WLAN-Signalbalken. Redundante Statistikfelder, Datenquellenzeile und Komponenten-Nachbarzahl aus der Map entfernt; Geräteanzahl bleibt.
- Responsive Geometrie, Touch-Bedienung, manueller Zoom 50–200 %, Standard 100 %, automatisches Einpassen des gesamten Diagramms (bei Bedarf unter 50 %), Scrollen bei Platzmangel und Neuanpassung bei Größenänderung. Animation deaktivierbar; reduzierte Bewegung wird berücksichtigt.
- Gemeinsame LAN-/WLAN-Geräteinformationen für Map und Network Center. In der Map bleibt das Fenster offen; Zurück-Navigation speichert Zoom und Scrollposition. Network-Center-Gerätekacheln öffnen denselben Inhalt als eigenen Dialog, ohne Suche, Filter oder aufgeklappte Gruppen zurückzusetzen. Direktdialog maximal 920 px breit, Höhe an Inhalt angepasst, maximal 90 % der Viewporthöhe; Diagnose aufklappbar.
- Geräteinformationen: Netzwerk, Identität, Verbindungsdaten, LAN oder WLAN, farbiger Online-/Offline-Status. Nur vorhandene Werte; gültige Null-Datenraten bleiben sichtbar. Wiederverwendung zentraler Sensor-Messwertfunktionen, gemeinsamer LAN-Port-Reader `lan_port_metadata.py`; keine LAN-Portgeschwindigkeit an WLAN-Geräten. FDB-Port/Portgeschwindigkeit als Erreichbarkeit gekennzeichnet. Quellen und Messbereiche im Diagnoseabschnitt.
- Backend-Regressionstests und Node-basierte Frontend-Vertragstests ergänzt, einschließlich Zuordnungen, Darstellung, responsive Geometrie, Zoom, Dialognavigation und verzögerter Breitenmessung. [Validate #1454](https://github.com/arator68/fritzbox-network-insight/actions/runs/46609512111) für den letzten Feature-Head erfolgreich; Merge am 01.12.2026 verifiziert. Post-Merge-CI nicht separat bestätigt.

## HA-Praxistests 30.11.–01.12.2026

- Gesamtübersicht mit Router, zwei Switches und drei Repeatern; WLAN-Verbindungen der Repeater Flur/Küche sichtbar. SG3428 mit sechs Endgeräten, Repeater Flur mit zehn und FRITZ!Box 7560 mit 23 Endgeräten grafisch geprüft. Mehrreihige Anordnung und animierte Linien im Desktop-Browser sichtbar.
- Chrome-Gerätesimulation 1280 × 800: bei 100 % Scrollen möglich, nach Einpassen mit 72 % alle 23 Endgeräte der 7560 gleichzeitig sichtbar. Kein separat bestätigter Praxistest auf einem physischen Tablet im Fully Kiosk Browser.
- WLAN- und LAN-Detailansichten im Browser bestätigt, u. a. Alexa-Schlafzimmer (5 GHz, Kanal 100, 80 MHz, −52 dBm, RX 0/TX 433 Mbit/s) und Desktop-PC (gemeldete Erreichbarkeit über SG3428, Port 1/0/13, 1000 Mbit/s Switch-Portgeschwindigkeit). Direktdialog aus Network Center bestätigt; verkleinerter Dialog mit IP 192.168.178.9 vom Nutzer ausdrücklich positiv bewertet.
- Wiederherstellung von Zoom/Scrollposition, Diagnosezustand und responsive Gerätedialoge durch automatisierte Tests abgesichert, aber vollständiger manueller Tablet-/Navigations-Praxistest nicht ausdrücklich bestätigt.
- Bei einer JS-Aktualisierung war eine Erhöhung des Versionsparameters der Lovelace-Ressource nötig, bei einer späteren nicht. Automatische Ressourcen-Versionierung noch nicht umgesetzt.

## Offene Punkte / nächster Einstieg

- Nächste fachliche Aufgabe: den zurückgestellten DNS-/IP-Wiederverwendungsfehler (siehe unten) zentral im Coordinator untersuchen und mit Regressionstests absichern; separater Feature-Branch auf Basis von develop. Keine DNS-Heuristik im Frontend.
- Physischer Tablet-Praxistest im Fully Kiosk Browser, Rücknavigation mit Zoom/Scrollposition und automatische Ressourcen-Versionierung bei Bedarf separat prüfen.
- Ältere offene Punkte bleiben bestehen: sporadische FDB-Fehler, SG3428-Hardware-/Firmwaredaten, Router-Peer-Name, temporäre TR-064-Debuglogs, weitere vertrauenswürdige Registry-Integrationen nur mit eindeutiger Evidenz. RX-/TX-Richtungssemantik gegenüber AVM-Oberfläche weiterhin nicht abschließend belegt.
- Keine Änderung an main; keine weiteren funktionalen Änderungen mit dieser Dokumentationsaktualisierung.

## Zurückgestellter Fehler: DNS-Zuordnung bei wiederverwendeter IP-Adresse

- Praxistest: FRITZ!Box meldete für einen inaktiven Philips-Fernseher (MAC 68:07:0A:88:20:FF) noch 192.168.178.23, obwohl Technitium für diese MAC 192.168.178.35 und PhilipsTV.koch.local reserviert hatte. Die aktive Shelly-Steckdose (MAC E4:65:B8:B5:6F:D4) nutzte 192.168.178.23. Der ausschließlich IP-basierte DNS-Lookup ordnete beiden Geräten denselben Steckdosennamen zu; die Kartenansicht zeigte daher zwei gleichnamige Geräte. MAC-basierte Identitäten blieben verschieden. Nach Löschen des veralteten FRITZ!Box-Eintrags war das Symptom laut Nutzer nicht mehr sichtbar.
- Nach Abschluss der Kartenentwicklung separat im Coordinator absichern: DNS-Namen nur bei belastbarer IP-/MAC-Zuordnung übernehmen; bei mehreren MACs zur selben IP den eindeutigen aktuellen Besitzer berücksichtigen, alte/offline Zuordnungen nicht mit dessen DNS-Namen überschreiben, bei Mehrdeutigkeit keine Zuordnung erzwingen. Bisherigen Gerätenamen, MAC, Entity-IDs und Historie erhalten. Regressionstests für wiederverwendete IPs, Offline-Geräte und mehrdeutige aktive Zuordnungen ergänzen.
- Noch nicht implementiert; keine DNS-Korrektur in der Karte und kein Löschen von Geräten anhand des Namens. Kartenentwicklung nach PR #59 abgeschlossen; dieser Punkt ist der nächste fachliche Einstieg.

---

# Aktueller Entwicklungsstand – 30.11.2026 (PR #58)

**Branch:** `develop` · **Letzter Feature-Merge:** [PR #58](https://github.com/arator68/fritzbox-network-insight/pull/58), Merge-Commit `b3df539a817108050d18b30963f17eeaa819b348`. Technischer PR-Head `580cf18e9e3a2df99e3d40fe3245f9773ee3059e`. Main unverändert.

## Abgeschlossen: Geräteidentität aus HA-Registry und automatische Namensaktualisierung

- Ergänzende Identität aus unabhängigen, explizit vertrauenswürdigen HA-Integrationen: zunächst Shelly; exakte MAC-Zuordnung, keine Namens-/IP-Heuristik. Eigene, gemeinsam verwaltete und generische Tracker-Einträge sind keine unabhängige Evidenz. Widersprüchliche Kernidentität verwerfen; vorhandene Protokollinformationen haben Vorrang. Feldweise Herkunft in `registry_identity_sources`.
- Hersteller, Modell, Modell-ID, Hardware- und Softwareversion in vorhandene, ausschließlich von dieser Network-Insight-Konfiguration verwaltete Geräteeinträge übernehmen; persistente Marker für Rücknahme zuvor projizierter Werte. Keine Änderungen an externen Registry-Einträgen.
- Automatische Namenssynchronisierung im Coordinator nach dem regulären Scan: bestehende Geräte per MAC identifizieren, nur eigene exklusive Registry-Einträge aktualisieren, manuelle Gerätenamen, konfigurierte Router-Modellnamen und fehlende bzw. MAC-/IP-Fallback-Namen schützen. Keine Neuanlage oder Änderung der Entity-/Unique-IDs durch die Namenssynchronisierung. Home Assistant aktualisiert den Anzeigenamen über die Device Registry. DNS-Cache (15 Minuten), Status- und Topologielogik sowie Frontend unverändert.
- Sechs zusätzliche Regressionstests zur Namenssynchronisierung: MAC-Zuordnung/idempotente Aktualisierung, Benutzername, fremde/gemeinsame Registry, fehlender Eintrag, fehlender/Fallback-Name, Routername.
- Validate PR [#1409](https://github.com/arator68/fritzbox-network-insight/actions/runs/46404888665) erfolgreich. Post-Merge-CI noch separat zu prüfen.

## HA-OS-Praxistest 30.11.2026

- Shelly Plus Plug S (SNPL-00112EU), Hardware gen2, Firmware 20261026-143006/1.7.6-g01e9e18: Herkunft der fünf Identitätsfelder aus Shelly bestätigt, obwohl die Registry-Diagnose mehrere Kandidaten meldet und generische Tracker ältere Firmware 1.7.5 liefern. Eigener Geräteeintrag zeigt die aktuelle Firmware und das Modell.
- Nach Änderung des DHCP-/DNS-Namens in Technitium und Neustart der Steckdose bestätigte Windows die korrekte Rückwärtsauflösung. Sensorattribute `name` und `dns_name` waren bereits korrekt, aber `friendly_name` noch veraltet. Nach Installation der Korrektur und HA-Neustart auch `friendly_name` korrekt.
- Zweite Namensänderung im laufenden Betrieb: Geräteüberschrift mit neuem Testnamen bestätigt; MAC und IP unverändert, verknüpfte Geräte anderer Integrationen behalten ihre Namen. WLAN-Peer Repeater-Flur und Gerätemetadaten weiterhin sichtbar. Keine separate Prüfung von manuell gesetzten Namen oder kompletter Historie in HA; Schutz durch Regressionstests bzw. unveränderte Identifikatoren im Code.
- Wiederherstellung des ursprünglichen Namens in Technitium nicht separat bestätigt.

## Offene Punkte / nächster Einstieg

- Weitere vertrauenswürdige Registry-Integrationen nur nach Prüfung eindeutiger Identitätsdaten ergänzen; keine pauschale Übernahme beliebiger Registry-Metadaten.
- Offene Aufgaben aus PR #57 und ältere PRs weiter prüfen; insbesondere sporadische FDB-Fehler, SG3428-Hardware-/Firmwaredaten, Router-Peer-Name, temporäre TR-064-Debuglogs. Neue Arbeiten auf separatem Branch von develop.
- Keine Änderung an main.

---

# Aktueller Entwicklungsstand – 30.11.2026 (PR #57)

**Branch:** `develop` · **Letzter Merge:** [PR #57](https://github.com/arator68/fritzbox-network-insight/pull/57), Merge-Commit `ba857a5fc3149dd17e34ce20cd8a3cfcc9bbd9e1`. Technischer Head `8eaa6b4bfab9819a86c0105f0d0aa24c823a83e2`. Main unverändert.

## Abgeschlossen: koordinierte Status- und Topologieaktualisierung

- Erkannte Online-/Offline-Wechsel aus der zentralen Statusermittlung veranlassen zusätzliche AVM-Mesh- und gezielte FDB/IF-MIB-Abfragen betroffener konfigurierter Switches, soweit Mindestabstände und begrenztes Wiederholungsfenster dies zulassen. Reguläre Abfrageintervalle bleiben erhalten (TR-064/Live-Port 60 s, SNMP/FDB/WLAN 300 s, Mesh/TP-Link 900 s).
- AVM-Mesh bleibt Grundlage; MAC primär; keine hartcodierten Links, keine direkte Verkabelungsbehauptung allein aus FDB. Keine Änderungen an der Karte und keine Topologieberechnung im Frontend.
- Neuere, eindeutig zugeordnete IF-MIB-Live-Messungen überlagern ältere Porttelemetrie. Bei down keine aktuelle Portgeschwindigkeit. WLAN-Geräte erhalten keine LAN-Portgeschwindigkeit. Unvollständige bzw. nicht akzeptierte FDB-Walks ersetzen keine verifizierte Beobachtung.
- Zentrale Diagnose-Zeitstempelsensoren für TR-064, Mesh, SNMP, FDB, Live-Port, ICMP, WLAN und TP-Link, DE/EN. Letzter erfolgreicher Lauf getrennt von Versuch/Abschluss/Ergebnis und Ziel; Laufzeit sowie Fehlerphase/-typ bei SNMP/FDB. Nur Laufzeitdaten, keine dauerhafte Speicherung oder Zugangsdaten. Ohne erfolgreiche Antwort bleibt der Zeitstempel unbekannt. SNMP-Erfolg wird nicht wegen späterer FDB-Verarbeitungsfehler entwertet.

## HA-OS-Praxistest 30.11.2026 (MEZ)

- Scanner ADS-4700W: Ausgangszustand online via SNMP; frische FDB-Zuordnung 07:54:41, Live-Port up 07:55:54, SG3428 Port 1/0/6, 1000 Mbit/s; presence_monitoring und transition_armed true.
- Beim Übergang in den Energiesparzustand blieb der Link up bei 10 Mbit/s (07:59:56). Keine unbegründete Offline-Ableitung allein aus der Geschwindigkeit.
- Nach vollständigem Ausschalten: 08:01:07 Live-Port down, active=false, status_source=switch_port bei weiterhin TR-064 active=true. Alte SNMP-Evidenz entwertet; FDB-Portzuordnung und Geschwindigkeit entfernt. Mesh meldete noch CONNECTED; unveränderte AVM-Rohbeobachtung. Diagnose zeigte Mesh und FDB kurz nach Live-Port-Abfrage, konsistent mit ereignisgesteuerter Aktualisierung. FDB-Anzahl 71 auf 63 (netzweit, nicht nur Scanner).
- Nach Wiedereinschalten ohne manuelle Erkennung: TR-064 active=true 08:04:10, FDB-Zuordnung 08:04:15, Live-Port up und 1000 Mbit/s 08:04:22, ICMP mit bestätigtem Nachbar-MAC ebenfalls 08:04:22. Status online via ICMP; vorherige Portverlust-Evidenz superseded=true, recovery_pending=false, Überwachung wieder aktiv und bereit. FDB-Auslöser beim Online-Wechsel nicht aus Zeitstempeln allein beweisbar; vollständiger Zustand bei erster gezeigter Online-Beobachtung bestätigt.
- Zeitweilig fehlgeschlagener automatischer FDB-Lauf vor dem erfolgreichen Test; Ursache noch nicht belegt. Erweiterte Diagnose bleibt zur Eingrenzung erhalten. Kein Anlass zur pauschalen Änderung von Timeouts oder Intervallen.
- Validate Push und PR für technischen Head erfolgreich: Runs [46368312861](https://github.com/arator68/fritzbox-network-insight/actions/runs/46368312861) und [46368321040](https://github.com/arator68/fritzbox-network-insight/actions/runs/46368321040).

- Abschließender Dokumentations-Head `7681be34aa60ae1f01151bf195ed8cbb5aafccdd`: Validate Push und PR erfolgreich (46371257484, 46371264659); Merge bestätigt. Post-Merge-CI separat prüfen.

## Offene Punkte / nächster Einstieg

- Neue Arbeiten von develop auf separatem Branch. Bei erneutem sporadischem FDB-Fehler Diagnoseattribute auswerten.
- Sehr kurze Wiederverbindung innerhalb der noch gültigen Portverlust-Evidenz nicht separat bewiesen; die getestete Wiederkehr erfolgte ca. drei Minuten nach Verlust. Rückfall bei abgelaufener oder fehlender Evidenz bleibt bewusst begrenzt und kann noch aktiven AVM-Status zeigen.
- SG3428 Hardware-/Firmwaredaten, Router-Peer-Name, temporäre TR-064-Debuglogs und ältere offene PRs weiter prüfen. Manuelle Topologieverwaltung weiterhin zurückgestellt.
- Keine Änderung an main.

---

# Aktueller Entwicklungsstand – 30.11.2026 (nach PR #56)

**Branch:** `develop` · **Letzter Merge:** [PR #56](https://github.com/arator68/fritzbox-network-insight/pull/56), Merge-Commit `467e6fcb8285a1a93425b72c60f2a05d6509c8d3`. Main unverändert.

## Abgeschlossen: schnellere Offline-Erkennung über Switch-Ports

- Live-Abfrage von ifName/ifOperStatus per SNMPv3 im regulären Hostscan; maximal acht Ports je Switch, zwei Switches je Durchlauf. Keine zusätzlichen vollständigen FDB-Walks für diese Abfrage.
- MAC-basierte Geräteauswahl für direkt kabelgebundene Endgeräte ohne alternativen Netzwerkzugang. Keine manuelle Portzuordnung. FDB ist kein Nachweis einer direkten Verkabelung; explizite Auswahl, eindeutige aktuelle Zuordnung und beobachteter up-down-Wechsel sind Voraussetzung.
- Ältere SNMP-/ICMP-Antworten werden bei Portverlust entwertet; neuere Antworten können den Status wieder auf online setzen. Port up allein ist kein Online-Nachweis. Begrenzte Wiederverbindungsprüfung, Rückfall auf bisherige Statusquellen bei fehlender oder abgelaufener Evidenz.
- Initialisierung nach Host-Enrichment korrigiert: gespeicherte Portdaten nur für diagnostische Live-Abfragen, keine Offline-Entscheidung ohne frische FDB-Zuordnung. Nicht auflösbare FDB-Zeilen blockieren nur betroffene Zuordnungen. Diagnoseattribute presence_monitoring und transition_armed.
- Praxistest 29.11.: automatische Initialisierung 19:19:56 MEZ bestätigt. Offline-Wechsel 19:27:28 im Aktivitätsverlauf; Statusattribute 19:28:38 bestätigen status_source=switch_port, active=false bei weiterhin TR-064 active=true. Alte SNMP-Antwort entwertet.
- Praxistest 30.11.: Scanner nach langer Offline-Phase automatisch online über ICMP um 06:57:16 (MAC-Prüfung erfolgreich), TR-064 online 06:58:24, SNMP-Antwort 07:00:03, frische FDB-Zuordnung 07:00:06, Live-Port up 07:00:10. Überwachung wieder aktiv und bereit. Dieser Test bestätigt Wiedererkennung nach langer Offline-Phase, nicht den gesonderten kurzfristigen Recovery-Pfad.
- Beide Validate-Läufe für Head `c3b31820cce483f1a54af0e09682b290c070d1e8` erfolgreich. Post-Merge-CI noch zu prüfen.

## Nächster Entwicklungsschritt: Aktualität der Verbindungsinformationen

- Statuswechsel aus zentraler Statusermittlung als begrenzten Anlass für AVM-Mesh-Aktualisierung und gezielte FDB-Aktualisierung betroffener Switches untersuchen. Keine Topologieberechnung in der Karte, keine hardcodierten Links, AVM als Grundlage beibehalten.
- Live-Portzustand gegenüber älteren IF-MIB-Messungen bevorzugen; bei down keine aktuelle Verbindungsgeschwindigkeit anzeigen. Historische Daten klar von Live-Daten trennen.
- Wiederkehr des Scanners: FDB-Zuordnung erst ca. 170 s nach ICMP-Online; Ausschalten: alte FDB-/Mesh- und Geschwindigkeitsinformationen bleiben vorübergehend sichtbar. Diese Verzögerungen sind Gegenstand der nächsten Phase.
- Kurzfristige Wiederverbindung während noch aktiver Portverlust-Evidenz zusätzlich praktisch prüfen.

---

# Aktueller Entwicklungsstand – 29.11.2026 (nach PR #55)

**Branch:** `develop` · **Letzter Merge:** [PR #55](https://github.com/arator68/fritzbox-network-insight/pull/55), Merge-Commit `4a471094a8dea0b86bfbcf675fccb25d70010ad5`. Main unverändert.

## Abgeschlossen: ICMP-Statusermittlung

- Optional pro Gerät (MAC) aktivierbar, standardmäßig deaktiviert; DE/EN-Optionsdialog ohne Integration-Reload.
- Gezielte lokale IPv4-Abfragen nur bei fehlender positiver AVM-/SNMP-Evidenz, maximal acht Ziele pro Hostscan, vier gleichzeitig, mindestens 60 s Abstand pro Gerät, ein Echo-Request.
- Positive ICMP-Antwort nur mit eindeutiger aktueller IP/MAC-Zuordnung und passendem vollständigem ARP-Eintrag der lokalen Schnittstelle. ARP ist keine authentifizierte Geräteidentität.
- Evidenz maximal 120 s gültig, nur im Arbeitsspeicher; keine Offline-Ableitung aus fehlender Antwort, keine Topologieänderung. Priorität SNMP, ICMP, TR-064.
- Praxistest HA OS: Brother-Scanner 18:19:25 MEZ online bei TR-064 active=false, status_source=icmp, status_confidence=observed, neighbour_mac_verified=true. Automatische Geräteerkennung 18:22:06, vollständige LAN/FDB-Portdaten 18:23:29 (SG3428 1/0/6, 1000 Mbit/s). Kein zwischenzeitlicher Offline-Wechsel im sichtbaren Aktivitätsverlauf. Aktuelle Statusquelle im abschließenden Screenshot nicht sichtbar.
- Validate Push und PR für `1a65e080d01fd1ba8576af8a99ce7e8e721d023c` erfolgreich. Post-Merge-CI noch zu prüfen.

## Nächster Schritt

Gezielte Untersuchung von IF-MIB-Portzuständen für schnellere Offline-Erkennung. Nur eindeutig zugeordnete direkte LAN-Endgeräte berücksichtigen; kein Rückschluss auf Endgeräte hinter gemeinsam genutzten Ports, nachgelagerten Switches oder WLAN. Alte FDB-Einträge und fehlende Antworten sind kein Beweis eines physischen Links. Die AVM-basierte Topologie bleibt unverändert. Weiterhin kein automatischer Offline-Status allein aufgrund eines Ping-/SNMP-Timeouts.

---

# Aktueller Entwicklungsstand – 29.11.2026 (nach PR #54)

**Branch:** `develop` · **Letzter Merge:** [PR #54](https://github.com/arator68/fritzbox-network-insight/pull/54), Merge-Commit `b8f278c6d62d0886431f9a79ee25087364e7b087`. Main unverändert.

## Abgeschlossen

- Zentrale Statusermittlung über TR-064 und aktuelle authentifizierte SNMP-Antworten. MAC-basierte Konfiguration und eindeutige aktuelle IP-Zuordnung, keine direkte MAC-Bestätigung durch SNMP.
- SNMP-Evidenz maximal 360 s gültig, nur im Arbeitsspeicher; keine Wiederherstellung nach Neustart. Bei deaktiviertem SNMP, IP-Konflikt oder IP-Wechsel wird die Evidenz verworfen. Ältere Antworten können einen späteren AVM-Offline-Wechsel nicht überdecken. Fehlende SNMP-Antwort ist kein Offline-Nachweis.
- Statusattribute `status_source`, `status_confidence`, `online_observations` mit Zeitstempeln. Der originale AVM-Status bleibt für die Topologie erhalten.
- Scanner-Praxistest: normale SNMP- und TR-064-Erkennung, Offline-Wechsel, Rückkehr der Mesh- und Portinformationen sowie Verwerfen alter SNMP-Evidenz bestätigt. Entscheidender Test: 17:50 Uhr MEZ, TR-064 meldet weiterhin offline, neue SNMP-Antwort meldet online; Statusquelle SNMP, Vertrauensstufe high. Portzuordnung bleibt getrennt und wartet auf belastbare Topologiedaten.
- Validate für PR-Head `280dd7c04e643f129d85e4711bfbd69a0bfcaff6` erfolgreich (Push und PR). Post-Merge-CI noch zu prüfen.

## Nächste Schritte

- Gezielte ICMP-Erreichbarkeitsprüfung als zusätzliche positive Statusquelle konzeptionell prüfen: MAC/IP-Zuordnung, Zeitbegrenzung, Last, Konfiguration und keine Offline-Ableitung aus Ping-Timeouts.
- Danach Auswertung tatsächlich beobachteter Switch-Portzustände getrennt evaluieren, insbesondere nachgelagerte Switches und mehrdeutige FDB-Zuordnung. Keine Änderung der AVM-basierten Topologieregeln.
- Weitere offene Aufgaben siehe vorherige Entwicklungsstände.

---

# Aktueller Entwicklungsstand – 29.11.2026 (nach PR #53)

**Branch:** `develop` · **Letzter Merge:** [PR #53](https://github.com/arator68/fritzbox-network-insight/pull/53), Merge-Commit `07b90fc3931e0b03749b244b3d1da38aa56a3ef1`. Main unverändert.

## Abgeschlossen

- SNMP-Systemfirmware und Gerätefirmware getrennt; alte übereinstimmende, nicht gekennzeichnete Werte bei erneuter Erkennung bereinigt. ENTITY-MIB-Provenienz bleibt erhalten.
- Zusätzliche Softwareversion aus unabhängiger HA-Registry mit übereinstimmendem Hersteller, Modell, Seriennummer und MAC; widersprüchliche oder gemeinsam verwaltete Quellen nicht als unabhängige Evidenz. Laserdrucker zeigt nach Praxistest korrekt 1.18; Scanner meldet Systemfirmware 3.23 separat, keine unabhängig bestätigte Gerätefirmware.
- Automatische SNMP-Identitätsaktualisierung auch ohne vollständigen FDB-Walk.
- AVM-Mesh bei zurückkehrenden Online-Geräten zusätzlich aktualisieren, Mindestabstand 60 s, Wiederholungsfenster 5 min. Regulär weiterhin 15 min. Scanner-Praxistest: nach TR-064-Onlinewechsel Port 1/0/6 und 1000 Mbit/s unmittelbar wieder vorhanden. Ursache der vorherigen Verzögerung durch Datenlage und Test gestützt; genaue Ereignisabfolge der Mesh-Abfrage nicht protokolliert.
- Validate für PR-Head `279f89243104937a802894e6bb2401d89153d345` erfolgreich (Push und PR). Post-Merge-CI noch zu prüfen.

## Nächste Schritte

- Zentrale Statusermittlung: zunächst TR-064 und aktuelle SNMP-Antwort als getrennte Quellen, MAC-bezogen, zeitlich begrenzt. Timeout nicht als Offline-Beweis. Topologie unverändert; keine zusätzlichen ICMP- oder Switch-Port-Statusabfragen in dieser Phase.
- Weitere Quellen und Offline-Erkennung später separat prüfen. Übrige offene Aufgaben siehe vorherigen Status.

---

# Aktueller Entwicklungsstand – 29.11.2026

**Branch:** `develop` · **Letzter Merge:** [PR #52](https://github.com/arator68/fritzbox-network-insight/pull/52), Merge-Commit `1bba3ece54426ee5271595f0d4136bae102654a1`. Kein Merge nach main.

## Abgeschlossen

- PR #52: Abgeleitete LAN-Port-Beobachtungen werden bei erneuter Geräteerkennung neu aufgebaut statt dupliziert. Regressionstest für wiederholte Aktualisierung und entfernte FDB-Zuordnung ergänzt. Validate (Run 46244961980) erfolgreich. HA-Praxistest nach manueller Erkennung von Drucker, Scanner und SG3428: Drucker Port 1/0/7 mit 100 Mbit/s, Scanner Port 1/0/6 mit 1000 Mbit/s weiterhin korrekt; keine Ausfälle im sichtbaren Aktivitätsprotokoll. Topologie unverändert. Post-Merge-CI noch zu prüfen.

- TP-Link Easy Smart Discovery: MAC-basierte Identifikation per Broadcast alle 15 Minuten; TL-SG1024DE in HA OS mit Modell, Hardware und Firmware bestätigt.
- SNMPv3 pro Gerät: SHA-1/DES (SG3428), SHA256/AES-128 (ADS-4700W), MD5/DES (HL-3040CN) praktisch bestätigt. Hinzufügen, Bearbeiten, Aktivieren, Deaktivieren, Entfernen und Verbindungstest; SNMP-Änderungen ohne Reload, unveränderte Konfiguration ebenfalls ohne Reload.
- Standard-MIBs ENTITY-MIB, HOST-RESOURCES-MIB und Printer-MIB ergänzt. Brother-Modell und Seriennummer aus Standard-MIBs bestätigt. ENTITY-MIB bei getesteten Geräten leer.
- HA-Geräteregistry als Diagnosequelle, keine automatische Übernahme mehrdeutiger Identitäten.
- Router-Metadaten und automatische Erkennung ergänzt.
- Dauerhafte SNMP-Ergebniszusammenfassung mit Modus und Zeitstempel; eigener Zeitstempelsensor. Laserdrucker: automatische Antwort um 09:35:58 MEZ; nach Deaktivierung und HA-Neustart unverändert wiederhergestellt. Keine Zugangsdaten im Ergebnisspeicher.
- Validate #1222 für PR-Head `f08eb3610a70b8fb4c2910b92f0946432d6f2307` erfolgreich. Merge bestätigt; Post-Merge-CI zum Zeitpunkt der Dokumentation noch nicht gemeldet.

## Nächste Schritte

1. Firmware des Netzwerkcontrollers von Gerätefirmware unterscheiden: HL-3040CN meldet sysDescr 1.08, tatsächliche Druckerfirmware laut Brother-Integration/BRAdmin 1.18.
2. HA-Registry: feldweise sichere Identitätsauflösung, eigene und generische Tracker-Daten nicht als unabhängige Evidenz behandeln.
3. SG3428: verfügbare Hardware-/Firmwaredaten prüfen; Router-Peer-Namen korrekt darstellen, keine erfundenen Portwerte.
4. Temporäre TR-064-Debuglogs entfernen. Drucker-IP-Problem war veralteter FRITZ!Box-TR-064-Eintrag; durch Löschen und erneutes Anmelden behoben, keine Codekorrektur nötig.
5. Weitere Regressionstests und offene ältere PRs gemäß vorherigem Status prüfen. Manuelle Topologieverwaltung bleibt vorerst unverändert.

Neue Codearbeiten auf separatem Branch von develop. AVM-Mesh bleibt Grundlage, MAC primär, SNMP/LLDP nur bei belastbarer Evidenz, Karte reine Darstellung.

---

# Aktueller Entwicklungsstand – 28.11.2026

**Branch:** `develop` · **Letzter Merge:** [PR #50](https://github.com/arator68/fritzbox-network-insight/pull/50), Merge-Commit `f117692972586846ef61f4b47c46ce60da3a6c6a`. `main` bleibt unverändert. Die folgenden älteren Statusabschnitte sind Historie.

## Abgeschlossener Entwicklungsabschnitt

- AVM-LAN-Peer-Auswahl und zentrale Topologieauflösung überarbeitet; nicht zugehörige FDB-Telemetrie darf keine falsche Elternverbindung begründen. AVM-Mesh bleibt Grundlage; SNMP/LLDP korrigieren nur bei belastbarem Nachweis. Keine hartcodierten Verbindungen; MAC als primäre Identität. Nicht auslesbare nachgelagerte Switches werden nicht als zusätzliche Topologieknoten geraten.
- Netzwerkkarte bleibt reine Darstellung der Integrationsdaten. Dialog und deutsche/englische Frontend-Übersetzungen wiederhergestellt; Frontend-Asset-Tests ergänzt.
- Dynamisches Komponentenraster: Mindestbreite bleibt beim Auf-/Zuklappen stabil (Commit `167c1f59`). Nutzer bestätigte Desktop mit fünf Spalten sowie simuliertes Tablet 1280 × 800 bei eingeklappter Seitenleiste.
- WLAN-Signalbalken in Gerätekacheln (Commit `855328d`), aus vorhandenen WLAN-Messwerten; keine Anzeige erfundener Messwerte oder LAN-Portgeschwindigkeiten für WLAN-Geräte. Darstellung auf Desktop und simuliertem Tablet geprüft; lange Namen können abgeschnitten werden.
- GitHub-CI: Workflow **Validate** für abschließenden PR-Head `855328d0490dd3f11aa85132c2019c501e4e1bc6` erfolgreich. Merge nach develop am 28.11.2026 bestätigt.

## Nächster Entwicklungsabschnitt: TP-Link Easy Smart Discovery

- Separater Linux-Praxistest am TL-SG1024DE Hardware 7.0 erfolgreich, ohne Anmeldung, SNMP oder LLDP. Discovery per UDP-Broadcast an Port 29808, Antwort auf Port 29809. Modell, MAC, IP, Hardware und Firmware wurden tatsächlich geliefert.
- Das externe Testprogramm scheiterte zunächst an unbekannten TLV-Feldern 14–16; nach temporärer Erweiterung des Decoders war die Antwort vollständig lesbar. Bedeutung dieser Felder bleibt offen; für die Identifikation nicht erforderlich.
- Geplant: eigenständiges Discovery-Modul, zentrale Broadcast-Abfrage ohne fest hinterlegte Zielgeräte, Zuordnung vorhandener Geräte ausschließlich über MAC, Ergänzung der Geräteklassifizierung mit Quellenkennzeichnung. Unbekannte TLV-Felder sicher überspringen; keine Konfigurationsänderung am Switch, keine Änderung der Topologie oder Berechnungen in der Karte.
- Noch nicht implementiert: Integration in Home Assistant, Schnittstellenauswahl, Timeout-/Fehlerbehandlung, Intervall (15 Minuten vorgeschlagen), Tests für gültige/ungültige Antworten und unbekannte Felder sowie HA-OS-Praxistest. Weitere Modelle noch nicht praktisch bestätigt.
- Neue Arbeiten von `develop` in einem separaten Feature-Branch beginnen.

## Bereinigung älterer Pull Requests – 28.11.2026

- PR #45 (Router-Modellname) und #30 (DE/EN-Übersetzungen) nach Quellcodevergleich ohne Merge geschlossen; die hinzugefügten Funktionen sind bereits in develop enthalten.
- PR #49 (Kartendialog) bleibt für die spätere Kartenentwicklung offen; Dialog und Frontend-Übersetzungsdateien sind identisch, Kartenanbindung noch zu prüfen.
- PR #47 (LLDP/FDB-Refresh) bleibt offen; funktionale Abdeckung der damaligen Korrekturen und Regressionstests noch zu prüfen.
- PR #44 (manuelle Topologieverwaltung entfernen) bleibt zurückgestellt; manuelle Speicherung und Verwaltungsfunktionen sind noch vorhanden. Keine Änderung am derzeit funktionierenden Topologiestand.
- PR #37 (wlan_summary) bleibt offen; zusätzliche Zusammenfassung bei späterer Kartenentwicklung gegenüber wlan_details bewerten.
- Keine alten Branches pauschal mergen. Priorität: TP-Link Easy Smart Discovery auf Basis des aktuellen develop; danach weitere Geräteklassifizierung und Kartenentwicklung.

---

# Aktueller Entwicklungsstand – 15.11.2026

**Arbeitsbranch:** `feature/network-map-card-0729` · **PR:** [#48](https://github.com/arator68/fritzbox-network-insight/pull/48) gegen `develop`, derzeit **Draft und noch nicht gemergt**. `main` bleibt unverändert. Diese Momentaufnahme ersetzt die ältere Statusüberschrift vom 11.11.2026; die folgenden Abschnitte bleiben als Historie erhalten.

## Aktuelle Arbeit: Network Center und Gerätesensoren

- Eigenständige Lovelace-Karte `fritz-network-insight-map-card.js` mit Network-Center-Übersicht, Suche nach Name/IP/MAC, Filtern, aufklappbaren Komponenten, separaten Offline-Geräten und grafischer Kartenansicht. Daten über den vorhandenen Dienst `fritzbox_network_insight.topology_view`; keine neue physische Topologiebehauptung durch die Karte.
- HA-Screenshot vom 15.11.: 72 Geräte, 68 online, 4 offline, 65 Verbindungen; Komponentenraster mit fünf Kacheln. Zähler „Repeater: 3“ bei zwei sichtbaren Repeater-Kacheln ist noch zu untersuchen.
- Gegen periodisches Flackern wird die Oberfläche bei identischer Serviceantwort nicht mehr komplett neu aufgebaut (Commit `eb0376e`). **Wirkung im HA-Betrieb noch nicht bestätigt.**
- Gerätesensor `Verbindungstyp` zeigt `LAN`/`WLAN` statt `lan`/`wlan`.
- `Geräterolle` wurde für LAN-Geräte ergänzt; WLAN-Rolle wird aus der vorhandenen `device_type`-Klassifizierung abgeleitet, statt pauschal „Endgerät“ zu melden. Erwartung: Desktop-PC = Endgerät/LAN, Alexa = Endgerät/WLAN, Repeater-Flur = Repeater/WLAN, **sofern `device_type` tatsächlich `repeater` enthält**. Letzte Änderung noch nicht in HA verifiziert. Die Rollenanzeige ist ein Fallback auf „Endgerät“ bei unbekanntem `device_type` und sollte vor einer Freigabe auf irreführende Klassifizierung geprüft werden.
- Keine Änderungen an der eigentlichen Topologieberechnung durch die letzten Sensor-Anpassungen.

## Offene Prüfungen vor Merge

1. GitHub-Actions/CI des aktuellen PR-Heads prüfen; der PR umfasst 40 Commits und 11 Dateien, darunter auch Backend-Code, und ist noch Draft.
1. In Home Assistant prüfen: LAN-Geräterolle, Repeater-Geräterolle, korrekte WLAN-Rolle, Stabilität der Karte bei Refresh und Verhalten bei Datenänderungen.
2. PR-Diff und Regressionsrisiken prüfen; erst anschließend PR #48 nach `develop` mergen. **Kein Merge nach `main`.**
3. Nach Merge diese Statusdatei auf `develop` mit dem tatsächlichen Merge-Commit und den bestätigten Testergebnissen aktualisieren.

## Separat vorgemerkt: Standard-SNMP

- Brother ADS-4700W (192.168.178.71) antwortet auf SNMPv2c (`sysDescr`: Brother NC-10h, Firmware 3.23); IF-MIB meldet `eth0` aktiv, `wlan0`/`wlan1` inaktiv sowie Ethernet-MAC `C8:A3:62:B8:49:E2`.
- LLDP-Remote-MIB unter `1.0.8802.1.1.2.1.4` nicht verfügbar. Daraus folgt **keine** gesicherte direkte Portzuordnung.
- SG3428-Abfrage mit SNMPv2c/`public` ergab Timeout; Switch unterstützt SNMPv3. Später mit vorhandener SNMPv3-Konfiguration prüfen, ohne Hersteller-Sonderlogik zu ergänzen.

---

# Aktueller Entwicklungsstand – 11.11.2026

**Branch:** `develop` · **Letzter Merge:** PR #39 (WLAN Connection Metadata und Repeater-Rohdatendiagnose), Squash-Commit `cecb8a35b17569f62abca257305970442400751b`. **Status:** Entwicklungsstand, kein Release auf `main`.

> Die nachfolgenden älteren Abschnitte sind historische Arbeitsnotizen. Insbesondere die dort genannten offenen PRs und der Stand vom 09.11.2026 sind nicht mehr als aktuelle Statusmeldung zu verstehen.

## Aktuell integriert und bestätigt

- MAC-Adresse als primäre Geräteidentität; vorhandene Statussensoren, Hersteller-/OUI-Informationen, DNS-Namen, Geräteklassifizierung und LAN/WLAN-Schnittstelleninformationen.
- SNMP-/LLDP-/FDB-Grundlagen für Switch-Portbeobachtungen. FDB belegt nur Erreichbarkeit über einen Port, **keine direkte Kabelverbindung**. LLDP-Beobachtungen und gespeicherte Topologiedaten sind ebenfalls nicht automatisch Live-Nachweise.
- WLAN-Metriken und AVM-Mesh-Verbindungsinformationen; getrennte Quellen statt erfundener RX-/TX-Werte.
- Repeater-WLAN-Rohdaten: automatische TR-064-Abfrage der konfigurierten Repeater, letzter erfolgreicher Snapshot **nur im Arbeitsspeicher**, **keine Historie, kein .storage**; erneute Erfassung nach HA-Neustart.
- Antwortbasierte Home-Assistant-Aktion `fritzbox_network_insight.repeater_client_raw_diagnostics` für die vollständigen bereits erfassten Felder **eines** Clients nach MAC-Adresse.
- Praxistest 11.11.2026: Repeater-Küche meldete drei WLANConfiguration-Dienste, fünf Clients und drei XML-Listen; Kamera-Tor (`4C:6B:B8:9E:7D:51`) lieferte `X_AVM-DE_Speed=260`, Signalstärke 59, Kanal 104, Kanalbreite 80 MHz. **Kein separates SpeedRX-Feld** in den erfassten Antworten; daraus keine zweite Übertragungsrichtung ableiten.
- GitHub Actions für den letzten WLAN-Branch-Head vor dem Merge: `success`. Der Merge nach `develop` wurde von GitHub bestätigt; ein neuer HA-Praxistest **des gemergten develop-Standes** ist damit noch nicht belegt.

## Offene Entwicklung

- **PR #40:** [Device Connection Details](https://github.com/arator68/fritzbox-network-insight/pull/40), Draft, Branch `feature/device-connection-details`, Basis `develop` zum Zeitpunkt der Branch-Erstellung. Ergänzt `connection_details` an bestehenden Statussensoren: LAN/WLAN-Typ, nachgewiesener LLDP-Nachbar, Port und separat FDB-Erreichbarkeit. Keine neuen Entitäten. CI des ursprünglichen PR-Heads war erfolgreich; **Praxistest in Home Assistant ausstehend**. Vor Merge nach dem WLAN-Merge auf Basisstand/Konflikte prüfen.
- Danach allgemeine Geräteinformationen vervollständigen (Hersteller, Modell, Verbindungspartner), dann eigenes Feature für **LAN-Messwerte** (ausgehandelte Portgeschwindigkeit, RX-/TX-Zähler, Durchsatz, Fehler, Duplex soweit verfügbar). Switch-Portwerte nicht unbewiesen einzelnen Endgeräten zuschreiben.
- **Keine Freigabe nach `main`** und kein Release ohne gesonderte Prüfung.

## Arbeitsweise

- Features getrennt in `feature/*`, PRs gegen `develop`; `main` bleibt Release-Zweig.
- Bestehende Entity-IDs und Anzeigenamen nicht ohne ausdrücklich gewünschte Migration ändern.
- Änderungen bevorzugt vollständig und reproduzierbar, keine manuellen Änderungen an Home Assistants `.storage`.
- WLAN-TX/RX-Untersuchung vorerst beendet; jetzt Fokus auf allgemeine Geräteattribute und anschließend LAN-Messwerte.

---

# Historische Entwicklungsnotizen – FRITZ!Box Network Insight

**Stand:** 2026-11-09 (fortlaufend aktualisiert; ältere Abschnitte als historische Momentaufnahme erhalten)  
**Status:** Laufende Entwicklung; PR #38 nach `develop` übernommen, keine Freigabe für `main` oder ein Release  
**Verbindliche Anforderungen:** [SPECIFICATION.md](SPECIFICATION.md)  
**Repository:** https://github.com/arator68/fritzbox-network-insight  
**Aktueller Stand:** `develop`; WLAN-Metriksensoren aus PR #38 gemergt (09.11.2026). Frühere Branch-Angaben in den Abschnitten unten sind historische Zwischenstände.  
**Historischer Pull Request:** [#32 – Add automatic AVM Mesh observations to Network Insight](https://github.com/arator68/fritzbox-network-insight/pull/32) → `develop` (Status in Abschnitt 1 ist historisch und nicht der aktuelle Arbeitsauftrag)

> **Zweck:** Diese Datei dokumentiert den tatsächlichen Arbeitsstand und die nächsten Schritte für die Fortsetzung in einem neuen Chat. Sie ergänzt die Spezifikation, ersetzt sie nicht. Angaben aus dem früheren Chat sind als solche gekennzeichnet; sie sind nicht automatisch durch CI oder Quellcode verifiziert.

## 1. Zuletzt bestätigter Stand

- PR #32 ist ein **offener Draft-PR** auf `develop` (GitHub-Prüfung vom 08.11.2026; zuletzt bekannter Head: `cc758affff79c89b67017813729d85b52013577b`).
- Der PR umfasst die AVM-Mesh-Erfassung sowie weitere Arbeiten an Topologie, FDB-Portgruppen, Geräteverbindungen, Port-Historie, manuellen Verbindungen, Sensoren und Tests.
- **Rückmeldung aus dem vorherigen Chat:** Tests waren grün; der Entwicklungsstand wurde in Home Assistant installiert und Home Assistant neu gestartet. Die konkreten Testergebnisse und der installierte Commit sollten bei Bedarf erneut mit CI/Installation abgeglichen werden.
- **Nicht bestätigt:** Dass die automatisch erzeugte Topologie die unten beschriebene reale Verkabelung bereits korrekt als Netzwerkzweig darstellt. **PR #32 nicht allein aufgrund grüner Tests mergen.**
- Die PR-Beschreibung enthält noch den älteren Hinweis „Not yet tested on actual FRITZ!Box“; dieser Text ist gegenüber den späteren Nutzertests nicht mehr aktuell und sollte vor dem Merge überprüft werden.

## 2. Reale Netzwerktopologie – bestätigte Testkonstellation

Vom Nutzer bestätigte physische Verkabelung:

```text
FRITZ!Box 7590 AX
    |
TP-Link Omada TL-SG3428 (verwaltbar, LLDP/FDB)
    | Port 2
TL-SG1024DE
    |
Server-3
```

**Gerätekennungen:**

| Gerät | MAC-Adresse | Hinweis |
| --- | --- | --- |
| TL-SG3428 | `D4:D6:DF:0E:1B:54` | FDB-Datenquelle |
| TL-SG1024DE | `EC:75:0C:C2:68:F7` | Laut Nutzer hinter SG3428-Port 2 |
| Server-3 | `2C:CF:67:EF:3B:60` | Laut Nutzer hinter TL-SG1024DE |

**Tatsächlich beobachtete FDB-Daten (HA-Sensor „FDB-Portzuordnung“):**

- `observation_count: 61`, `source_count: 1`
- `evidence: last_manual_fdb_observation`
- `connection: reachable_via_port`
- Quelle `D4:D6:DF:0E:1B:54`, Port `gigabitEthernet 1/0/2`: **zwei MAC-Adressen**, `2C:CF:67:EF:3B:60` und `EC:75:0C:C2:68:F7`.
- Weitere Portgruppen: Port 1 mit 28 MAC-Adressen, Port 8 mit 27 MAC-Adressen sowie einzelne MAC-Adressen an Ports 3, 7, 10 und 13.
- **Interpretation:** Beide MAC-Adressen sind laut gespeicherter FDB-Messung über SG3428-Port 2 erreichbar. **FDB allein beweist keine direkte Kabelverbindung** zwischen den Geräten; die konkrete Verkabelung wurde zusätzlich vom Nutzer bestätigt.
- Weil die Evidenz `last_manual_fdb_observation` lautet, ist dies eine **gespeicherte manuelle Beobachtung**, kein Nachweis einer laufend aktualisierten Live-Messung.

**Abweichende AVM-Mesh-Darstellung:**

- Die FRITZ!Box meldete TL-SG1024DE und Server-3 als direkt über `fritz.box` / `LAN:1` angebunden (Quelle `fritzbox_node_links`).
- Diese Mesh-Angabe beschreibt hier keinen verlässlich belegten physischen Direktanschluss und darf die FDB-/LLDP-Erkenntnisse nicht überschreiben.

## 3. Implementierte Grundlagen im Branch (Quellcodeprüfung aus dem bisherigen Arbeitsverlauf)

- `topology/internal_graph.py`: unterscheidet bestätigte physische Verbindungen (z. B. LLDP/manuell) von AVM-Mesh-Beobachtungen und FDB-Erreichbarkeit; verarbeitet u. a. `fdb_port_groups`, `lan_port_memberships`, `downstream_switch_candidates`, `downstream_branches` und `graph_branches`.
- `topology/device_connections.py`: führt Geräte-Verbindungsinformationen mit Typen wie `reachable_via_port`, `confirmed_lan` und `wlan` zusammen.
- `topology/combined.py`: kombinierte Topologiedaten.
- `sensor.py`: stellt unter anderem LLDP-Topologie, FDB-Portzuordnung und Netzwerktopologie bereit.
- Deutsche Sensor-Anzeigenamen aus `translations/de.json`: **LLDP-Topologie**, **FDB-Portzuordnung**, **Netzwerktopologie**.
- In Home Assistant wurde der Sensor `sensor.fritz_box_192_168_178_1_lldp_topologie` genannt. Die FDB-Portzuordnung wurde vom Nutzer mit den oben dokumentierten Attributen gefunden.
- Die Quellcode-Grundlage für nachgelagerte Zweige **existiert bereits**. Nicht ohne Befund erneut dieselbe Funktion implementieren.

## 4. Offener Punkt / nächste konkrete Aufgabe

**Ziel:** Herausfinden, warum die vorhandene automatische Topologielogik die bestätigte Testverkabelung noch nicht wie erwartet abbildet.

**Vorgehen:**

1. **Zuerst den aktuellen Branch/PR-Code lesen**, insbesondere `topology/internal_graph.py`, `topology/device_connections.py`, `topology/combined.py`, `coordinator.py` und relevante Tests. Nicht von einem fehlenden Feature ausgehen, das bereits implementiert wurde.
1. Den **tatsächlichen kombinierten Topologie-Output** für SG3428-Port 2, TL-SG1024DE und Server-3 untersuchen: Sind Portgruppe, Switch-Kandidat, Branch und Evidenz bereits vorhanden, gehen sie bei der Zusammenführung verloren oder fehlt nur die Anzeige?
2. **Gezielten Regressionstest** mit den bekannten MAC-Adressen und Port-2-FDB-Beobachtungen erstellen bzw. bestehende Tests prüfen. AVM-Mesh-`LAN:1` darf daraus keine falsche direkte physische Verbindung erzeugen.
3. Nur die **konkret nachgewiesene Lücke** ändern. Keine neue Erkennung auf Verdacht, keine unbelegten Kabelverbindungen und keine ungefragten Umbauten.
4. Gezielte Tests und vollständigen Diff prüfen, Ergebnis in Home Assistant validieren, dann erst über PR-Freigabe entscheiden.

**Noch zu verifizieren:** Ob die Daten schon korrekt im Backend ausgegeben werden und nur die Darstellung fehlt; ob die FDB-Messung im aktuellen Lauf frisch ist; ob der installierte Home-Assistant-Code exakt dem PR-Head entspricht.

## 5. Vereinbarte Arbeitsweise

- **MAC-Adresse** ist die stabile Geräteidentität; IP und Name können wechseln.
- **Keine FDB- oder AVM-Mesh-Erreichbarkeit als belegte physische Direktverbindung ausgeben.** Herkunft, Zeitbezug und Evidenz erhalten.
- Keine Wiederholung bereits abgeschlossener Diagnosen ohne neuen konkreten Anlass.
- Vor Änderungen **aktuellen GitHub-Stand und bestehende Tests prüfen**; keine Änderungen allein auf Vermutungen.
- Änderungen bleiben im passenden Feature-Branch; `main` und `develop` nicht ohne Freigabe verändern.
- Bei manueller Codeübergabe **vollständige, ersetzbare Dateien** liefern.
- Diese Statusdatei nach **jedem abgeschlossenen Arbeitsschritt** aktualisieren; bestätigte Ergebnisse und offene Hypothesen getrennt führen.

## 6. Einstieg für den nächsten Chat

> Setze **FRITZ!Box Network Insight** fort. Lies zuerst `docs/SPECIFICATION.md` und `docs/DEVELOPMENT_STATUS.md`, danach den aktuellen Stand von **PR #32**. Beginne bei Abschnitt 4 dieser Statusdatei. Wiederhole keine bereits bestätigten Verkabelungs- oder FDB-Tests, sofern kein neuer konkreter Grund besteht.

---
*Erstfassung nachträglich aus dem bisherigen Chat und dem GitHub-Stand vom 08.11.2026 erstellt. Sie ist eine Übergabe, kein Testprotokoll und keine Merge-Freigabe.*

## 7. 2026-11-09 – Karten-Datenmodell (implementiert, HA-Test ausstehend)

- Nutzer-Diagnose `topology_diagnostics` bestätigt eine manuell bestätigte SG3428-Port-2-Verbindung zum TL-SG1024DE (`consistent_with_fdb`) und einen FDB-basierten Zweig mit Server-3. Die tatsächliche Server-3-Direktverbindung bleibt nicht per FDB bewiesen.
- `topology/view_model.py` ergänzt: MAC-basierte, einmalige Knoten; bestätigte LAN-Kanten aus LLDP/manueller Bestätigung; WLAN-Kanten aus AVM Mesh; separate Mesh-LAN-Beobachtungen und FDB-Zweigzugehörigkeit. Ein Repeater ohne aufgelösten Uplink bleibt als Knoten sichtbar, ohne erfundene Kante.
- Neue read-only Aktion `fritzbox_network_insight.topology_view` liefert das Karten-Datenmodell. Bei mehreren konfigurierten FRITZ!Boxen ist `entry_id` erforderlich. Die Aktion ist in `services.yaml` dokumentiert.
- `tests/test_topology_view.py` enthält gezielte Regressionstests für unbekannte Repeater-Uplinks, bestätigte Switch-Kanten und FDB-Zweigmitgliedschaft.
- **Noch nicht abgeschlossen:** CI-Prüfung, Ausführung in Home Assistant und grafische Lovelace-Karte. Diese Änderung liefert zunächst die geprüfbare Backend-Schnittstelle, **noch keine fertige grafische HA-Karte**. PR #32 bleibt Draft und darf nicht allein aufgrund dieser Änderungen gemergt werden.

## 8. 2026-11-09 – Gezielte Mesh-Geräteklassifizierung

- Ursache: Die zentrale konservative Klassifizierung setzt ohne manuelle/protokollbasierte Erkennung `device_type: null`; das kombinierte Topologiemodell nutzte die bereits bekannte AVM-Mesh-Rolle bisher nicht als Fallback.
- `topology/combined.py`: Nur wenn noch kein `device_type` vorliegt, wird `mesh_role: master` zu `router` und `mesh_role: slave` zu `access_point`. Die Rolle `slave` unterscheidet eine zweite FRITZ!Box nicht zuverlässig von einem Repeater; daher keine unbelegte spezielle Repeater-Kategorie. Bereits vorhandene manuelle/SNMP-Klassifizierungen haben Vorrang. Quelle `avm_mesh_role` und Konfidenz `detected` werden ergänzt.
- Bestehende Klassifizierungsquelle und Konfidenz werden aus den Hostdaten übernommen; `topology/view_model.py` gibt diese Metadaten weiter.
- `tests/test_mesh_device_type.py` ergänzt drei Regressionstests (Mesh-Rollen, Vorrang bestehender Klassifizierung, Ausgabe in der Topologieansicht).
- **Offen:** GitHub-CI und anschließender Home-Assistant-Test der neuen `topology_view`-Ausgabe. Keine Änderung an Netzwerkkarte oder Verkabelungserkennung. PR #32 bleibt Draft.

## 9. 2026-11-09 – LAN-Gerätedetails abgeschlossen, WLAN-Gerätedetails in Entwicklung

### LAN-Gerätedetails (in `develop`)

- PR [#34 – LAN-Gerätedetails](https://github.com/arator68/fritzbox-network-insight/pull/34) wurde nach grünen Prüfungen nach `develop` übernommen.
- `lan_device_details.py` reichert MAC-bezogene Geräteinformationen mit IF-MIB-/FDB-Beobachtungen an; der vorhandene Statussensor zeigt `lan_switch_ports` **nur für explizit als Ethernet identifizierte Geräte**.
- `connection: reachable_via_port` ist eine FDB-Erreichbarkeitsaussage, **kein Nachweis eines direkten Kabels**. Geschwindigkeit und Betriebsstatus beziehen sich auf den gemeldeten Switch-Port.
- In Home Assistant wurde der Desktop-PC an `gigabitEthernet 1/0/13` mit 1000 Mbit/s geprüft; ein WLAN-Luftreiniger zeigte korrekt kein `lan_switch_ports`-Attribut.

### WLAN-Gerätedetails (aktueller Feature-Branch)

- Arbeitsbranch: `feature/wlan-device-details` von `develop`; **noch nicht nach `develop` gemergt**.
- Diagnose `fritzbox_network_insight.device_details_diagnostics` vom 09.11.2026: 72 Geräte; WLAN-Daten aus AVM Mesh und teilweise TR-064 vorhanden. Unterschiede zwischen Quellen sind real: z. B. Dreame-Saugroboter mit Mesh-Kanal 1 und TR-064-Kanal 11. RX-Raten können ausdrücklich 0 sein.
- Neue Datei `custom_components/fritzbox_network_insight/wlan_device_attributes.py` bereitet ausschließlich vorhandene WLAN-Beobachtungen für das Attribut `wlan_details` auf, einschließlich `field`, `value`, `source` und `observed_at`. Mesh-WLAN-Peer-MAC wird als gemeldete Beobachtung, nicht als bestätigte physische Verbindung ausgegeben.
- `sensor.py` ergänzt `wlan_details` am bestehenden Statussensor nur bei ausdrücklich als WLAN klassifizierten Hosts. Keine neuen Entitäten, keine Entity-ID- oder Anzeigenamenänderungen; bestehende LAN-Attribute bleiben erhalten.
- `tests/test_wlan_device_attributes.py` enthält Regressionstests für abweichende Quellen/Kanäle, Nullwerte, rohe Signalwerte, LAN-Abgrenzung und fehlende Messungen.
- **CI:** Nutzer meldete „test ok“; damit sind die GitHub-Prüfungen laut Nutzer grün. **Home-Assistant-Praxistest steht aus**; die Änderungen wurden noch nicht als installiert bestätigt.

### Vereinbarter Entwicklungs- und Testablauf

- Python-Änderungen an Custom Integrations benötigen für einen verlässlichen Test üblicherweise einen Home-Assistant-Neustart. Deshalb **Änderungen und GitHub-Tests bündeln**, statt nach jedem Commit neu zu starten.
- Erst nach Abschluss eines sinnvollen Entwicklungsabschnitts einmal auf der produktiven HA-Instanz installieren und prüfen; bis dahin produktives HA unangetastet lassen.
- `docs/DEVELOPMENT_STATUS.md` nach abgeschlossenen Schritten und wesentlichen Statuswechseln fortschreiben, dabei CI, HA-Praxistest und Merge-Status klar trennen.

### Nächster Schritt

1. WLAN-Attributmodell und Tests im Feature-Branch abschließend prüfen, insbesondere die Größe der HA-Statusattribute und die korrekte Quellzuordnung bei mehreren Mesh-Beobachtungen.
1. Weitere kleine Verbesserungen nach Möglichkeit vor dem nächsten gemeinsamen HA-Praxistest bündeln.
2. Nach einem einzigen HA-Neustart die WLAN-Statusattribute an einem konkreten Gerät (z. B. `sensor.fritzbox_network_insight_004b12694d2c_status`) prüfen.
3. Erst danach über PR/Merge nach `develop` entscheiden.

**Hinweis:** Abschnitte 1–8 dokumentieren frühere Zwischenstände und sind nicht als aktuelle PR-/CI-Aussagen zu lesen. Insbesondere die damaligen Aussagen zu PR #32 sind historische Momentaufnahmen.

## 10. 2026-11-09 – WLAN-Gerätedetails in Home Assistant praktisch bestätigt

- Nutzer hat Home Assistant nach Installation der aktuellen WLAN-Änderungen neu gestartet und die Statusattribute des WLAN-Luftreinigers im Arbeitszimmer übermittelt: `sensor.fritzbox_network_insight_004b12694d2c_status`, MAC `00:4B:12:69:4D:2C`, `interface_type: 802.11`.
- **Praxistest erfolgreich:** `wlan_details` ist vorhanden; RX 0 Mbit/s, TX 71 Mbit/s, RX/TX-Maximum je 150 Mbit/s, Mesh-Kanal 1. Die Messwerte sind mit `source: avm_mesh_radio` und `observed_at: 2026-11-09T11:39:05.474961+00:00` versehen.
- Rohe Signal-/RCPI-Felder bleiben unverändert: `wifi_mesh_signal_rx_raw: -31`, `mesh_rx_rcpi_raw: -31`, `mesh_tx_rcpi_raw: 255`. Diese Werte **nicht** ungeprüft als dBm oder Prozent interpretieren.
- `mesh_reported_wlan_peer_mac: E0:28:6D:C0:51:38` wird mit `source: avm_mesh` ausgegeben; dessen `observed_at` ist aktuell `null`. **Offener Qualitätsaspekt:** Zeitstempel dieser Peer-Beobachtung prüfen und nur bei belegter Quelle ergänzen.
- In der übermittelten Attributliste ist kein `lan_switch_ports` vorhanden; die LAN-/WLAN-Abgrenzung ist für dieses Gerät korrekt.
- **Keine weitere HA-Neustartschleife nötig** für diese Prüfung. Nächste Schritte: Qualitätsaspekt mit dem Peer-Zeitstempel bei Bedarf im Code prüfen, Änderung bündeln und den Feature-Branch für einen PR nach `develop` vorbereiten. Merge noch nicht bestätigt.

## 11. 2026-11-09 – Abgleich mit FRITZ!Box-Weboberfläche (Luftreiniger Arbeitszimmer)

- Nutzer lieferte Screenshots der AVM-Oberfläche: WLAN-Pfad `fritz.box → SG3428 → Fritz7560.koch.local → Luftreiniger`, letzter Abschnitt WLAN mit **2,4 GHz**, Anzeige **72 Mbit/s**.
- WLAN-Detailansicht der FRITZ!Box: Frequenzband 2,4 GHz; Standard Wi-Fi 4; WDS nein; aktuelle Datenrate **↓72 / ↑14 Mbit/s**; maximal **↓150 / ↑150 Mbit/s**; Kanalbandbreite 20 MHz; 1× Sende-/1× Empfangs-Stream; Signalstärke **−31 dBm**; STBC.
- HA-Sensor zum Vergleich: `wifi_rate_rx_mbps=0`, `wifi_rate_tx_mbps=71`, Maximalwerte 150/150, `mesh_wifi_channel=1`, `wifi_mesh_signal_rx_raw=-31`. **Maximalwerte stimmen überein, aktuelle Raten nicht**. Die Ursachen sind ungeklärt (z. B. Messzeitpunkt, Semantik/Richtung der Felder); Werte nicht auf Verdacht vertauschen.
- `-31` stimmt numerisch mit dem in AVM angezeigten `−31 dBm` überein; die allgemeine Einheit/Interpretation des Rohfelds ist im Code noch nicht verifiziert. Keine globale dBm-Umbenennung allein aufgrund eines Beispiels.
- Frequenzband, Standard, Kanalbandbreite, Streams, WDS und STBC erscheinen im bisher gezeigten `wlan_details`-Attribut nicht. Vor Ergänzung prüfen, ob die TR-064-/Mesh-Rohdaten diese Angaben zuverlässig liefern.
- **Nächster technischer Prüfschritt:** Quelle und Bedeutung der WLAN-Raten und Signal-/Bandbreitenfelder im bestehenden AVM-Parser nachvollziehen, gezielte Tests erstellen; produktive HA-Installation erst nach gebündelten Änderungen erneut aktualisieren.

## 12. 2026-11-09 – Quellcodeprüfung der WLAN-Raten und Funkmetadaten

- `mesh_wlan_details.py` liest `cur_data_rate_rx` und `cur_data_rate_tx` aus dem Mesh-Link und rechnet jeweils durch 1000 in `wifi_rate_rx_mbps` und `wifi_rate_tx_mbps` um. **Im Parser findet keine RX-/TX-Vertauschung statt.** Ob diese Rohfeld-Richtung mit den Pfeilen in der FRITZ!Box-Weboberfläche übereinstimmt, ist damit noch nicht bewiesen.
- Die AVM-Oberfläche zeigte 72/14 Mbit/s, die zeitlich getrennte Mesh-Beobachtung 0/71 Mbit/s. Eine Ursache ist **nicht belegt**; keine Korrektur der Live-Werte auf Verdacht.
- `mesh_wlan_details.py` sammelt bereits selektive rohe Funkmetadaten aus Link/Interface/Kanal (z. B. `wifi_standard`, `stream_count`, `channel_width`) unter `mesh_wlan_*_radio_fields`, **falls** die AVM-Mesh-Payload sie enthält. Diese Dictionaries werden bislang nicht als einzelne `wlan_details`-Felder veröffentlicht; beim Luftreiniger sind solche Werte in den vorgelegten HA-Attributen nicht nachgewiesen.
- `wlan_details.py` liest die TR-064 WLAN-Geräteliste aus den WLANConfiguration-Instanzen und unterstützt explizite Band-/Kanalbreitenfelder, aber nicht die zusätzlichen AVM-Weboberflächenwerte wie WDS/STBC. Instanznummern dürfen nicht als Funkband interpretiert werden.
- Neuer gezielter Regressionstest in `tests/test_mesh_wlan_details.py`: prüft getrennte RX-/TX-Werte, 0 als gültige Rate, 150/150-Maximum, rohe Signalwerte und das selektive Extrahieren vorhandener Funkmetadaten ohne erfundene dBm-Werte. Commit `4636a25`; **CI-Ausführung dieses neuen Commits noch nicht bestätigt**.
- Weiteres Vorgehen: CI abwarten; vor einer Erweiterung der sichtbaren Attribute prüfen, ob ein reales Mesh-Payload des Geräts diese Funkmetadaten tatsächlich enthält. Keine zusätzliche HA-Installation allein für die Quellcodeprüfung.

## 13. 2026-11-09 – Rückmeldung zu GitHub-Tests

- Nutzer bestätigt nach dem zusätzlichen Regressionstest und der Dokumentationsaktualisierung: **„tests ok“**. Die GitHub-Tests des aktuellen Feature-Branches sind damit laut Nutzerrückmeldung erfolgreich.
- Der neue Regressionstest zur RX-/TX-Feldzuordnung ist damit nach Nutzerangabe grün. Das belegt die Parser-Verarbeitung, **nicht** die Gleichheit der zeitlich getrennten AVM-Weboberflächen- und Mesh-Messwerte.
- Bereits bestätigter HA-Praxistest der WLAN-Attribute bleibt gültig; seitdem wurde nur ein Test und die Dokumentation geändert. **Kein erneuter Home-Assistant-Neustart erforderlich.**
- Nächster Schritt: Feature-Branch zur Prüfung als Pull Request gegen `develop` vorbereiten; mögliche Erweiterungen zu Funkmetadaten getrennt und quellenbasiert behandeln.

## 14. 2026-11-09 – PR #35 erfolgreich nach develop gemergt

- [PR #35 – Add source-aware WLAN device details to status sensors](https://github.com/arator68/fritzbox-network-insight/pull/35) wurde am **09.11.2026 um 11:51:14 UTC** erfolgreich nach `develop` gemergt (GitHub-Status `closed`, `merged: true`). Merge-Commit: `d4d0ce1740cf0694b216841c038aa4694d5b6ab3`.
- GitHub-Tests wurden vom Nutzer als grün bestätigt; der Home-Assistant-Praxistest am WLAN-Luftreiniger war zuvor erfolgreich. **WLAN-Gerätedetails sind damit als Entwicklungsabschnitt abgeschlossen.**
- Der zuvor offene Hinweis in Abschnitt 13 („PR vorbereiten“) ist historisch; der PR ist inzwischen erledigt.
- **Offen für spätere Arbeit:** Differenz zwischen zeitlich getrennten AVM-Oberflächen- und Mesh-Raten, zusätzliche Funkmetadaten nur bei verlässlicher Quelle, fehlender Zeitstempel der Mesh-Peer-Beobachtung.
- **Nächster Schritt:** Folgearbeiten in einem neuen Feature-Branch von `develop` beginnen, Änderungen bündeln und die produktive HA-Instanz nicht nach jedem Commit neu starten.

## 15. 2026-11-09 – WLAN-Funkmetadaten: konservative Erweiterung in Arbeit

- Neuer Branch `feature/wlan-radio-metadata` von `develop` erstellt. **Noch nicht gemergt oder in Home Assistant installiert.**
- AVM dokumentiert versionierte Mesh-Topologie-JSON-Schemas; welche Felder im konkreten FRITZ!OS-/Geräte-Payload vorhanden sind, muss pro Beobachtung geprüft werden. Referenz: https://fritz.com/pages/schnittstellen (Mesh-Topologie, Schema v8.7 für FRITZ!OS 8.25).
- Codeprüfung: `mesh_wlan_details.py` extrahiert bereits selektive Rohfelder aus Link/Interface/Kanal in `mesh_wlan_*_radio_fields`, sofern die AVM-Payload diese enthält. `wlan_device_attributes.py` gab diese bisher nicht als skalare Attribute aus.
- Änderung `wlan_device_attributes.py`: explizite Whitelist für tatsächlich beobachtete `wifi_standard`, `stream_count`, `phy_mode`, `wifi_mode`, `wlan_mode`, `channel_width` und `frequency_band` aus den bestehenden Rohmetadaten. Ausgabe erhält `field`, `value`, `source`, `observed_at` sowie `raw_scope` (link/interface/channel). Keine Ableitung von Wi-Fi 4, 2,4 GHz, 20 MHz oder Streamzahl aus Kanal/Raten.
- `tests/test_wlan_device_attributes.py` erweitert: gezielte positive Tests für tatsächlich vorhandene Funkfelder, Quell-/Zeitstempel-/Scope-Erhalt, Ausschluss anderer Rohdaten und Negativtest gegen erfundene Band-/Standardangaben bei Kanal 1.
- **Tests/CI des neuen Branches noch nicht bestätigt.** Der vorangegangene PR #35 ist bereits gemergt und in HA getestet; die neue Erweiterung ist separat.
- **Nächster Schritt:** GitHub-Tests prüfen, reale Mesh-Diagnose auf Verfügbarkeit dieser Funkfelder untersuchen, dann bei Bedarf weitere Änderungen bündeln. Kein HA-Neustart allein für diesen Commit.

## 16. 2026-11-09 – Tests für WLAN-Funkmetadaten bestätigt

- Nutzer meldet **„tests ok“** für den Branch `feature/wlan-radio-metadata` nach den Änderungen an Attribut-Whitelist und Regressionstests. Die GitHub-Tests sind damit laut Rückmeldung erfolgreich.
- Die Tests belegen das Verhalten mit definierten Beispieldaten, **nicht**, dass die FRITZ!Box des Nutzers diese optionalen Funkmetadaten im realen Mesh-Payload liefert.
- Nächster Validierungsschritt: vorhandene reale AVM-Mesh-Diagnose bzw. vorhandene Geräteattribute auf `mesh_wlan_link_radio_fields`, `mesh_wlan_interface_radio_fields` und `mesh_wlan_channel_radio_fields` prüfen; fehlende Felder nicht erraten.
- Noch kein Merge, keine neue Home-Assistant-Installation und kein Neustart erforderlich.

## 17. 2026-11-09 – Reale Gerätediagnose Luftreiniger geprüft

- Nutzer hat `fritzbox_network_insight.device_details_diagnostics` für `00:4B:12:69:4D:2C` ausgeführt. Reale Beobachtung für WLAN-Luftreiniger: `mesh_wifi_channel: 1`, `wifi_rate_rx_mbps: 0`, `wifi_rate_tx_mbps: 72`, Maximalraten 150/150 Mbit/s, `wifi_mesh_signal_rx_raw: -27`, Mesh-Peer `E0:28:6D:C0:51:38`.
- `mesh_wlan_interface_radio_fields` enthält ausschließlich `is_upstream: false`; `mesh_wlan_link_radio_fields` ausschließlich `max_data_rate_rx: 150000` und `max_data_rate_tx: 150000`. Ein `mesh_wlan_channel_radio_fields`-Eintrag fehlt.
- **Ergebnis:** Für dieses reale Gerät liegen keine expliziten `wifi_standard`-, `stream_count`-, `channel_width`- oder `frequency_band`-Felder in der aktuellen Diagnose vor. Die neue Attribut-Whitelist wird hier folgerichtig nichts zusätzlich ausgeben; keine heuristischen Ableitungen einführen.
- SNMP-FDB: Port `gigabitEthernet 1/0/8` des SG3428 als `reachable_via_port`, `endpoint_access: wlan`, `direct_connection: unknown`; keine Behauptung einer direkten Kabelverbindung.
- Die Daten stammen aus der bereits installierten Integration (noch ohne neuen Feature-Branch). **Keine erneute Installation/Neustart für die Datenerhebung nötig.** Für einen Nutzen der Erweiterung weitere reale WLAN-Geräte untersuchen oder auf zusätzliche tatsächlich vorhandene Quellen fokussieren.

## 18. 2026-11-09 – Gesamtdiagnose mit 72 Geräten analysiert

- Nutzer lieferte vollständige Ausgabe von `device_details_diagnostics`: **72 Geräte**, davon **55 mit `interface_type: 802.11`**.
- `mesh_wlan_channel_radio_fields.channel_width` ist bei vielen WLAN-Geräten vorhanden; Beispiele: HeizungCam 20 MHz, T65Plus 160 MHz, FireHD 160 MHz. TR-064 meldet für T65Plus und FireHD gleichzeitig `wifi_channel_width: 80`; Steckdosenleiste-Kueche Mesh 40 MHz, TR-064 20. **Unterschiedliche Quellen und möglicherweise unterschiedliche Bedeutung; nicht blind zusammenführen.**
- In den 55 WLAN-Geräte-Diagnosen wurden keine expliziten `wifi_standard`- oder `stream_count`-Rohfelder in den `mesh_wlan_*_radio_fields` gefunden; `wifi_frequency_band_mhz` war ebenfalls nicht vorhanden.
- Die neu implementierte Ausgabe von `channel_width` aus Mesh-Rohmetadaten ist damit anhand realer Daten relevant, benötigt jedoch eine **klare Kennzeichnung als Mesh-Kanalbreite** (nicht ungeprüft als Client-Link-Bandbreite).
- Nächster Schritt: Bedeutung/Zuordnung von Mesh-Interface-Kanalbreite vs. TR-064-Client-Kanalbreite im Code überprüfen, Attribute quellen- und scope-sicher benennen und Regressionstests ergänzen. Kein HA-Neustart erforderlich.

## 19. 2026-11-09 – Mesh- und TR-064-Kanalbreiten getrennt

- In `wlan_device_attributes.py` wird das aus `mesh_wlan_channel_radio_fields.channel_width` stammende Feld jetzt explizit als `mesh_radio_channel_width` veröffentlicht (mit `raw_scope: channel` und `measurement_scope: mesh_radio_channel`). Das bisherige `mesh_wifi_channel_width_raw` bleibt unverändert erhalten und erhält ebenfalls `measurement_scope: mesh_radio_channel`.
- `wifi_channel_width` aus der TR-064-WLAN-Geräteliste bleibt unter dem bisherigen Namen erhalten und bekommt `measurement_scope: tr064_wlan_device`. Die genaue Semantik des AVM-Feldes wird nicht über die Quelle hinaus behauptet; insbesondere wird es nicht mit der Mesh-Funkzellenbreite gleichgesetzt.
- Regressionstest `test_mesh_and_tr064_channel_widths_remain_distinct`: 80 (TR-064) vs. 160 MHz (Mesh) bleiben als getrennte Werte inklusive Quelle, Zeitstempel und Messbereich sichtbar. Der bestehende Metadatentest wurde an den eindeutigen Mesh-Feldnamen angepasst.
- **GitHub-CI für diese neuen Commits noch nicht bestätigt.** Kein HA-Neustart nötig; Installation erst nach Tests und gebündeltem PR.


## 20. 2026-11-09 – WLAN-Metriksensoren: PR #38, HA-Praxistests erfolgreich

- [PR #38 – WLAN-Metriksensoren](https://github.com/arator68/fritzbox-network-insight/pull/38) auf Basis von `feature/wlan-metric-sensors` gegen `develop`.
- Separate WLAN-Sensoren für Kanal, Gerätekanalbreite, Signalstärke, RX-/TX-Datenraten sowie eigenständige Mesh-Funkkanalbreite. Die allgemeine Sensorwahl bevorzugt gültige TR-064-Messungen und verwendet nur passend zugeordnete Mesh-Beobachtungen als Fallback. Quelle, Rohfeld und Messbereich sind in den Sensorattributen nachvollziehbar.
- WLAN-Gerätekanalbreite wird aus der eindeutig verknüpften Mesh-Gegenstellenschnittstelle gelesen; sie wird **nicht** aus der Kanalbreite der Mesh-Funkzelle abgeleitet. Alexa-Schlafzimmer: **80 MHz Gerätekanalbreite** bei **160 MHz Mesh-Funkkanalbreite**, Kanal 104.
- Die RX-/TX-Raten bleiben **AVM-Rohfeldrichtungen**, nicht ungesichert als Download/Upload aus Sicht des Clients bezeichnet. Beispiel Alexa: RX 0, TX 433 Mbit/s; Maximalraten 433/433. Zusätzliche read-only Link-Endpunktdiagnostik bestätigt Knotenreihenfolge, nicht die Richtung der FRITZ!Box-Oberflächenpfeile.
- Redundante Mesh-Sensoren für Kanal, Gerätekanalbreite und Empfangssignal werden aus der regulären Geräteansicht entfernt; die ursprünglichen Beobachtungen verbleiben in `wlan_details` am Statussensor. Bei fehlender Messung werden keine neuen Sensoren angelegt; alte, nicht verfügbare WLAN-Sensorregistrierungen werden gezielt bereinigt und bei später vorhandenen Messungen wieder angelegt.
- Benutzerfreundliche Anzeigenamen ohne technische Klammerzusätze. WLAN-Signalstärke erhält `dBm` **nur bei bestätigtem Mesh-Empfangsfeld**; unbestätigte TR-064-Signale erhalten keine pauschale Einheit.
- **HA-Praxistests durch Nutzer bestätigt:** Alexa-Schlafzimmer zeigt sieben bereinigte WLAN-Sensoren, darunter Kanal 104, Kanalbreite 80 MHz, Signal −57 dBm. Steckdose-Trockner zeigt nach Bereinigung nur RX 0, TX 72 Mbit/s, Kanal 1 und Signal −60 dBm; vorherige nicht verfügbare Doppel-/Alt-Sensoren sind verschwunden. Auch Steckdosenleiste-PC und andere Geräte wurden zur Kontrolle gezeigt.
- **CI:** GitHub-Checks für PR-Head `ff037b74` (`Static validation`) erfolgreich. **Topologie, MAC-Gerätezuordnung, LLDP, SNMP und physische Verbindungslogik wurden für diesen WLAN-Arbeitsabschnitt nicht verändert.**
- **Restpunkte:** Interpretation von RX/TX gegenüber den Pfeilen der FRITZ!Box-Oberfläche nicht abschließend belegt; `WLAN-Sendesignal` noch ohne bestätigte Einheit; optionale Kanalbreiten können bei einzelnen Geräten fehlen. Keine Werte erfinden oder Richtungen vertauschen.
- **Freigabe:** Nutzer hat am 09.11.2026 ausdrücklich das Zusammenführen von PR #38 nach `develop` und die Aktualisierung dieser Datei beauftragt. Merge-Status nach GitHub-Merge verifizieren.

## 21. 2026-11-09 – PR #38 nach develop übernommen

- [PR #38](https://github.com/arator68/fritzbox-network-insight/pull/38) wurde nach erfolgreichen GitHub-Checks (`Static validation`, beide `success`) und den dokumentierten HA-Praxistests erfolgreich nach `develop` gemergt.
- **Merge-Commit:** `b9d5611cd91c15f4dfadbbb547b59eee03880e30`. `main` wurde nicht verändert.
- Die in Abschnitt 20 beschriebene WLAN-Sensorbereinigung, quellenbewusste Fallbacks, Signalstärke mit bedingter Einheit dBm und die Mesh-Gegenstellenkanalbreite sind nun Bestandteil von `develop`.
- **Nächster Einstieg:** Für neue Arbeiten von `develop` ausgehen. Offen bleiben die genaue RX-/TX-Richtungssemantik, die Einheit des separaten Sendesignals sowie weitere WLAN-Metadaten nur bei nachgewiesener AVM-Datenquelle. Topologie nicht ohne gesonderten Auftrag ändern.


## 22. 2026-11-14 – Geräteverbindungen, Router-Konsolidierung und SNMP-Portgeschwindigkeit

- Arbeitsbranch `feature/device-connection-sensors`, PR #43 gegen `develop`. Der produktive Home-Assistant-Test bestätigte die neuen separaten Verbindungssensoren für den primären Router.
- Router-Geräteduplikat bereinigt: die zentralen Sensoren werden dem MAC-identifizierten physischen Router zugeordnet. Doppelte globale und routerspezifische Geräteerkennungs-Steuerelemente wurden entfernt; die globalen Steuerelemente bleiben am Router.
- **LLDP-Verbindungsnachweis:** Primärer Router `04:B4:FE:18:79:65` ist direkt mit SG3428 `D4:D6:DF:0E:1B:54` an Port `gigabitEthernet 1/0/1` verbunden. Home Assistant zeigt `Direkt verbunden mit: SG3428-koch-local`, `Switch-Port: 1`, `Verbindungsnachweis: lldp_last_observed`, `Verbindungstyp: lan`.
- **SNMP IF-MIB:** Reale Diagnose am SG3428 zeigte `port_telemetry_status: ok`, `if_index: 49153`, `interface_name: gigabitEthernet 1/0/1`, `reported_speed_mbps: 1000`, `speed_source: ifHighSpeed`, `oper_status: up`. LLDP bestätigt die direkte Verbindung; FDB ist nur zusätzlicher Erreichbarkeitsnachweis, kein Ersatz für LLDP.
- Die SNMP-Porttelemetrie wird nach manueller Geräteerkennung unmittelbar in das interne Gerätemodell übernommen und mit SNMP-Quellenkennzeichnung persistent gespeichert bzw. nach Neustart wiederhergestellt. Der Sensor für die Switch-Portgeschwindigkeit gleicht den eindeutigen LLDP-Switchport mit den tatsächlich beobachteten IF-MIB-Messwerten ab; keine erfundene Geschwindigkeit.
- **HA-Praxistest erfolgreich:** Am 14.11.2026 zeigt die FRITZ!Box `Switch-Portgeschwindigkeit: 1.000 Mbit/s` zusammen mit den oben genannten Verbindungsdaten.
- **GitHub-CI:** Für Commit `8f1af1c17e9a97f214daf733841e1eb777fc51be` waren `Validate #866` und `Internal topology tests #169` erfolgreich.
- **Unverändert:** AVM-Mesh als Topologiegrundlage, keine hartcodierten Verbindungen, LLDP nur bei eindeutigem Nachweis, FDB nicht als direkter Kabelnachweis, WLAN-Geräte ohne LAN-Portgeschwindigkeit. Der bereits zurückgestellte Hinweis zur Größe einzelner Discovery-Attribute (16 KB) ist nicht Bestandteil dieser Änderung.
- **Nächster Schritt:** Änderungen nach `develop` zusammenführen; `main` unverändert lassen. Für Folgearbeiten von `develop` ausgehen.

## 15.11.2026 – LLDP-Abfragediagnose (HA-Test ausstehend)

- Aktueller Feature-Branch `feature/network-map-card-0729`, inklusive der jüngsten Geräterollen-Korrekturen.
- Bei SG3428 (MAC `D4:D6:DF:0E:1B:54`) meldete der Geräteerkennungssensor sowohl im aktuellen Stand als auch in `6b450a2` `lldp_neighbor_count: 0` und `lldp_neighbors: []`; FDB und Port-Telemetrie waren erfolgreich. Die Ursache ist noch nicht belegt.
- `discovery/lldp.py` erfasst jetzt getrennte Diagnosewerte für lokalen Port-Walk und Remote-Nachbartabelle: Status, Anzahl, Dauer und Fehlerphase. Zeitüberschreitungen und SNMP-Fehler werden als Kategorien statt als bloß leere Liste sichtbar. Keine Zugangsdaten oder Fehlermeldungstexte im Sensor.
- `discovery/snmp.py` veröffentlicht diese Werte als JSON-Attribut `lldp_diagnostics` im bestehenden Geräteerkennungssensor.
- Die bestehende Rückgabe der LLDP-Nachbarliste und das 2,5-Sekunden-Gesamtlimit bleiben unverändert. Keine Änderung an Rollen, Topologie oder Netzwerkkarte.
- **Offen:** GitHub-CI und HA-Praxistest; anschließend SG3428-Geräteerkennung manuell starten und `lldp_diagnostics` auswerten.


### 15.11.2026 – LLDP-Timeout auf 10 Sekunden erhöht

- HA-Praxistest des Diagnoseattributs `lldp_diagnostics`: `status=timeout`, `local_ports_status=ok`, `local_ports_count=28`, `local_ports_duration_ms=1091`, `failed_phase=remote`, `remote_duration_ms=1409`, `duration_ms=2500`; FDB und Port-Telemetrie weiterhin erfolgreich.
- Auf Basis dieses Befunds `WALK_TIMEOUT` in `discovery/lldp.py` von 2,5 auf 10,0 Sekunden erhöht (Commit `9817385`). Sonst keine Änderung an der LLDP-Verarbeitung oder an Topologie/Rollen/Karte.
- **Noch offen:** Installation und erneuter HA-Test mit manuell gestarteter Geräteerkennung des SG3428; `lldp_diagnostics`, `lldp_neighbor_count` und `lldp_neighbors` prüfen. Nicht als behoben markieren, bevor Nachbarn tatsächlich gelesen wurden.

## 23. 2026-11-15 – LLDP-Diagnose bestätigt und PR #48 nach develop gemergt

- **Ausgangslage:** SG3428 (`D4:D6:DF:0E:1B:54`) meldete trotz funktionierender SNMP-/FDB-/Port-Telemetrie zunächst `lldp_neighbor_count: 0`. Der Vergleich mit Commit `6b450a2` ergab ebenfalls null LLDP-Nachbarn; eine Änderung am LLDP-Code durch die jüngsten Geräterollen-Anpassungen ließ sich nicht nachweisen.
- **Diagnose:** `discovery/lldp.py` unterscheidet jetzt leere LLDP-Tabellen, SNMP-Fehler und Zeitüberschreitungen und erfasst die Laufzeiten der lokalen Port- und Remote-Nachbarabfrage. `discovery/snmp.py` gibt die Messwerte als `lldp_diagnostics` im Geräteerkennungsergebnis aus. Im HA-Test waren 28 lokale LLDP-Ports nach ca. 1.091 ms gelesen; die Remote-Abfrage erreichte anschließend das bisherige Gesamtlimit von 2.500 ms (`status=timeout`, `failed_phase=remote`).
- **Korrektur:** `WALK_TIMEOUT` von 2,5 auf 10 Sekunden erhöht (Commit `9817385`). Im anschließenden HA-Praxistest wurden **4 LLDP-Nachbarn** erkannt und zugeordnet; die LLDP-Topologie zeigte 4 Verbindungen, die FDB-Portzuordnung 60 Einträge. Damit ist die frühere leere LLDP-Liste auf das zu kurze Abfragelimit zurückzuführen. Die Diagnostik bleibt erhalten.
- **CI-Nacharbeit:** Vier fehlgeschlagene Tests korrigiert, ohne produktive Rollen-/Topologielogik zu ändern: Erwartungen für Verbindungstypen `LAN`/`WLAN`, Geräterolle `Endgerät` sowie Synchronisierung von `translations/en.json` mit `strings.json`. Commits `85c1418`, `41571eb`, `84c6402`.
- **GitHub-CI:** Für den abschließenden Feature-Commit `84c64026778428bd019079d4df6ff03ae084da64` liefen **Validate** und **Internal topology tests** beide erfolgreich durch.
- **Merge:** [PR #48](https://github.com/arator68/fritzbox-network-insight/pull/48) aus `feature/network-map-card-0729` wurde erfolgreich nach `develop` gemergt; Merge-Commit `0bb0bfe0c3369cc752ed48375ed7f888b0086fa9`. Der PR umfasste auch die bereits entwickelten Geräte-/Verbindungsrollen und die Netzwerkkarten-Arbeiten. `main` blieb unverändert.
- **Unveränderte Grundsätze:** AVM-Mesh als Ausgangsbasis, keine hartcodierten Verbindungen, SNMP/LLDP nur mit belastbarem Nachweis zur Topologie-Korrektur, FDB nicht als direkter Kabelnachweis; keine zusätzliche Änderung der Topologieberechnung durch die LLDP-Timeout-Korrektur.
- **Nächster Einstieg:** Neue Arbeiten von `develop` aus beginnen. Der erfolgreiche LLDP-Praxistest ist dokumentiert; die konkrete Darstellung aller vier Verbindungen in der Netzwerkkarte wurde damit noch nicht separat bestätigt.

- 05.12.2026: Network Health Card mit visuellem Editor und neun unabhängigen Anzeigeoptionen nach grüner CI und bestätigtem HA-Praxistest in develop übernommen (PR #82). Folgestufe feature/network-health-port-errors: zwei zusätzliche Anzeigeschalter für Portfehler/Discards; ausschließlich vorhandene Switch-Monitoring-Samples, validierte Counter32-Deltas, keine Addition überlappender FCS/RX-Zähler, unbekannte/partielle Abdeckung explizit, kein neuer Scan oder Entity-Umbau. CI und Praxistest für diese Folgestufe noch offen.

- 05.12.2026: Portfehlerdiagnose nach grüner CI und bestätigtem HA-Praxistest in develop übernommen (PR #83). Folgestufe feature/network-health-freshness: Datenaktualität pro periodischer Quelle und Ziel anhand letzter erfolgreicher Beobachtung; Warngrenze 2 × bestehendes Intervall + 60 s; jüngstes Abfrageergebnis separat; keine neue Abfrage, kein Timer, keine Änderungen der Entitäten. Zwei unabhängige Anzeigeoptionen. ICMP/Live-Port zunächst ausgenommen. CI und Praxistest offen.

- 05.12.2026: Datenaktualität nach grüner CI und bestätigtem HA-Praxistest in develop übernommen (PR #84). Folgestufe feature/network-health-link-stability: beobachtete Up/Down-Wechsel administrativ aktiver physischer Switch-Ports, Warnung ab 3 Wechseln in 600 Sekunden, begrenzte Laufzeithistorie, keine abgeleiteten Zwischenereignisse, Neustart-/Lücken-/Identitätsprüfung, zwei unabhängige Anzeigeoptionen. Keine neue Abfrage, kein Timer, keine persistente Historie, keine Entitäts- oder Topologieänderung. FDB-Portwechsel, WLAN-Roaming und Endgeräte-Präsenzwechsel nicht bewertet. CI und Praxistest offen.

- 05.12.2026: Verbindungsstabilität nach grüner CI und bestätigtem HA-Beobachtungszyklus in develop übernommen (PR #85). Folgestufe feature/network-health-topology-conflicts: vorhandene zentrale Konfliktmeldungen, mehrere WLAN-Eltern als Warnung, unbekannte aktive Mesh-Verbindungstypen und nicht aufgelöste Mesh-Verbindungen als Hinweise, Aktualitätsprüfung, Cache pro Entry, zwei unabhängige Anzeigeoptionen. Keine neue Topologieauflösung oder FDB/LLDP-Konfliktinferenz, keine zusätzlichen Abfragen, Entitäten oder Timer. CI und Praxistest offen.

- 05.12.2026: Topologiekonfliktanzeige nach grüner CI und bestätigtem HA-Praxistest in develop übernommen (PR #86). Folgestufe feature/network-health-rmon-utilization: rein lesende Auswertung des vorhandenen RMON-Caches, Warnung bei mindestens 80 % in allen zusammenhängenden validierten Intervallen über mindestens 300 s und mindestens zwei Messintervallen; fehlende/veraltete Daten unbekannt, Abdeckung durch aktive History Controls separat. Keine Vermischung mit IF-MIB-Raten, keine neuen Abfragen, Timer, Entitäten, Cache-Jobs oder Topologieänderungen. Zwei unabhängige Anzeigeoptionen, de/en. CI und Praxistest offen.

- 05.12.2026: RMON-Portauslastung nach grüner CI und bestätigter normaler HA-Anzeige in develop übernommen (PR #87). Folgestufe feature/network-health-history: persistente, begrenzte Warnungsvorgänge pro Entry aus vorhandenen Backend-Bewertungen; aktive/nicht überprüfbare/behobene Zustände, keine Entwarnung bei fehlenden Daten, Neustart als Messunterbrechung, initiale Details unter Was ist passiert?, maximal 500 Vorgänge / 50 angezeigt. HA Store mit verzögertem Speichern bei Änderungen und Flush beim Unload, keine neuen Entitäten oder Netzwerkabfragen. Zwei unabhängige Anzeigeoptionen, de/en. CI und Praxistest offen.

- 05.12.2026: Gesundheitsverlauf nach grüner CI und bestätigter leerer HA-Anzeige in develop übernommen (PR #88); praktischer Persistenztest mit natürlichem Warnungsvorgang offen. Folgestufe feature/switch-port-device-tooltip: vorhandener Switch-Monitor-Tooltip zeigt zuletzt beobachtete LLDP-Nachbarn und separat FDB-erreichbare Geräte; eindeutige Interface-Namen bzw. eindeutige gemeldete LLDP-Portnummern, keine Gleichsetzung von ifIndex, Bridge-Port und physischer Portnummer. Maximal acht Namen je Evidenzgruppe plus Gesamtzahl. Nur bei beobachtetem aktivem Link und erfolgreich gemeldeter Datenquelle; keine Echtzeit-Verkabelungsbehauptung. Keine neue Abfrage, Entität, Topologieauflösung oder Layoutänderung. CI und Praxistest offen.

- 05.12.2026: PR #89: erfolgreiche CI und HA-Praxistest für LLDP-/FDB-Port-Tooltips. Kompakte Anzeige bei genau einem benannten LLDP-Nachbarn: Nachbarname plus Anzahl weiterer FDB-erreichbarer Geräte statt zusätzlicher Namensliste; FDB-only- und mehrdeutige LLDP-Anzeigen unverändert. Nur Kartenformatierung, keine Änderung der Backend-Zuordnung oder Daten. Erneute CI und Sichtprüfung offen.

- 05.12.2026: Kompakte LLDP-/FDB-Port-Tooltips nach grüner CI und HA-Praxistest in develop übernommen (PR #89). Folgestufe fix/switch-monitor-deferred-display: Bei explizit vom Backend zurückgestellten und noch gültigen Portmessungen (`deferred_snmp_busy`) bleiben Portstatus, Geschwindigkeiten und Anzahl zuletzt aktiver/inaktiver Ports sichtbar; zurückgestellte Kacheln dezenter, Hinweis mit ursprünglichem Messzeitpunkt, keine LED-Animation für zurückgestellte Messungen. Bei Fehler, unbekanntem Zustand oder nicht mehr bereitgestellten Daten keine Übernahme alter Werte. Keine lokale Historie, keine neue Zeitsteuerung und keine Änderung des Backends, der Topologie oder der RMON-/SNMP-Abfragesteuerung. CI und Praxistest offen.

- 05.12.2026: PR #90 nach grüner Pull-Request-, Push- und manueller Workflow-Validierung sowie bestätigtem stabilem HA-Praxistest in develop übernommen. Offener Persistenztest aus PR #88 ebenfalls bestanden: natürlich aufgetretene WLAN-Signalwarnung (30 %), als behoben erfasst; nach HA-Neustart weiterhin genau ein Vorgang mit unveränderten Erkennungs- und Änderungszeitpunkten, Status, Messunterbrechungskennzeichnung und ursprünglichem Detailwert. Keine Codeänderung erforderlich. Der Praxistest bestätigt die Persistenz eines behobenen Vorgangs.

- 05.12.2026: PR #91 (13 anonymisierte Dokumentationsbilder und zweisprachige Anleitungen), #92 (HACS-Validierungsworkflow ohne ignorierte Prüfungen, Repository-Topics ergänzt), #93 (Marketplace-Kategorien, HACS 10/10 ohne Warnungen) und #94 (vollständige lokalisierte Zeitstempel im Switch Monitor und Network Health, Beibehaltung der letzten gültigen SNMP-Agent-Betriebszeit bei explizit zurückgestellter Abfrage) in develop übernommen. PR #94: Push-/PR-Validierung, HACS und manuelle Release-Validierung erfolgreich; HA-Praxistest der FDB-Zeitstempel in Deutsch und Englisch erfolgreich. Automatisierte Tests für zurückgestellte Betriebszeit bestanden; direkte Sichtprüfung dieses Zustands im laufenden HA weiterhin offen, manuelle Diagnose reproduzierte keine Abfrageüberschneidung. Merge vor Release-Phase ausdrücklich freigegeben; keine künstliche Provokation, keine Änderung an Backend oder Abfragesteuerung. Stable 0.3.0 noch nicht veröffentlicht.

## 05.12.2026 – Stable 0.3.0 veröffentlicht

- PR #95: Node.js-24-Action für den Stable-Artefakt-Upload; tatsächlicher Upload im Release-Kandidaten erfolgreich, bisherige Node.js-20-Warnung nicht mehr in den geprüften Validate-Protokollen.
- PR #96: Release-Kandidat `6262be14`, 698/698 Regressionstests, Hassfest, HACS, Stable-Paket und Artefakt-Upload bestanden. Kandidat installiert und HA neu gestartet: 72 Geräte, 1.120 Entitäten, 67 online, 5 offline, 66 Verbindungen; Network Center, Topologie, SG3428-Portstatus/Betriebszeit, Recorder-/RMON-Verlauf und zwei persistente behobene Gesundheitsvorgänge sichtbar.
- Main-Merge `95f31faa5bf730e099139709787ee3d320166d53`; Push-Validierung und HACS erfolgreich, manueller Stable-Workflow erfolgreich (Run 47524396669). Tag und Release 0.3.0 vom Maintainer veröffentlicht. Marketplace bot 0.3.0 über 0.3.0-dev.1922 an; Update und HA-Neustart vom Maintainer bestätigt. Separater Nachweis des installierten Marketplace-Stands und Protokoll nach diesem Update noch nicht vorgelegt.
- Bekannte Warnung: PySNMP verwendet in AES-CFB einen veralteten Cryptography-Importpfad, dessen Entfernung für Cryptography 49.0.0 angekündigt ist. Im Kandidatenprotokoll zwei Warnungen, keine Fehler im gefilterten Ausschnitt. Abhängigkeit nicht geändert, Warnung nicht unterdrückt; gesondert in develop untersuchen.
- Direkte Sichtprüfung zurückgestellter Betriebszeit, separate Neuinstallation, vollständiger Entity-ID-Abgleich und gesonderter 24-Stunden-Kandidatentest bleiben unbestätigt; Freigabe zur Veröffentlichung erteilt.
- Rückführung von main mit gleichzeitigem Versionswechsel auf `0.4.0-dev.1` und Wiederherstellung der develop-Hilfelinks vorbereitet; keine Änderung an Abfragelogik oder veröffentlichtem Stable-Tag. CI und Merge der Rückführung ausstehend.

## Zentraler SNMP-Scheduler – Phase 1 (05.12.2026)

- Architekturentwurf in [SNMP_SCHEDULER.md](SNMP_SCHEDULER.md). Ausgangsmessung: je Switch 126 beobachtete und acht zurückgestellte Monitoring-Updates; kombinierte Beispielrechnung rund 19,7 s mit zwei parallelen Zielen, 27,1 s sequenziell, kein gemessener Gesamtzyklus. Bestehende Intervalle beibehalten, 60-s-Zielraster und zunächst 45/15-s-Arbeitsfenster/Reserve. Zentraler Dispatch, faire Bedienung, Worker-Lebensdauer, Live-Port-Abhängigkeit, explizite Abfragen und Multi-Entry-Schutz dokumentiert. Keine Laufzeitänderung. Phase 2 (isolierter Schedulerkern und Regressionstests) offen. PR #98/#99 unabhängig; deren freigegebene Änderungen vor abschließendem Integrationstest übernehmen.

## Zentraler SNMP-Scheduler – Phase 2 (05.12.2026)

- Isolierter Schedulerkern `snmp_scheduler.py` (Standardbibliothek, noch nicht in HA eingebunden): monotones Fälligkeitsraster ohne Nachholsturm, begrenzte Warteschlange, Deduplizierung, Monitoring-/Live-Port-Priorität, altersbasierte Fairness (vorläufig 120 s), Budgetprüfung 45/15 s, gemeinsame Endpoint-Ownership für mehrere Dispatcher, explizite Invalidierung und Shutdown. Timeout/Cancellation hält den Slot bis zum tatsächlichen Worker-Ende, alte Generationen werden verworfen. 18 neue Regressionstests einschließlich realem Executor-Thread, Multi-Entry-Konflikt, Queue-Überlast und Wiederholungs-Cancellation. CI noch zu bestätigen. Keine Änderung der bestehenden Abfragen oder Entitäten. Driver, tatsächliche Zielvalidierung, HA-Diagnosepublikation und vollständige Zyklusmessung folgen mit Anbindung; kein Merge/Release.

## Zentraler SNMP-Scheduler – Phase 3a (05.12.2026)

- Phase 2 CI grün (alle vier Push-/PR-Prüfungen). Neuer entry-eigener, bedarfsweiser Dispatcher mit geteilter Endpoint-Ownership, Monitoring-Transportgruppen maximal zwei Ziele, 32-s-Gruppenbudget (30-s-Transportlimit unverändert), Generation-/Zielprüfung, Worker-Drain bei Cancellation und Unload. Interner Scheduler-Snapshot am vorhandenen TR-064-Diagnosesensor. Bestehende Sperre und Topologiepriorität bleiben bewusst im Monitoring-Aufruf, andere Abfragewege unverändert. Damit noch keine Behebung der prioritätsbedingten Deferrals; keine Installationsfreigabe. Zusätzliche Dispatcher- und Monitoring-Regressionen, CI offen. Phase 3b muss die Sperrreihenfolge vereinheitlichen und reguläre/ereignisgesteuerte Topologie sowie Live-Port-Transport anbinden, ohne den Lifecycle-Lock im Dispatcher zu erwarten. Feste Kadenz und vollständige SNMP-Abdeckung erst nach weiterer Migration.

## Zentraler SNMP-Scheduler – Phase 3b (05.12.2026)

- Phase 3a CI grün. Reguläre und ereignisgesteuerte Topologie sowie Live-Port-Transport verwenden jetzt denselben Dispatcher wie Monitoring; die bestehende Transport-Sperre liegt für diese Aufträge ausschließlich im Dispatcher. Fällige Topologie allein führt nicht mehr zum Auslassen eines Monitoring-Zyklus. Raw-I/O und Lifecycle-Anwendung getrennt; Schutz gegen überholte Ergebnisse, echte Worker nach Timeout vollständig abgewartet. Queue-Fristen 15 s für Monitoring/Event und 5 s für Live-Port (keine Messung bei Ablauf), reguläre Topologie bleibt bis zur Ausführung/Invalidierung vorgemerkt. Live-Port vor ICMP erhalten. Alte 60/300-s-Quellzyklen und Startup-Logik zunächst unverändert; festes Zeitraster der Auftragsproduktion, RMON, manuelle Zugriffe und vollständige Sperrmigration noch offen. Regressionen zu Deadlock, Warteschlangenfrist, Zielwechsel, Einzelworker-Timeout und Live-Port-Evidenz. CI und realer Integrationstest offen; noch keine Installation oder Zusammenführung.

## Zentraler SNMP-Scheduler – Phase 4 (05.12.2026)

- Phase 3b alle vier CI-Prüfungen grün. Automatischer RMON-Cache (Konfiguration und Portverläufe) vollständig über den Dispatcher, keine eigene Prioritäts-/Sperrprüfung mehr. Bestehende 60/900/300-s-Fälligkeiten, Startup-Freigabe, 1800-s-Cachealter und Abbruch bei Transportfehler unverändert; echte Einzelreads mit 12/14-s-Transportlimit und 14/16-s-Gruppenbudget. Wartende Aufträge können über Zeitfenster hinweg vorgemerkt bleiben, keine künstliche Aktualisierung. Ziel-/Control-Prüfung bei Dispatch und Ergebnisübernahme, Queue- und Netzwerkzeit getrennt diagnostiziert. Alle vier Checks des Code-Commits `0442b32f` grün; finale Dokumentations-Checks separat. Phase 5 (manuelle Live-Diagnosen inkl. RMON, Discovery und Konfigurationstests), feste Auftragskadenz, vollständige Sperrmigration sowie Praxistest noch offen. Keine Installation oder Zusammenführung.

## Zentraler SNMP-Scheduler – Phase 5 (05.12.2026)

- Phase 4 alle vier finalen Checks grün. Manuelle Discovery, Switch-Monitoring-/RMON-Live-Diagnosen und SNMP-Verbindungstest im Optionsflow nutzen den Dispatcher. Initialer FRITZ!Box-Configflow führt keine SNMP-Abfrage aus. 15-s-Aufnahmefrist und bestehende Transportlimits bleiben, MAC/IP/Einstellungen bei Dispatch und Ergebnis prüfen; deaktiviertes gespeichertes Ziel darf weiterhin explizit getestet werden. Kein falscher Offline-Nachweis und keine Änderung an Cache-only-Diensten. Erste CI zeigte fünf Importfehler in isolierten Test-Harnesses; korrigiert, erneute Prüfung offen. Einschränkung: die konservative 45-s-Fensterprüfung mit 15-s-Aufnahmefrist kann lange manuelle Aufträge auch bei leerem Dispatcher verschieben/ablehnen; Phase 6 muss diese Regel, feste Auftragskadenz, alte Sperren und vollständige Produktionspfade prüfen. Kein Installationskandidat oder Merge.

## Zentraler SNMP-Scheduler – Phase 6a (05.12.2026)

- Phase 5 alle vier finalen Checks grün. Produktive `_snmp_scan_lock`, alte Topologieprioritätsreservierung und ungenutzten Joint-Aufruf entfernt; Dispatcher und gemeinsame Endpoint-Ownership sichern Worker-Lebensdauer weiterhin ab. Quellcodeweiter AST-Test gegen Wiedereinführung. Explizite Aufnahmefrist 75 s statt 15 s, Transportlimits unverändert. Tatsächliche belegte Sekunden pro 60-s-Zeitfenster inkl. Worker-Drain, letzter/maximaler abgeschlossener Frame im bestehenden Diagnosesnapshot. Alle vier Checks des Code-Commits `b3533ef0` grün. Phase 6b: zentrale feste Auftragskadenz und Startup-/Reload-Prüfungen noch offen; keine Installation oder Zusammenführung.

## Zentraler SNMP-Scheduler – Phase 6b (05.12.2026)

- Phase 6a alle vier finalen Checks grün. Gemeinsamer monotoner Zeitgeber pro Integrationseintrag, Monitoring 60 s, reguläre Topologie 300 s, RMON-Fälligkeitsprüfung 60 s. Keine eigene HA-Monitoring-Zeitsteuerung und kein RMON-Listener-Start mehr; Topologie nach vollständigem Host-Scan registriert, unabhängig vom weiteren TR-064-Zyklus. Startphase 10/5 s mit bisherigen Grenzen, danach gemeinsames Raster. Keine Nachholstürme oder überlappenden Producer. RMON 60/300/900-s-Mindestabstände und Cachealter unverändert; tatsächliche Port-/Control-Fälligkeit weiterhin ab realer Beendigung, kein garantierter exakter Messabstand. Gemeinsamer Timer/Producer beim Unload beendet, Worker-Drain erhalten. Diagnose pro Quelle (Intervall, nächste Fälligkeit, aktiv, Runs, verpasste Takte, Fehler). Erste CI 739 Tests, zwei fehlende Dispatcher-Testfixtures korrigiert; endgültige Checks offen. Phase 7: vollständiger Installationskandidat nach Abstimmung von PR #98/#99, realer Start-/Reload-/Lasttest und Vergleich mit Messbasis. Keine Zusammenführung oder Installation.

## 05.12.2026 – Switch-Erreichbarkeit aus vorhandenen Monitoring-Messungen

- Stable 0.3.0: Recorder zeigte SG3428 und SG3210 am 05.12. um 17:43:45 MEZ gleichzeitig offline (Quelle TR-064, active=false), um 17:45:04 wieder online. Letzte Discovery-SNMP-Antwort um 17:37:24; positive Monitoring-Messungen bis 17:43:14, danach eine zurückgestellte Messung. Agent-Betriebszeiten liefen zwischen den erfolgreichen Messungen kontinuierlich weiter. Kein Switch-Neustart nachgewiesen; kurzzeitige Netzunterbrechung nicht ausgeschlossen. FritzBoxSyncApp synchronisierte normal ohne Änderungen oder Fehler, ursächlicher Zusammenhang nicht nachgewiesen.
- Fix in `fix/switch-monitoring-reachability`: erfolgreiche unabhängige Monitoring-Messungen (ok/partial mit tatsächlich gelesenen MIB-Werten) liefern dem bestehenden Statusresolver einen getrennten, 120 s gültigen SNMP-Nachweis. Zeitstempel konservativ vom Beginn der erfolgreichen Abfrage; keine Erneuerung aus deferred/timeout/failed oder gespeicherten Werten. Discovery-TTL 360 s und bisherige TR-064-/ICMP-Regeln bleiben unverändert. Frischer Monitoring-Nachweis kann dem AVM-Inaktivitätsflag vorübergehend widersprechen; das Rohflag bleibt sichtbar. Ein neuer bestätigter Portverlust verwirft ältere positive SNMP-Nachweise weiterhin. Auflösung erfolgt im regulären Host-Zyklus.
- Schutz bei MAC/IP-/Konfigurationswechsel, mehrdeutiger IP, deaktiviertem SNMP, Geräteentfernung und ungültigem Hostscan; keine neuen Netzwerkabfragen, Entitäten, Änderungen an Topologie, RMON, Verschlüsselung oder Abfrageintervallen. Bei tatsächlicher Unerreichbarkeit kann bis zum Ablauf des kurzen Nachweises und nächsten Host-Zyklus weiterhin online angezeigt werden.
- Regressionstests für den beobachteten Ablauf, Ablaufgrenzen, Portverlust, Zielvalidierung und Monitoring-Deferral hinzugefügt. CI und praktischer Test ausstehend; main/Stable 0.3.0 unverändert.

## Zentraler SNMP-Scheduler – gemeinsamer Kandidat (05.12.2026)

- PR #100 Phase 6b: alle vier finalen Checks grün; ebenso PR #98 (Switch-Erreichbarkeit) und #99 (Verlauf leeren). Beide separat entwickelten Verbesserungen in den Scheduler-Branch übernommen. Monitoring-Nachweis nur bei erfolgreichen realen Messungen, konservativer Abfragestart, keine Erneuerung aus Warteschlange/Deferral; Regressionen aus #98 an neue Scheduler-Steuerung angepasst. #99 vollständig übernommen (administrative Aktion, nur erledigte Episoden, persistente Speicherung und Übersetzungen); kein neuer Recorder-Eingriff.
- Die kombinierte Validierung und der reale Start-/Reload-/Lasttest stehen noch aus. Separate Praxistests: #98 positive Monitoring-Nachweise beobachtet, #99 Leeren funktionierte; vollständige Prüfung des gemeinsamen Kandidaten erforderlich. Keine Änderungen an develop/main und kein Stable-Release.


## 06.12.2026 – Scheduler-Praxistest und ergänzende Diagnose

- Kombinierter Kandidat #100 inklusive #98/#99 (`6551f1f1`) alle vier Checks grün, installiert. Nach 9 h 52 min: 3367 gestartete/erfolgreiche Scheduler-Gruppen, 18 expired, 1 discarded, keine Timeout-/Failed-Zähler, 0 pending/overdue, 15,34 % Belegung, max. 24,99 s/Zyklus. Monitoring 594, Topologie 119 Runs ohne verpasste Takte; RMON 592 Runs, ein verpasster Takt seit Start. Gesundheitsverlauf nur drei WLAN-Warnungen; kein Switch-Offline/FDB/SNMP-Eintrag sichtbar. Nächtlicher FRITZ!Box-Neustart vom Nutzer bestätigt, Zusammenhang mit expired/discarded ungeklärt. RMON SG3210 Port 2 bzw. SG3428 Port 1: 129/130 bzw. 128/130 gültige 60-s-Messungen, aktuelle Abfragen 08:38:06 bzw. 08:37:54. Nur letzte ~130 Minuten sichtbar, kein vollständiger Nachtverlauf nachgewiesen.
- Auf Nutzerfreigabe ausschließlich `metrics_by_kind` ergänzt: Zähler je Abfrageart, maximale Wartezeit bis zum tatsächlichen Start bzw. bei nicht gestarteten Aufträgen bis zum Abschluss, letzter Nicht-Erfolg mit Zyklusindex/Attempt-Flag. Keine Änderungen an Prioritäten, Zeitfenster, Intervallen, Topologie, Erreichbarkeitsregeln, Entitäten oder Netzwerkabfragen. Diagnose flüchtig seit Integrationstart; frühere 18 expired nicht rückwirkend zuordenbar. Neue CI und praktische Prüfung der Diagnose sowie gesonderter Reload-/Fehlertest noch offen; main/develop unverändert.

## 06.12.2026 – Gemeinsamer Testkandidat: Diagnose und Switch-Monitor

- Vor Installation der erweiterten Diagnose: 602 Zyklen / 10 h 02 min, 3431 gestartete und erfolgreiche Scheduler-Gruppen, 19 expired, 1 discarded, keine wartenden/überfälligen Aufträge oder blockierten Worker, 15,35 % Belegung, max. 24,99 s pro abgeschlossenem Zyklus. Der nächtliche Dauerlauftest ist abgeschlossen; kein ursächlicher Zusammenhang zwischen dem FRITZ!Box-Neustart und den nicht ausgeführten Aufträgen nachgewiesen.
- Erweiterte Diagnose auf dem installierten Kandidaten praktisch bestätigt: nach 2 min 40 s 26/26 erfolgreich, zwei expired ausschließlich live_port, letzter im Startzyklus 0 ohne Ausführung; nach 34 min 51 s 202/202 erfolgreich, weiterhin genau zwei expired, 0 pending/overdue, 15,86 % Belegung, max. 24,29 s pro abgeschlossenem Zyklus. Einzel-/Gesamtzähler konsistent. RMON History max. Startwartezeit 70,09 s, keine RMON-Abläufe oder zusätzliche verpasste Takte; ein verpasster RMON-Takt seit Start. Gesundheitsverlauf: drei behobene WLAN-Warnungen, keine Switch-Offline-/FDB-/SNMP-Warnungen sichtbar. Kein Anlass zur Änderung der Scheduler-Logik.
- PR #101: vorhandenen LLDP-/FDB-Tooltip zusätzlich in ausgewählten Portdetails dargestellt, keine weitere Netzwerkabfrage; maximal 80 CSS-Pixel breite, linksbündige Portkacheln mit automatischem Umbruch und unveränderter Höhe. Standard 24 Spalten, explizite Einstellungen erhalten. Desktop mit 28 Ports in zwei Reihen und Tablet-Darstellung vom Nutzer bestätigt. Alle vier Checks des separaten Kartenbranches grün; in #100 übernommen (Merge-Commit 8aa2135f), ausschließlich Karte, Kartentests und Kartendokumentation geändert.
- Gemeinsamer Kandidat 8aa2135f: alle vier Push-/PR-Checks grün, installiert und nach HA-Neustart Diagnose vorhanden. Nach 93,49 s 25/25 gestartete Auftragsgruppen erfolgreich, kein expired/discarded/failed/timeout, 0 pending/overdue, keine blockierten Worker; ein verpasster RMON-Takt, initial 45,23 % Belegung. Keine Wiederholung des abgeschlossenen Dauerlauftests notwendig. Separater Integration-Reload und gezielter realer Fehlertest wurden nicht durchgeführt; diese Grenzen bleiben dokumentiert. Keine Änderung an main/develop, kein Stable-Release; Merge nach develop erst nach Freigabe und finalen Checks.

## 06.12.2026 – Release-Vorbereitung 0.4.0

- PR #100 mit finalen vier grünen Checks nach Freigabe in develop gemergt (351c7969); anschließende Validate-/HACS-Push-Prüfungen grün. Neuer Start-Snapshot: nach 104,48 s 25/25 gestartete Gruppen erfolgreich, keine expired/discarded/failed/timeout, 0 pending/overdue, keine blockierten Worker, 32,97 % Belegung, ein verpasster RMON-Takt seit Start.
- Release-Branch release/0.4.0 von diesem eingefrorenen develop-Stand. Manifest 0.4.0 und kontextbezogene Hilfe-URLs main, README DE/EN, Changelog, Marketplace-Dokumentation und Release-Checkliste angepasst. Keine Änderungen an Scheduler, Abfrageintervallen, Entitäten, Kartenlogik oder Abhängigkeiten. Keine erneute Nachtmessung verlangt; isolierter Reload und gezielter realer Fehlertest nicht durchgeführt. Finaler Stable-Kandidat, Paketprüfung, Installation/Neustart, Freigabe, main-Merge und Veröffentlichung noch offen. Stable 0.3.0 bleibt bis dahin unverändert.

## 06.12.2026 – Stable 0.4.0 veröffentlicht

- Release-Kandidat 9d11c69b: alle vier Validate-/HACS-Checks grün, 758/758 Regressionstests, Stable-ZIP gebaut und als Artifact 15980866618 hochgeladen. Manuell installiert: Version 0.4.0, 72 Geräte / 1120 Entitäten. Nach Neustart 25/25 Scheduler-Gruppen erfolgreich, keine expired/failed/timeout/discarded, 0 pending/overdue, keine blockierten Worker, 38,49 % initiale Belegung, ein bekannter verpasster RMON-Takt. Gefiltertes HA-Protokoll nur mit bekannter PySNMP AES-CFB CryptographyDeprecationWarning. Karten vom Nutzer bestätigt.
- PR #102 nach ausdrücklicher Freigabe in main gemergt (e3b53915). Main Validate 47634417008 und HACS 47634417027 grün; manueller Stable-Workflow 47634634710 erfolgreich. Nutzer veröffentlichte 0.4.0; Marketplace-Screenshot bestätigt Stable-Badge, aktualisierte README und installierte Version 0.4.0. Gesonderter Neustart/Logcheck nach Marketplace-Installation, unabhängige ZIP-Prüfung, Backup-Bestätigung, separate Neuinstallation, expliziter Reload/Fehlertest und vollständiger Entitätsvergleich bleiben unbestätigt.
- PRs #98–102 kontrolliert: alle geschlossen und gemergt. Stable-Tag und main unverändert. Back-merge von main vorbereitet, Manifest 0.5.0-dev.1, Hilfe-URLs develop; gemeinsame atomare Aktualisierung des develop-Refs vorgesehen. Keine neue Laufzeitlogik; anschließende CI prüft den neuen Entwicklungsstand.

## 07.12.2026 – Standard-Systemressourcen-Diagnose

- Isolierter Feature-Branch auf develop: einmalige lesende Aktion `resource_diagnostics` für bekannte SNMPv3-Ziele anhand MAC und optionaler entry_id. RFC 2790 CPU/RAM/Speichertabelle, RFC 3433 Sensorspalten, ENTITY-MIB Name/Beschreibung; Rohwerte und getrennte Abfragestatus, keine herstellerspezifischen OIDs, keine Ableitung von Temperaturen, CPU-Mittelwerten oder RAM-Auslastung. Begrenzte GETBULK-Walks (3 s je Teilbaum, maximal 256 Zeilen), 20 s Sessionlimit und bestehende manuelle Scheduler-Admission mit Zielvalidierung. Keine neuen zyklischen Jobs, keine Sensoren, keine Änderung an Scheduler-Implementierung, Topologie, bestehenden Karten oder Stable. DE/EN, Regressionstests. Leere/fehlgeschlagene Tabellen sind kein sicherer Beweis fehlender MIB-Unterstützung. CI und praktischer Test SG3428/SG3210 offen.

- Praktischer Standard-MIB-Test 07.12.: SG3428 und SG3210 liefern identisch keine Werte für CPU/RAM/ENTITY-Name/Beschreibung (empty), ENTITY-SENSOR-MIB snmp_error. Kein Nachweis genereller Nichtunterstützung. Nach Nutzerfreigabe optionales Diagnoseprofil `vendor` als separate manuelle Abfrage; bisheriges Profil `standard` bleibt Vorgabe. Frischer sysObjectID-GET bestimmt anhand exaktem Enterprise-Präfix die Provider-Auswahl, keine Modell-OIDs, keine Herstellerabfrage ohne passende Identität. Separates TP-Link-Modul liest dokumentierte CPU-5s/1min/5min- und RAM-Prozentspalten (https://www.tp-link.com/us/support/faq/1330/), erhält alle beobachteten Einheiten getrennt; keine feste Instanz. Wertebereich 0–100, fehlende/mehrdeutige Werte nicht ableiten. Temperatur-OCTET-STRING gemäß https://mibs.observium.org/object/TPLINK-SYSMONITOR-MIB/tpSysMonitorTemperature nur als Rohtext, keine Temperaturberechnung. Maximal vier Walks (je 3 s) und zwei GETs (je 2 s), vorhandenes 20-s-Sessionlimit und manueller Scheduler-Guard unverändert. Keine zyklischen Jobs, keine neuen Entitäten, keine Änderung an Stable oder Karten. Vier zusätzliche Regressionstests; CI und realer Vendor-Test offen. Weitere Anbieter erst bei belegten MIB-Definitionen und Testmöglichkeiten.

- Vendor-Praxistest 07.12.: SG3428 CPU 5s/1min/5min 44/34/31 %, RAM 38 %; SG3210 29/9/14 %, RAM 50 %. Beide exakt gleiche TPLINK-SYSMONITOR-MIB, dynamisch gemeldeter Index 1; Temperatur empty. Automatische Enterprise-Providerauswahl erfolgreich. Alle vier Checks des Diagnose-Commits befe35f7 grün.
- Separater Branch `feature/switch-resource-monitoring` auf Diagnose-Stand befe35f7. Optionales per-MAC `resource_devices` unabhängig von bestehenden SNMP-Zugangsdaten, Standard aus, keine Netzwerkabfragen bei ausgeschalteter Option. Backend bevorzugt Standard-CPU und explizite physische RAM-Tabelle, Vendor nur für fehlende Kategorien; unterschiedliche Provider-/Indexräume bleiben getrennt. Nur verifizierte OID-Instanzen (max. 32 Metriken/64 OIDs je Gerät), gebündelte GETs, Vendor-Identität per sysObjectID erneut geprüft. Eigener niedrig priorisierter Jobtyp resource im vorhandenen 60/45-s-Scheduler, keine Änderung an Rangregeln/Intervallen bestehender Aufträge, regulär 300 s, Capability-Plan im RAM 1800 s, Zieländerung/fehlende Werte invalidieren bzw. erneuern die Erkennung. Kein neues Polling außerhalb Scheduler; keine Wiederverwendung fehlgeschlagener Messwerte, begrenzte Aktualität 660 s. Messsensoren mit MAC/Provider/Metrik/Index, Prozent/measurement, Recorder nutzbar; keine automatische Entitätslöschung, deutsche/englische Übersetzungen. Temperatur bleibt ausschließlich Diagnose-Rohwert; Karten und Health unverändert. Acht neue Regressionstests, CI und periodischer HA-Test noch ausstehend; reale Abfragelast nicht gemessen. Separate PR-Basis Diagnosebranch, develop/main und Stable 0.4.0 unverändert.

- HA-Praxistest: beide Switches aktiviert; acht initiale Ressourcenentitäten liefern Werte (SG3428 CPU 5s/1min/5min 56/28/31 %, RAM 38 %; SG3210 79/14/14 %, RAM 50 %). Scheduler-Snapshot nach 294,64 s: 41/41 Aufträge erfolgreich, resource 7/7, letzte Ressourcendauer 0,211 s, max. Wartezeit 41,94 s, 0 pending/overdue, keine Fehler, Auslastung 22,29 % inkl. Initialerkennung; Langzeitvergleich noch offen.
- Nutzer akzeptiert kompakte dauerhafte TP-Link-Erfassung: nur CPU 5 min und RAM pro beobachtetem Index. 5 s/1 min und Temperatur bleiben in manueller Diagnose; die periodische Vendor-Erkennung liest nur die zwei benötigten Tabellen, regulär drei GET-OIDs inkl. sysObjectID je Einzelindex. Standard-CPU (hrProcessorLoad, 1 min) bleibt unverändert, keine erfundene 5-min-Messung. Nur bereits angelegte TP-Link-Kurzzeit-CPU-Entitäten werden beim Setup deaktiviert, falls noch aktiv; keine Löschung, keine Änderung an bereits deaktivierten Einträgen, CPU-5-min-/RAM-IDs unverändert. Zwei zusätzliche Tests für Plan und Diagnoseumfang; finale CI/Praxistest nach Anpassung offen.

- HA-Praxistest der kompakten Backend-Erfassung bestätigt vier aktive Ressourcenentitäten: SG3428 CPU 5 min 30 %, RAM 38 %; SG3210 CPU 5 min 13 %, RAM 50 %. Keine Kurzzeit-CPU-Entitäten in der aktiven Zustandsliste; Registry-Deaktivierung separat nicht geprüft. Langzeit-Scheduler und Recorder-Verlauf noch nicht abschließend geprüft.
- Separater Kartenbranch `feature/switch-resource-card` auf Backend-Commit 042ae7cc: optionale `show_resources`-Anzeige, Standard false, DE/EN-Editor und YAML. Ausschließlich gültige vorhandene HA-Prozentwerte mit MAC/Metrik/Index/Provider-Attributen, keine Geräteanfragen, keine Aggregation und keine Entitätsanlage. Kompakte Balken oberhalb Ports; Messzeit/Quelle im Tooltip; neutrale Leermeldung. Mehrere Indizes getrennt, doppelte Identitäten ausgeschlossen. Port-/Verlaufslogik und Backend unverändert. JavaScript-Regressionstest erweitert; CI und HA-Sichtprüfung ausstehend.

- HA-Sichtprüfung der Ressourcenkarte: SG3428 CPU 29 %, RAM 38 % sichtbar, Nutzer bevorzugt flache Balken über die verfügbare Breite; keine Änderung ihrer Darstellung. Separater Branch `feature/switch-card-section-layout` auf PR #106: sechs unabhängig sortierbare/einblendbare Bereiche, Drag-Griff (Desktop), Pfeile (Touch/Tastatur), Augensymbole, Layout-Reset, DE/EN. `section_order`/`hidden_sections` optional; `show_resources` bleibt kompatibel. Verborgener Verlauf startet keine Recorder-Abfrage oder Karten-RMON-Abonnements; Backend/Scheduler unverändert. JavaScript-Syntax lokal geprüft; Regressionstest und reale Bedienung noch zu validieren.

## 06.12.2026 – WLAN-Gesundheit bei ausgeschalteten Geräten

- Beobachtung unter Stable 0.4.0: ausgeschaltetes WLAN-Gerät weiterhin TR-064 active=true; Mesh meldete CONNECTED mit älterem RX-Signal −38 dBm, Repeater später 0 % und 0 Mbit/s. Gesundheitsbewertung verwendete den Prozentwert. Ein ausgeschaltetes Gerät lässt sich aus dieser Kombination nicht zweifelsfrei ableiten.
- Separater Branch fix/wlan-health-offline: ausschließlich Network Health bewertet ausgewählte 0 % nur bei positiver aktueller Datenrate aus derselben Quelle und demselben Messzeitpunkt. Andernfalls unbekannt; kein Fallback auf ältere/different-source Signale. Unveränderte Qualitätsgrenzen für andere Werte, unveränderte Rohdaten/Status/Topologie/Scheduler/Entitäten. Bei erfolgreichem Hostscan und explizitem Offline-Status endet eine offene WLAN-Episode mit Abschlussgrund device_offline statt behaupteter Signalverbesserung. Gültiges gutes/mittleres Signal erhält signal_recovered; fehlende oder unbekannte Evidenz bleibt unbestätigt. Originaldetails und Storage-Format bleiben kompatibel, DE/EN-Anzeige ergänzt. Regressionen zu Quellen-/Zeitabgleich, Warnungslebenszyklus und Anzeige. CI/Praxistest offen; Stable/main unverändert.

- WLAN-Praxistest 07.12.: Online-Gerät mit widersprüchlichen Rohdaten (Router TR-064 Signal 0 %, Rate 0; zugeordneter Repeater Signal 93 %, Rate 6 Mbit/s; Mesh −48 dBm). Beide Karten verwendeten die Router-Prozentpriorität, während HA-Signalstärkesensor Mesh dBm zeigte. PR #103 erweitert: gemeinsame Backend-Signalauswahl für Network Center und Health, expliziter AVM-Mesh-Peer über MAC/Alias und eindeutige aktuelle IP zum Repeater-Quellschlüssel, maximal 660 s alte Messung (300 s Intervall + Toleranz), keine Auswahl nach stärkstem Signal, unbestätigte 0 % weiterhin ohne Warnung. Repeater-Rohdaten erhalten ihren jeweiligen Snapshot-Zeitstempel statt globalem Diagnosezeitstempel. Andere WLAN-Metriken, Sensor-IDs, Topologie, Scheduler und Karten-JS unverändert. Ohne eindeutig adressierbare Repeater-Quelle bleibt die bisherige Signalpriorität mit 0-%-Schutz erhalten. Regressionstest mit den anonymisierten Messwerten, falscher Repeater-Quelle, IP-Mehrdeutigkeit, abgelaufenem Sample und echter Schwachsignalwarnung. CI und kombinierter Release-Kandidat noch offen.

## 07.12.2026 – Zusammenführung und Release-Kandidat 0.5.0

- Einzeltests: PR #103 WLAN-Fix (manueller Validate 47902087196 erfolgreich), #104 Ressourcen-Diagnose, #105 periodische Ressourcen, #106 Kartenanzeige, #107 Bereichslayout (jeweilige PR Validate/HACS erfolgreich). Nutzer bestätigte flexible Anordnung; Kaffeemaschine nach separatem WLAN-Fix mit vier grünen Balken, bestehende 0-%-Warnung behoben, ursprüngliche Details/Messunterbrechung erhalten, andere 30-%-Warnung weiterhin aktiv. Praktische Offline-Beendigung einer tatsächlich aktiven schwachen Warnung nicht separat bestätigt. #107→#106→#105→#104 in develop gemergt; #103 nach Zusammenführung beider Entwicklungsnotizen ebenfalls gemergt. Kombinierter develop-Stand 208aae1d709cd6bb2c62b88e738dcb142a8856d3. Kein weiterer Funktionsumbau; andere WLAN-Metriken und Performance separat. Release-Kandidat nur Manifest, Hilfe-URLs und Dokumentation; gemeinsame CI und HA-Prüfung ausstehend. Main/Stable bleiben 0.4.0 bis ausdrücklicher Freigabe.

## 07.12.2026 – Stable 0.5.0 veröffentlicht; Entwicklungsbasis 0.6.0

- Kombinierte develop- und Kandidatenprüfungen erfolgreich (sechs Validate/HACS-Durchläufe; 781 Regressionstests). Kandidat 00832f05, Artifact 16098016233. Nutzer bestätigt die gemeinsamen Karten-, Ressourcen-/Verlaufs- und WLAN-Prüfungen nach Installation; gefiltertes Log nur bekannte PySNMP-Warnung. Scheduler nach 229,82 s: 35/35 gestartete Aufträge erfolgreich, resource 6/6, zwei nicht gestartete Live-Port-Aufträge im ersten Zyklus, zwei verpasste RMON-Ticks, keine Warteschlange/Überfälligkeit/Blockade, 25,16 % Auslastung, max. 29,50/45 s, letzte Ressource 0,216 s. Kein Langzeittest.
- PR #108 nach Freigabe gemergt (main 1934dedab4450dbbe82dd8c435cbaac409feb562, identischer Inhalt zum Kandidaten); Main Validate 47907377255 und HACS 47907377471 erfolgreich. Manueller Stable-Workflow 47907716060 erfolgreich; Release 0.5.0 am 07.12.2026 20:09:46 UTC veröffentlicht. GitHub latest, ZIP und unveränderlicher Tag auf exaktem Main-Commit bestätigt. Marketplace-Prüfung ausstehend.
- Offen bleiben separate Nachweise zu Backup/Rollback, vollständigem Registry-ID-Vergleich, eigenständigem Ressourcen-Toggle/Reload, Clean Install, injizierten Fehlern, expliziter Offline-Beendigung einer aktiven WLAN-Warnung und langfristiger Auslastung. Keine Performance- oder Abhängigkeitsänderung. Nächste Basis 0.6.0-dev.1; Performance zunächst messen, anschließend gezielt optimieren.

## 08.12.2026 – Performance: MAC-Normalisierung

- Separater Branch `perf/mac-normalization-cache`, Basis 0.6.0-dev.1. Erste isolierte Optimierung nach Profiler-Messung: begrenzter LRU-Cache (2048 Einträge, nur exakte str mit maximal 64 Zeichen); Normalisierungsalgorithmus unverändert, auch für ungültige Werte, lange Eingaben und str-Unterklassen. Keine Änderung an MAC-Identität, Topologie, Sensoren, Scheduler, Recorder oder Polling. Drei zusätzliche Regressionstests zur bisherigen Semantik, Cache-Treffern/Begrenzung und nicht cachebaren Eingaben.
- Lokaler synthetischer Mikrobenchmark mit 524100 wiederholten Aufrufen und 300 unterschiedlichen MAC-Schreibweisen: beste von fünf Messungen 0,922 s vorher, 0,051 s nachher (ca. 18-fach); 10000 zufällige Zeichenketten mit gleicher Normalisierungssemantik. Kein HA-End-to-End-Nachweis, keine Aussage zum Gesamt-CPU-Gewinn. CI und praktische Vergleichsmessung ausstehend. Stable 0.5.0 unverändert.

## 08.12.2026 – Performance: Verbindungsindex

- MAC-Cache PR #110 nach CI und bestätigter HA-Vergleichsmessung in develop gemergt (17ef8ea0). Gemeldete Profiler-Eigenzeit eigener Dateien 5,400608 → 3,555799 s; device.py 2,31866 → 0,57121 s bei je 1296 Verbindungsprojektionen und 9 Network-Center-Builds. Kein Nachweis der Gesamt-CPU- oder Recorder-Ersparnis.
- Separater Branch `feature/connection-snapshot-index`: temporärer Index pro Batch der veröffentlichten Geräte-Verbindungsansichten und separat pro Network-Center-Build; Namen, Router-MACs, gerichtete FDB-Beobachtungen, LLDP-/Mesh-Endpunkte und aktive Mesh-LAN-Uplinks. Reihenfolge, Duplikate und bestehende Auswahlregeln erhalten; keine zusätzliche Netzabfrage, kein dauerhafter Topologiecache, keine Änderung an Entitäten, Sensorattributen oder Karten. Nicht-Mapping-Mesh-Einträge werden wie in der Hauptprojektion auch beim Uplink-Index ignoriert. Drei Regressionstests für einmaliges Durchlaufen der Quelllisten, FDB-/Mesh-Mehrdeutigkeit und LLDP/WLAN-Regeln. CI und HA-Praxismessung offen. Gemeinsame Wiederverwendung des vollständigen Verbindungsviews zwischen beiden Batches bleibt ein separater Schritt.

## 08.12.2026 – Performance: WLAN-Quellenindex

- PR #111 nach erfolgreicher CI, bestätigter Network-Center-Sichtprüfung und Vergleichsprofil in develop gemergt (5c1f63e9). Gemeldete Eigenzeit eigener Dateien 3,555799 → 2,640579 s, connection_details.py 0,593776 → 0,036059 s, MAC-Normalisierungen 512204 → 82098 bei unverändert 1296 Verbindungsprojektionen. Kein Gesamt-CPU-Nachweis.
- Separater Branch `feature/wlan-signal-source-index`: einmaliger IP-Eigentümerindex pro Network-Center-Build und erfolgreichem Network-Health-Build statt erneuter Hostlistensuche pro WLAN-Gerät. Exakte Hostkeys, IP-Gleichheit einschließlich IPv6, doppelte IPs bleiben mehrdeutig. AVM-Aliasauflösung, Quellenauswahl, 660-s-Aktualitätsgrenze, 0-%-Schutz, Fallbacks und Rohwerte unverändert. Kein persistenter Cache, kein neues Polling, keine Änderung an Entitäten oder Karten-JS. Drei Regressionstests zur IP-Eindeutigkeit, einmaliger IP-Umwandlung und Aktualität. CI und praktische Prüfung ausstehend.

## 08.12.2026 – Performance: Geräte-Detailbeobachtungen

- WLAN-Quellenindex PR #112 nach CI, HA-Sichtprüfung (Network Center und Network Health) und Vergleichsprofil in develop gemergt (7fb73bfc). Gemeldete IP-Adressprüfungen im Gesamtprozess 112368 → 3789; select_wlan_signal Eigenzeit 184,9 → 52,1 ms, Index 7,9 ms. Gesamte Eigenzeit eigener Dateien 2,640579 → 2,634974 s bei höherer SNMP/RMON-Arbeitslast; keine Gesamt-CPU-Aussage.
- Separater Branch `feature/device-detail-link-index`: Mesh- und LLDP-Rohbeobachtungen einmal vor dem Aufbau der Geräte-Detailmodelle nach Endpunkt gruppieren. Bestehende Adapter und deren Reihenfolge, Duplikate, Rohwerte, Zeitstempel, exakter Mesh-Abgleich und normalisierter LLDP-Abgleich bleiben erhalten. Nur lokaler Batch-Index, keine dauerhafte Speicherung, keine neuen Abfragen, keine Entitäts- oder Topologieänderung. Zwei Regressionstests (Vollscan-Gleichheit einschließlich ungewöhnlicher Beobachtungen und einmaliger Durchlauf). CI und HA-Praxismessung offen. Wiederverwendung der WLAN-Views separat prüfen; keine Änderung ihrer Publikationsreihenfolge.

## 08.12.2026 – Performance: vorhandene WLAN-Ansichten wiederverwenden

- PR #113 nach erfolgreicher CI, bestätigten LAN-/WLAN-Gerätedetails, Profiler- und Scheduler-Prüfung in develop gemergt (8375b600). Gemeldete Mesh/LLDP-Eigenzeit inkl. Index 47,54 → 6,93 ms; Gesamt-Eigenzeit 2,634974 → 2,715764 s bei abweichender Last. Scheduler 1343,88 s: 145/145 gestartete Aufträge erfolgreich, keine abgelaufenen/überfälligen/blockierten Aufträge, 18,37 % Auslastung, max. 30,21/45 s, ein verpasstes RMON-Intervall. Kein Langzeit- oder Gesamt-CPU-Nachweis.
- Separater Branch `feature/reuse-published-wlan-views`: Network Center nutzt bereits veröffentlichte WLAN-Rohzeilen, Metadaten und bei TR-064 active=True auch Metriken. Nur bei erfolgreichem Coordinator-Update und identischen Host-/Detail-/Mesh-Eingabeobjekten; fehlende Ansichten, fehlgeschlagene Updates, abweichende Snapshot-Identität und normalisierungsbedürftige Hostkeys behalten den bisherigen Projektionspfad. Bei unabhängig aufgelöstem Online-Status und raw active != True Metriken wie bisher aus Rohzeilen berechnen. Signalbewertung/Aktualität weiterhin pro Veröffentlichung; keine Änderung an Health, Sensoren, Rohwerten, Topologieregeln oder Polling. Vorhandener WLAN-Cache hält Referenzen auf genau einen veröffentlichten Eingabestand, keine zusätzliche dauerhafte Kopie. Sechs Regressionstests zu vollständiger Ausgabe-Gleichheit, Statusabweichungen, Snapshot-Identität, fehlgeschlagenem Aufbau, Hostkeys, Publikationsübergabe und Update-Erfolg. CI/Praxismessung offen.

## 08.12.2026 – Recorder: WLAN-Rohdiagnose separat betrachten

- Read-only HA SQLite measurement: 63,009 state rows in one hour, 14,641 matching Network Insight sensor prefix (23.24%; other renamed entities not counted). Separate rolling-hour query of distinct attribute IDs for MAC host-status sensors: `wlan_details` 2,789 occurrences, approx. 12.985 MiB of values, `connection_details` 3.042 MiB, `ha_registry` 2.214 MiB. Not physical SQLite space or write I/O; no guaranteed reduction in state row counts.
- Isolated `feature/recorder-wlan-diagnostics`: only `FritzBoxHostStatusSensor._unrecorded_attributes = frozenset({"wlan_details"})`. Live attributes remain unchanged; new historical raw WLAN rows excluded, dedicated WLAN sensors, topology, status, Health, RMON, other attributes and scheduler unchanged. Existing history not actively deleted; normal retention still applies. Built-in card sources checked; custom user dashboards/templates and historical attribute consumers cannot be verified remotely. Regression tests guard exact exclusion and unchanged live projection; CI and actual Recorder measurement pending. No database or Recorder config edits.

## 08.12.2026 – Recorder: Registry-Rohdiagnose separat betrachten

- PR #115 nach erfolgreicher CI und HA-Praxismessung in develop gemergt (18b9e32f); beide Develop-Validierungen erfolgreich (48042143700, 48042143804). T65Plus: 33 aktuelle WLAN-Beobachtungen inklusive Quellen und Zeitstempeln vorhanden. SQL: 3960 MAC-Gerätestatus-Einträge in einer Stunde, davon 0 mit `wlan_details`. Ausgangswert 12.985 MiB WLAN-Attributinhalte/Stunde. Keine gemessene physische DB-Größen- oder I/O-Ersparnis.
- Separater Branch `feature/recorder-registry-diagnostics`: Erweiterung ausschließlich um `ha_registry` und `registry_identity_sources` am Gerätestatussensor. Gemessene Ausgangswerte nach #115: 2.297 + 0.762 = 3.059 MiB/Stunde, rechnerisch 73.416 MiB/Tag bei gleicher Last. Aktuelle Rohdaten, Identitätsauflösung, einzelne Hersteller-/Modell-/Versions-/Seriennummernattribute, `connection_details`, alle anderen Attribute, Entitäten, Karten, Scheduler und Recorder-Konfiguration unverändert. Historische Registry-Rohdaten werden künftig nicht neu aufgezeichnet; normale Aufbewahrung alter Daten unverändert. Eigene historische Verbraucher nicht überprüfbar. Vorhandene Regressionstests auf exakt drei Ausschlüsse sowie aktuelle Registry-Rohdaten, Herkunft und eigenständige Identitätsattribute erweitert. CI und HA-Praxismessung offen.


## 08.12.2026 – Holografische Netzwerkkarte

- Ausgangsbasis develop 91e77ecf: PR #116 gemergt, Validate 48056489295 und HACS 48056489143 erfolgreich. Recorder- und Performance-Optimierungen #110–#116 abgeschlossen auf develop; keine erneuten Merges erforderlich.
- Separater Branch feature/network-map-holographic-layout: optionaler Kartenmodus map_layout=holographic, klassisch bleibt Standard. Generische isometrische Inline-SVG-Symbole, Status aus vorhandenen Backend-Werten, Raster und Glow einzeln abschaltbar, bestehende Verbindungsanimationen und reduced-motion-Regel. Gleiche Knoten, Layout-Zeilen, Verbindungen, Zoom und Detailnavigation; keine Backend-, Entitäts-, Recorder-, SNMP- oder Topologieänderung. Animationen sind dekorativ, keine Verkehrsmessung; verkehrsabhängige Animation separat offen. DE/EN-Editor und Regressionen. CI und reale HA-Sichtprüfung ausstehend.

- Praxistest erste Version: neue Editor-Auswahl nach Versionsparameter der bestehenden Ressource sichtbar; Nutzer bestätigt SG3428 → TL-SG1024DE korrekt. Zweite rein visuelle Stufe: größere generische Geräte-SVGs oberhalb der Informationsflächen, elliptische Plattformen, perspektivischer Boden, höherer Knotenbereich ausschließlich im holografischen Modus; gleiche Backend-Zeilen, Verbindungen und Detailnavigation. Keine modellbezogene Zuordnung, statische symbolische WLAN-Wellen/Ports, keine erfundenen Messwerte. Bestehende Effektschalter bleiben. Regression um Geometrie und SVG ergänzt; CI/Praxistest erneut offen.

- Zweiter HA-Sichttest: Layout und Detailnavigation sichtbar; dunkelblaue Außenflächen und drahtmodellartige Symbole. Ursache im Frontend identifiziert: Inline-Palettenfarbe mit !important überschreibt transparente Knoten; generischer SVG-Pfadselektor überschreibt Füllungen und Konturen der Geräte-SVGs. Palette nur auf klassische Knoten, Kantenselektoren auf direktes Verbindungs-SVG begrenzt. Statuspunkt am Namen, breitere Plattformen und kompaktere holografische Geometrie, klassische Ansicht unverändert. Regressionen ergänzt; erneute CI/Sichtprüfung offen. Plattform-Anschlussführung und differenzierte Endgerätesymbole separat offen. Keine Backend-Änderung.

- Dritter HA-Sichttest: transparente Symbole, plastische Füllungen und kompakte Übersicht bestätigt. Auf Nutzerwunsch vier separat schaltbare Informationsbereiche nur in holografischer Gesamtübersicht: Legende (bestätigt/gemeldet, nicht LAN/WLAN gleichsetzen), Netzwerkstatus, Netzwerkübersicht und Verkehr. Bestehende Network-Center-Publikation enthält Geräte-Online-Zustand und Zähler, aber keine Internetverfügbarkeit, SNMP-/AVM-Aktualisierungsergebnisse oder gemessenen Gesamtverkehr. Fehlende Werte ausdrücklich unbekannt bzw. Gedankenstrich; Router-/Repeater-/Switch-Erreichbarkeit nur aus veröffentlichtem Online-Status, keine neuen Abfragen/Backend-Änderungen. Kein Frontend-Ableiten von Durchsatz aus Linkraten. DE/EN, Regressionen für Schalter und unbekannte Werte; CI und HA-Sichtprüfung offen. Echte Quellen-/Verkehrsdiagnose erfordert separate abgestimmte Datenanbindung. Plattformanschlüsse und individuelle Endgerätesymbole weiterhin offen.

- HA-Sichttest Informationsbereiche: neue JS-Datei aktiv, jedoch alte separat gecachte Übersetzungsmodule (interne Schlüssel sichtbar); Panels ober-/unterhalb beanspruchen zu viel Platz. Kartenimports mit expliziter Modulversion, Test-Harness löst Dateipfad ohne Query auf. Holografische Übersicht erhält optionalen gemeinsamen Rahmen: bei ausreichender sichtbarer Fläche und 100 % Zoom, ohne Überschneidung der gemessenen Panels mit Knoten und nur im seitlichen Freiraum erster/letzter Ebene, Panels als Eck-Overlays; sonst weiterhin normale Anordnung. Keine Backend- oder Topologieänderung. CI und reale HA-Prüfung ausstehend; optische Linienführung und Endgerätesymbole weiterhin offen.

- CI zu 79faf31b: HACS erfolgreich, Validate 799/800 Tests erfolgreich; ein Regressionstest prüfte den bereits vom Node-Test-Harness ersetzten Import. Prüfung auf unveränderten Dateiquelltext für beide versionierten Übersetzungsimports korrigiert. Keine Änderung am Laufzeitcode. Erneute CI ausstehend.

- HA-Sichttest 121: Übersetzungen korrekt; Eckbereiche weiterhin im normalen Fluss. Ursache: _placeHolographicPanels wurde entgegen dem Plan nicht aus _fitMap aufgerufen. Aufruf ergänzt, Messung im tatsächlichen Overlay-Modus statt gestreckter Flex-Elemente, zoomabhängige Kollisionsprüfung, kompakte einspaltige Status-/Legendenbereiche und Textumbruch. Regression für Aufruf und breite/schmale Anordnung ergänzt. CI und HA-Sichtprüfung ausstehend; keine Backendänderung.

- 09.12.2026: Morgenkontrolle Nutzer: Scheduler 33340 s, 3444/3444 gestartete Aufträge erfolgreich, 22 abgelaufen, 2 verworfen, 2 verpasste RMON-Ticks, 15,97 % Auslastung, max. 30,41/45 s, keine Blockade/Warteschlange. Health 7/7 Komponenten, 54/54 WLAN-Messwerte, 0 aktuelle Warnungen, 8 behoben, keine Konflikte, 0/12 Portfehler, 0/38 Stabilitätswarnungen, 0/14 hohe RMON-Last. Recorder letzte Stunde 6216 Statuszeilen, alle drei ausgeschlossenen Attribute 0; DB 2680690 Seiten à 4096 B, 83687 frei, Datenträger 22,5 GiB verfügbar. Protokoll 08:06–08:18 ohne direkten FNI-Fehler, bekannte PySNMP-Warnung, fremder Technitium-DHCP-Fehler. Keine Backendänderung. HA-Sichttest f10f22c2: vier Eckbereiche und Übersetzungen korrekt, keine sichtbaren Scrollbalken. TL-SG1024DE vorübergehend nicht als Komponente, danach ohne Zuordnung, anschließend wieder korrekt unter SG3428; Ursache nicht bestätigt, keine Topologieänderung. Nutzer legt für holografische Linien LAN/WLAN statt Evidenzstil fest: ausschließlich publiziertes edge.medium lan/wlan, unbekannt/fehlend keine Linie (auch Detailansicht/Animation), Evidenz im Tooltip erhalten, kein Rückschluss aus Gerätetyp oder Bestätigungsflag. Classic unverändert. DE/EN, versionierte Imports, Regressionen und Setup-Doku ergänzt. CI und HA-Praxistest offen; Plattformanschlüsse und individuelle Symbole separat.

- HA-Sichttest 123: LAN/WLAN-Unterscheidung und Legende bestätigt; 7 Komponenten, TL-SG1024DE korrekt als LAN unter SG3428. Nächster isolierter Frontend-Schritt: vorhandene Linienpfade in holografischem Modus bis an Ellipsenränder verlängert. SVG getScreenCTM nach Layout berücksichtigt tatsächliche Symbolposition, Beschriftungshöhe und Zoom; bei fehlender Geometrie bisheriger Pfad. Keine Änderung an Kanten, Medium, Evidenz, Backend oder Classic. Regression für Koordinatentransformation, Endpunkte und Fallback ergänzt. CI und reale Sichtprüfung ausstehend; individuelle Symbole/Status-/Verkehrsquellen separat.

## 09.12.2026 – Fehlender TR-064-Interface-Typ bei bestehender LAN-Evidenz

- Isolierter Branch `fix/missing-interface-lan-evidence` auf develop 91e77ecf. Zwei HA-Beobachtungen desselben Geräts: ICMP online, identische gemeldete Mesh-LAN-Verbindung und zwei FDB-Reachability-Einträge; TR-064 active=false/interface_type=null führte zu unknown und AVM-Router-Zuordnung, active=true/Ethernet zu lan und SG3428. Codeprüfung: FDB-Verfeinerung ist an kind==lan gebunden. Erster Commit ausschließlich anonymisierter Regressionstest mit rekonstruierter, minimaler Router-Port-Evidenz und Dokumentation; soll vor Fix fehlschlagen. Keine Laufzeitänderung, kein Merge oder Release. Vollständiger interner Snapshot nicht vorliegend.

- CI des Reproduktionscommits af2b582: 801 Tests, ausschließlich neuer Regressionstest fehlgeschlagen (unknown/AVM statt lan/FDB); HACS erfolgreich. Minimaler Fix ausschließlich in connection_details: fehlender Interface-Typ darf bestehende Verfeinerung nur bei genau einem aktiven Mesh-LAN-Link ohne aktiven Medienkonflikt durchlaufen. LAN wird erst nach erfolgreicher eindeutiger bisheriger AVM/FDB-Verfeinerung veröffentlicht. Explizite Interface-Typen, Prioritäten, physische Bestätigung und Rohdaten unverändert. Negativtests für fehlende/mehrdeutige Evidenz, WLAN und andere explizite Medien ergänzt. CI und HA-Praxistest ausstehend.

- 09.12.2026: HA-Praxistest Fix bcb5c4da bestätigt (09:38:10 UTC: TR-064 inactive/interface_type=null, ICMP mit verifizierter MAC online, connection_type=lan, SG3428 Port 1/0/2, FDB-Evidenz, keine physische Bestätigung). Nutzer meldet stabile Zuordnung, Diagnoseautomation wiederholt ausgelöst. Validate/HACS grün; PR #118 nach ausdrücklicher Freigabe nach develop gemergt. Fix-Release hatte ältere Kartenressourcen ersetzt; develop in Feature-Branch #117 zusammengeführt, beide Dokumentationsverläufe erhalten. Keine zusätzlichen Laufzeitänderungen. Kombinierte CI und HA-Sichtprüfung ausstehend; main bleibt unverändert.

## Verbindliche Release- und Teststand-Regeln (Nutzerentscheidung 09.12.2026)

Anlass: Das isolierte Fix-Release #118 enthielt nicht die bereits getestete holografische Karte aus #117. Die Installation eines vollständigen Integrationspakets ersetzte deren Ressourcen. Das darf sich nicht wiederholen. Die folgenden Regeln sind dauerhaft, nicht nur für diese beiden Branches, anzuwenden:

1. Vor jedem Testrelease den tatsächlich installierten Release-Tag/Commit und den vereinbarten aktuellen Teststand feststellen. Ist der Stand nicht sicher bekannt, keine Installationsfreigabe erteilen, bis er geklärt ist.
2. Kandidaten-Commit gegen den installierten Stand vergleichen (Commit-Historie, Dateidiff, Funktionsumfang). Alle bereits getesteten und vereinbarten Funktionen, Konfigurationen, Entitäten und Ressourcen müssen erhalten bleiben; beabsichtigte Rücknahmen nur nach ausdrücklicher Nutzerfreigabe.
3. Fix- und Feature-Branches bleiben für isolierte Entwicklung und Regressionstests erlaubt. Für eine Installation auf dem HA-Testsystem den Fix mit dem aktuellen vollständigen Teststand zusammenführen, statt ein älteres isoliertes Paket zu installieren. Nicht ungeprüft andere Features oder main/develop verändern.
4. Backend, Frontend, Übersetzungen, Hilfen, Ressourcen, Konfigurationsschema und Paketinhalt gemeinsam kontrollieren. Versionierte Ressourcen und Imports auf Konsistenz prüfen. Keine Vermischung nicht zueinander passender Dateien.
5. Vor Freigabe des exakten kombinierten Commits alle relevanten Regressionstests, Validate und HACS Validation erfolgreich abschließen. Grüne CI allein genügt nicht: Funktionsumfang und vollständigen Release-Inhalt ebenfalls prüfen; danach gezielter HA-Praxistest. Keine Freigabe bei fehlender Evidenz, unerwartetem Verlust oder ungeklärtem Konflikt.
6. Bei jeder Installationsanweisung Branch, exakten Commit/Release, enthaltene Änderungen, erhaltene Funktionen und offene Prüfungen ausdrücklich nennen. Vorherigen vollständigen Teststand als Rückfalloption erhalten. Stabile Releases/main nur nach gesonderter Freigabe ändern.

Ziel: Ein konsistenter vollständiger HA-Teststand ohne unbeabsichtigte Funktionsrückschritte. Diese Regeln sind vor jeder weiteren Release-Empfehlung anzuwenden, auch in neuen Chats.

- 09.12.2026: Nutzer meldet vermeintlich alte holografische Darstellung auf Tablet und anderem Monitor desselben PCs; Screenshots zeigen neue LAN/WLAN-Linien, aber normal-flow-Fallback und stark verkleinerte Kartenfläche. Code: starre 1100px-Grenze, initial 100% Zoom. Isolierter Frontend-Schritt auf kombiniertem Teststand e0cfd762 (LAN-Fix vorhanden): automatische Einpassung beim Öffnen der holografischen Übersicht, geometrische Kollisionsprüfung ohne feste Breite, zusätzliche Panel-Kollisionsprüfung, kompakte native aufklappbare Informationsfelder bei Platzmangel. Optionalität, Inhalte, Classic und Backend unverändert. Tests für breite/kleine Fläche und Rückwechsel ergänzt; CI/realer Browser- und HA-Sichttest ausstehend. Tatsächlich installierter Tag noch nicht exakt bestätigt; keine Installationsfreigabe bis vollständiger Vergleich und erfolgreiche Validierung.

- 09.12.2026: Nutzer-Sichttest responsiver Stand 15a8a831 (veröffentlicht als 0.6.0-dev.2364, tatsächlich installierter Tag noch nicht ausdrücklich bestätigt): große Karte korrekt, kompakte Variante vollständig eingepasst, aber breite Leisten und offene Popups optisch störend. TL-SG1024DE in beiden Screenshots korrekt hinter SG3428. Feinschliff ausschließlich kompakter Modus: vier kleine Eck-Bedienelemente statt Vollbreitenleisten, begrenzte Popups, native exklusive Details-Gruppe je Karteninstanz nur im kompakten Modus, normale Vollansicht und automatische Einpassung erhalten. Keine Backend-/Topologieänderungen. Frontend-Regressionen und Setup-Doku angepasst; CI und realer Sichttest offen. Keine Installationsfreigabe ohne Prüfung des installierten Tags und kombinierte Validierung.

- 09.12.2026: Nutzerentscheidung: keine exklusive Öffnungsbeschränkung der kompakten holografischen Informationsfelder. Native Details-Namensgruppierung aus 32bf6394 entfernt; unabhängiges Öffnen/Schließen aller vier Felder, bestehender Erhalt des Öffnungszustands bei Aktualisierungen unverändert. Regression prüft zwei gleichzeitig offene Felder, unabhängiges Schließen, alle vier offen und Refits. Eckpositionen, Popup-Begrenzung, Vollansicht, Auto-Fit und Backend unverändert. Bei mehreren geöffneten Feldern sind auf kleinen Bildschirmen Überlagerungen möglich; reale Sichtprüfung offen. CI ausstehend; installierter Release-Tag noch nicht ausdrücklich bestätigt.

- 09.12.2026: Nutzer-Sichttest responsiver Karte bestätigt: große und kompakte Darstellung ohne sichtbare Scrollbalken, mehrere Informationsfelder bleiben offen. Screenshots zeigen TL-SG1024DE einmal nicht als eigene Komponente, später korrekt hinter SG3428; Ursache separat zu untersuchen, keine Backendänderung. Nutzer meldet Twitch-Ruckeln in Vivaldi bei gleichzeitig geöffneter Netzwerkkarte auf zweitem Monitor; bei deaktivierter Linienanimation läuft Stream störungsfrei. Erste isolierte Performance-Maßnahme auf vollständigem Kartenstand 37ecf6e1 (Release 0.6.0-dev.2369 verfügbar; installierter Tag noch nicht ausdrücklich bestätigt): SVG-Drop-Shadow nur auf statischen Pfaden, animierte Pulse ohne Filter. Animation, statischer Glow, übriges Design, Responsive, Classic und Backend unverändert. Regression prüft Filter-Selektor. CI und realer Twitch-A/B-Test ausstehend; Wirkung noch nicht gemessen.

- 09.12.2026: Nutzer meldet weiterhin Twitch-Ruckeln mit animierten Linien nach Filter-Optimierung 445fc702 (Release 0.6.0-dev.2372 verfügbar; installierter Tag nicht explizit bestätigt). Zweiter isolierter Schritt: nur holografischer Modus ersetzt animierte SVG-stroke-dashoffset-Pfade durch kleine HTML-Lichtimpulse per CSS offset-path/offset-distance auf denselben Pfaden, inklusive Plattformanschlüssen; 4s linear, je Verbindung ein Impuls, versetzter Start, LAN/WLAN-Farbe. Keine JS-Animationsschleife, kein Filter auf Impulsen, Pfad-Updates nur bei Geometrieänderung. Bei fehlender Motion-Path-Unterstützung/reduced motion nur statische Linien. Classic-Animation, übriges Design, Responsive, Backend unverändert. CI und realer Twitch-Test offen; Compositing/GPU-Verbesserung nicht garantiert oder gemessen.

- 09.12.2026: Nutzer bestätigt anhaltendes Twitch-Ruckeln mit CSS-Motion-Path. Nächster isolierter Frontend-Schritt auf 0eb08200 (Release 0.6.0-dev.2375 verfügbar, installierter Tag noch nicht ausdrücklich bestätigt): holografische HTML-Impulse verwenden vorberechnete SVG-Pfadpositionen, 120 diskrete Transform-Schritte in 4 s (30 Positionsänderungen/s), Web Animations API ohne JS-Frame-Loop, keine laufenden Layout-Abfragen. Nur bei geändertem Pfad neu vorbereiten, bei Kartenabbau abbrechen, bei verborgenem Dokument/reduced motion pausieren. Classic, statische Pfade, Topologie, Backend, Eckfelder und Responsive unverändert. Browser darf intern häufiger rendern; 30 Schritte/s sind keine garantierte Browser-FPS-Grenze. Regression prüft Stichproben, Schrittzahl, Wiederverwendung und Abbruch. CI und realer A/B-Test ausstehend.

- 09.12.2026: Nutzer bestätigt Gegenproben in Vivaldi: Animation an/Glow aus bislang flüssig; Animation aus/Glow an flüssig; Kombination ruckelt. Auf 0c2f3341 ausschließlich holografische Leuchteffekte geändert: beide Icon-Drop-Shadow-Regeln und statischer SVG-Pfadfilter entfernt; statische transparente Ellipsen und Konturen an Icons/Plattformen, zwei breite transparente Halo-Pfade je bekannter LAN-/WLAN-Verbindung, eigene Halo-Pfadindizes und Geometrieaktualisierung ohne Einfluss auf Motion-Sampling. Keine Filter, keine zusätzliche Animation. Bestehende Transform-Animation, Classic, Backend, Topologie, responsive Darstellung unverändert. Optische Annäherung durch gestufte Transparenz statt Blur; keine exakte Pixelgleichheit. Regression prüft Filterfreiheit und Glow-Option, CI/Sichttest und Twitch-A/B-Test offen. Installierter Tag nicht ausdrücklich bestätigt.

- 10.12.2026: Nutzer bestätigt installierten Stand 0.6.0-dev.2381 (4be4312a), Twitch flüssig bei sämtlichen Effekten, HA-Tab 15,0 % CPU gegenüber vorher 61,5 % mit Animation (Momentaufnahmen, unterschiedliche Twitch-Tabs); Performance vorläufig erfolgreich abgeschlossen. PR #117 nach develop gemergt (20817494), Dateibaum identisch, Validate/HACS erfolgreich. Neuer isolierter Schritt auf develop: holografische Komponenten-Detailansicht beim Öffnen automatisch einpassen (manueller Zoom weiterhin möglich); sichtbare gemeinsame Pfadabschnitte je LAN/WLAN mittels Intervallvereinigung nur einmal zeichnen, getrennte Originalpfade für Tooltips und unveränderte Transform-Lichtimpulse erhalten. Keine Änderung der Backend-Kanten, Gesamtübersicht, Classic oder Performance-Technik. Bei gemischten Medien bleiben beide Stilarten erhalten; Auto-Fit kann bei vielen Geräten kleine Schrift verursachen. Regression für Pfadvereinigung, unbekannte Medien, Tooltip und Auto-Fit ergänzt. CI und realer Sichttest offen; keine neue Installationsfreigabe.

- 10.12.2026: Nutzer-Sichttest auf Detail-Fix b10e4a0b (veröffentlicht als 0.6.0-dev.2385, tatsächlich installierter Tag noch explizit zu bestätigen): alle 24 Endgeräte sichtbar bei 62 %, gemeinsame senkrechte Linie gleichmäßig, Twitch flüssig. Nächster isolierter Schritt auf demselben Branch: holografische Detailgeometrie bewertet ausgewogene gerade Spaltenzahlen innerhalb der verfügbaren Breite, anhand effektiver Schriftgröße nach Einpassung und horizontaler Flächennutzung. Keine feste Sechs-Spalten-Obergrenze; zentrale Gasse und Reihenfolge bleiben erhalten. Beispiel 1730 x 650 mit 24 Geräten: 3 Reihen à 8 in Geometrietest vorgesehen. Classic, Übersicht, Pfadvereinigung, Animation, Backend unverändert. CI und realer Sichttest ausstehend; keine Installationsfreigabe.

- 10.12.2026: Nutzer-Sichttest von 0.6.0-dev.2388 (fbe8f53d): FRITZ!Box 7560 mit allen 24 Endgeräten in 3 Reihen à 8 vollständig sichtbar, Auto-Fit 78 % statt zuvor 62 %, kein Scrollbalken, gemeinsame Verbindungslinie gleichmäßig. Twitch laut Nutzer ohne Ruckeln. Detail-Fit, Pfadvereinigung und dynamische Spaltenwahl erfolgreich im Nutzer-Praxistest; Validate und HACS Validation erfolgreich. PR #119 nach develop gemergt (935e3ff5), vollständiger Git-Dateibaum beim Merge identisch mit validiertem Release-Quellstand. Keine weiteren Änderungen an Animation, Glow, Geometrie, Backend oder Entitäten; nächstes eigenständiges Thema: individuelle Endgerätesymbole. Tatsächlich installierte Version vor nächster Freigabe nochmals explizit bestätigen. main unverändert.

- 10.12.2026: Verbindliche Vorgabe für individuelle Endgerätesymbole: keine neuen Entitäten, keine zusätzlichen Recorder-/Sensorattribute für reine Kartenoptik, keine zusätzlichen Netzwerkabfragen, keine hartcodierten Gerätenamen/Modelle/MACs. Bestehende Geräte-/Entitätsregistrierung und bereits vorliegende Identitätsevidenz wiederverwenden. Vorprüfung: discovery/ha_registry.py liest MAC-basierte Geräteidentität und Integrationsdomänen, aber bislang keine Entitäts-Geräteklassen; network_center_publication.py erzeugt bereits eine gemeinsame gecachte WebSocket-Projektion pro Coordinator-Update, network_center_view.py trennt Netzwerkrolle kind/device_type und Identität. Funktionale Gerätekategorie ausschließlich im Backend aus belastbaren Registry-Informationen bestimmen, getrennt von der Netzwerkrolle; falls erforderlich nur ein kompaktes optionales Feld in der bestehenden WebSocket-Projektion, nicht in Coordinator-Hosts, Sensorattributen oder persistenter Diagnose. Registry-Index einmalig pro geeigneter Aktualisierung erstellen/wiederverwenden, nicht pro Gerät oder Abonnent; keine HA-Zustandsabfragen in der Karte. Eigene generische Einträge und mehrdeutige/konfligierende Evidenz konservativ behandeln; keine Übertragung von Zubehör-/Kindgeräteklassen auf Eltern ohne belastbare Zuordnung. Unbekannte Kategorie neutrales Symbol, Karte rendert nur Backend-Ergebnis. Bestehende Entitäten, Topologie, Classic, Layout und Performance unverändert. Implementierung noch nicht begonnen; genaue Registry-API, Evidenzregeln, Cache-Invalidierung und Tests vor Umsetzung prüfen.

- 11.12.2026: Individuelle Endgerätesymbole vorerst zurückgestellt (PR #120 nicht Bestandteil dieses Branches; Nutzer äußerte Zweifel am Aufwand/Nutzen). Priorität Netzwerkstatus. Isolierter Branch feature/holographic-network-status auf vollständigem getesteten develop 4a0d234e, ohne experimentelle Geräteklassifizierung. Erste Stufe: SNMP-/AVM-Status aus bestehenden RefreshDiagnostics und zentraler Freshness-Policy, kompakte WebSocket-Projektion, keine neuen Entitäten/Attribute/Abfragen oder Topologie-/Geometrieänderungen. Alle aktivierten SNMP-Ziele berücksichtigen, fehlende Daten nicht als Erfolg werten; letzte erfolgreiche Zeit nur bei vollständiger Evidenz (ältester SNMP-Zielzeitpunkt). Fehler, veraltete, laufende, teilweise und unbekannte Daten unterscheiden; DE/EN, lokaler Zeit-Tooltip. Internet bleibt bewusst unbekannt bis WAN-Status separat geprüft. Tests ergänzt, CI/Praxistest offen; installierte 2394 enthält experimentelle Klassifizierung, Wechsel auf 2388-basierte Linie vor Test explizit kommunizieren; main unverändert.

- 11.12.2026: Nutzer-Praxistest der SNMP-/AVM-Statusanzeige (2397-Quellstand 456be50b): AVM aktuell, SNMP teilweise; echte Diagnose 06:06 UTC zeigt 3 erfolgreiche SNMP-Ziele und 1 no_response (RequestTimedOut, system_oids). Bewertungslogik bestätigt. Erweiterung auf demselben Branch: Anzahl frischer erfolgreicher Ziele / aktivierte konfigurierte Ziele, Tooltip mit Namen (MAC als Fallback), Status und no_response sowie vorhandener Zeitangabe. Backend liefert kompaktes WebSocket-Modell; keine zusätzlichen Sensorattribute, Abfragen, Entitäten, Änderungen an Geometrie oder Statusbewertung. DE/EN, Regressionen ergänzt. CI und Praxistest der Erweiterung offen, tatsächlichen installierten Tag vor Freigabe bestätigen.

- 11.12.2026: SNMP-Zählung/Tooltip aus 2400-Quellstand e627c7c7 im Nutzer-Praxistest erfolgreich (3/4, Laserdrucker erfolgreich, Brother-Scanner Timeout, EN korrekt). Nächster isolierter Schritt auf demselben Branch: WAN-Verbindungsstatus aus bereits für Uptime abgefragtem GetStatusInfo (WANIPConnection, vorhandener WANPPPConnection-Fallback), keine neuen TR-064-Aufrufe oder FIELDS/Sensoren. Widersprüchliche/unbekannte Antworten nicht als Verbindung werten; Zeitstempel im Router-Metrik-Coordinator nur für aktuelle Beobachtung, bestehende 60s-Periode/Freshness-Toleranz, fehlende/fehlgeschlagene Messung neutral, veraltete gelb. WebSocket-Projektion auf bestehendem Kartenpublikationszyklus, keine neue Subscription/Polling. DE/EN Label WAN-Verbindung statt Internetverbindung; keine Aussage über tatsächliche Internet-Erreichbarkeit. Regressionen ergänzt; CI/Praxistest offen, installierten Tag vor Freigabe bestätigen. Netzwerkverkehr weiterhin offen.

- 11.12.2026: WAN-Verbindungsanzeige 2403-Quellstand 06e09677 im Nutzer-Sichttest erfolgreich (Verbunden, übrige Netzwerkstatuswerte erhalten); Fehler-/Verbindungswechsel real noch nicht getestet. Letztes bisher leeres Overlay auf demselben Branch angebunden: WAN-Datenverkehr aus bereits vorhandenen Router-Metriken download_rate/upload_rate (GetAddonInfos, B/s), Backend-Konvertierung ×8/1e6 zu Mbit/s, getrennte Frischezeit für Raten im Router-Metrik-Coordinator; fehlende/ungültige/veraltete Raten neutral (—), gemessene Null bleibt 0.00, Teilwerte möglich. Keine LAN-Port-Summierung, keine neuen Abfragen/Entitäten/Sensorattribute, keine Änderung der Topologie, SNMP-/AVM-/WAN-Statuslogik oder Kartengeometrie. Bestehender Kartenpublikationszyklus, lokale Zahlenformatierung, DE/EN, Regressionen ergänzt. CI und Praxistest offen; installierten Tag vor Freigabe bestätigen.

- 11.12.2026: Validate für 9aae05fe meldete 808 Tests, 1 Frontend-Testfehler; HACS Validation erfolgreich. Veraltete Assertion auf bisherigen Platzhaltertext der WAN-Datenverkehrsanzeige durch Assertion auf neuen Messhinweis und fehlende RX/TX-Werte (—) ersetzt; neue Messwert-/Stale-Tests bleiben erhalten. Keine Änderung am Laufzeitcode. Erneute CI ausstehend.

- 11.12.2026: Nutzer-Praxistest 2408-Quellstand 5783cdd9: WAN-Raten fehlen, TR-064 GetAddonInfos liefert 401 Invalid Action. PowerShell-Lesetest bestätigt GetCommonLinkProperties liefert 20 RX-/TX-Byte/s-Werte, identisch mit OnlineMonitor, sowie unveränderte Link-Maximalraten und gültige kumulative Bytezähler. AVM WANCommonInterfaceConfig SCPD v20 S.5 bestätigt Einheit B/s. Primärquelle nun bestehende GetCommonLinkProperties-Antwort; streng validierter arithmetischer Mittelwert, auf ganze B/s gerundet, unabhängig von Reihenfolge und Länge; ungültige Serien werden nicht teilweise ausgewertet. Alte GetAddonInfos-Quelle bleibt nur für fehlende Richtungen als kompatibler Fallback, bei beiden gültigen Serien entfällt der alte Aufruf vollständig. Keine zusätzliche Abfrage, unveränderte FIELDS-Schlüssel/Einheiten/Entitätsidentitäten, keine neuen Attribute. Kartenhinweis DE/EN kennzeichnet gemittelte Messreihen; vorhandene WAN-Frische, SNMP/AVM, Geometrie, Animation bleiben unverändert. Regressionen mit realer Nutzer-Messreihe, Null, ungültigen Werten, Fallback und Abfragezahl. CI/Praxistest offen; installierten Tag vor Freigabe bestätigen.

- 11.12.2026: Nutzer-Praxistest des Funktionsstands 2b7248ba (validiertes Testrelease 0.6.0-dev.2411): WAN-Datenverkehr zeigt RX 0,76 / TX 0,14 Mbit/s, Werte aktualisieren sich, jedoch verzögert. Nutzer akzeptiert die Verzögerung ausdrücklich; keine Echtzeit-Anforderung. Optionale spätere Optimierung: Reihenfolge/Abtastintervall der AVM-Messreihe verifizieren, kürzere isolierte WAN-Abfrage (z. B. 10 s) und ereignisbasierte Veröffentlichung ohne zusätzliche Topologie-/SNMP-/RMON-Abfragen erwägen, Recorder-Last und Kartenperformance berücksichtigen; aktuell keine Umsetzung. Bestehende 60-s-Abfrage und Mittelwertbildung bleiben erhalten. PR #121 nach Nutzerfreigabe in develop gemergt, Merge 230f10056338daef4d1d63480e6e8470b7110c16; Merge-Tree identisch mit getestetem Quellstand 2b7248ba. Validate und HACS Validation des Quellstands erfolgreich. Kein Merge nach main, kein Stable-Release.

- 11.12.2026: Release-Vorprüfung abgeschlossen und develop 2827e737e05293d4d8cfe4a628dda1366dac24a8 für 0.6.0 eingefroren; Details und verbleibende Kandidatenprüfungen siehe RELEASE_CHECKLIST.md. Nur Manifest (0.6.0), Hilfe-URLs und Release-Dokumentation angepasst; kein neuer Funktionscode, PR #120 und schnellere WAN-Aktualisierung ausgeschlossen. Kein Merge nach main oder Veröffentlichung ohne weitere Freigabe.

- 11.12.2026: Release-Kandidat c488c68e (0.6.0) nach bestätigter Ausgangsversion dev.2411 manuell installiert, manifest 0.6.0 und Neustart bestätigt; Marketplace zeigt weiterhin zuletzt verwaltete dev.2411. 1131/1131 erfasste Zustände nicht unavailable, Karten Classic/Holographic, WAN, RMON, CPU/RAM, HA-Verlauf und Health-Verlauf im Sichttest bestätigt. Scheduler 67/67 gestartete Aufträge erfolgreich in 487 s, 21,39 % Auslastung, max 29,85/45 s, 1 abgelaufen, 2 verpasste RMON-Ticks, keine Blockade/Warteschlange. Recorder 560 Statuszeilen in 5 min, drei Ausschlüsse je 0; gefilterte Logs leer. Backup-Ausführung nicht bestätigt, exakte Registry-Differenz und Langzeittest nicht durchgeführt; Hilfe-Link-Klicktest nicht separat belegt. Nutzer genehmigt Merge nach main; Veröffentlichung separat. Siehe RELEASE_CHECKLIST.md.

- 11.12.2026: Stable 0.6.0 veröffentlicht (09:39:01 UTC), Tag/Main 2e871802f61eed92c2c2c178885897d39586f6c5, Validate und HACS auf main grün, manueller Release-Workflow 48755718887 grün, ZIP und Latest-Status verifiziert. Marketplace-Installation des veröffentlichten Pakets noch offen. Atomarer Rückmerge nach develop mit 0.7.0-dev.1 und develop-Hilfe-URLs; keine funktionalen Änderungen.

- 18.12.2026: Stable 0.7.0 nach Nutzerfreigabe veröffentlicht (19:27:33 UTC), Tag/Main 127a68cadbe12feab0ec26d0ac5843681ef45048, Validate und HACS Validation auf main grün, manueller Stable-Workflow 50371213781 grün. Neue Symbole in Classic/Holographic einschließlich π, neutrale Symbole bei fehlender Zuordnung; ausschließlich Backend-Darstellungsmetadaten, keine Änderungen an Topologie, Entitäten, Recorder oder Polling. Kandidat mit 1158 erfassten Entitäten (0 unavailable, 222 unknown nicht einzeln geprüft), 38/38 gestarteten Scheduler-Aufträgen erfolgreich, 21,01 % Auslastung und ohne Rückstau kurzzeitig getestet. Marktplatz zeigt 0.7.0 installiert, neue README/Screenshots und Stable-Badge; gefilterte Protokollausgabe nach angefordertem Neustart leer. Einzelheiten und Einschränkungen siehe RELEASE_CHECKLIST.md. Rückführung der stabilen Änderungen nach develop mit 0.8.0-dev.1 und develop-Hilfe-URLs, keine weiteren Funktionsänderungen; veröffentlichte Tags und main bleiben unverändert.
