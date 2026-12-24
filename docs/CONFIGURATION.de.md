# Konfiguration – FRITZ!Box Network Insight

[English](CONFIGURATION.md)

Öffne **Einstellungen → Geräte & Dienste → FRITZ!Box Network Insight → Konfigurieren**. Wähle den gewünschten Bereich und bestätige. Die grundlegende Erkennung über TR-064 funktioniert ohne zusätzliche Optionen. Die folgenden Bereiche erweitern sie; keine Option legt manuell eine Topologieverbindung fest.

## FRITZ!Box-Verbindung

Für die Einrichtung werden die lokale Adresse und ein für TR-064 berechtigter Benutzer der FRITZ!Box benötigt. Die Verbindung wird bei der Einrichtung geprüft. Zum Ändern von Benutzername oder Passwort wähle unter **Einstellungen → Geräte & Dienste** im Dreipunktmenü des Integrationseintrags **Neu konfigurieren**. Home Assistant kann bei abgelehnten Zugangsdaten außerdem eine erneute Authentifizierung anfordern. Gib das neue Passwort ein; es wird nicht vorausgefüllt. Erst nach erfolgreicher TR-064-Abfrage werden die neuen Zugangsdaten gespeichert. Routeradresse, Integrationseintrag, Geräte, Entitäten und sonstige Optionen bleiben erhalten. Das Optionsmenü „FRITZ!Box-Verbindung“ verweist auf diesen nativen Ablauf. Entferne den Eintrag nicht allein zum Ändern der Zugangsdaten.

## Repeater verwalten

Direkte TR-064-Abfragen an kompatible Repeater ergänzen die WLAN-Informationen aus der Mesh-Übersicht. Voraussetzung sind eine erreichbare lokale Adresse, eine nutzbare TR-064-Schnittstelle und gültige Zugangsdaten für den jeweiligen Repeater.

| Aktion | Bedeutung |
| --- | --- |
| Erkannte Repeater übernehmen | Erkannten, noch nicht eingerichteten Repeater auswählen und Zugangsdaten ergänzen. |
| Repeater hinzufügen | Adresse, Benutzername und Passwort manuell eingeben. |
| Bearbeiten | Gespeicherte Einstellungen ändern; leeres Passwortfeld behält das bisherige Passwort. |
| Verbindung testen | WLAN-Geräteliste abrufen und Erfolg bzw. Fehler anzeigen. |
| Aktivieren / Deaktivieren | Zusätzliche Abfragen ein- oder ausschalten, ohne die Zugangsdaten zu löschen. |
| Entfernen | Nur die zusätzliche Repeater-Konfiguration entfernen. |
| Zurück | Hauptmenü öffnen. |

WLAN-Geräte werden anhand ihrer MAC-Adresse zugeordnet. Die FRITZ!Box-Erkennung bleibt unabhängig von der zusätzlichen Repeater-Konfiguration. Falls keine Repeater gefunden werden, manuell hinzufügen oder die Mesh-Erkennung prüfen.

## SNMP-Geräte verwalten

Für einen verwaltbaren Switch oder ein anderes kompatibles Netzwerkgerät zuerst SNMPv3 auf dem Gerät einrichten. Verwende einen Benutzer mit Lesezugriff und Authentifizierung sowie Verschlüsselung (authPriv). Der Switch muss für Home Assistant lokal erreichbar sein.

- **Hinzufügen:** Bekanntes Gerät wählen. Die Konfiguration wird seiner MAC-Adresse zugeordnet. Benutzername, Authentifizierungsprotokoll (SHA-1, SHA256 oder MD5), Authentifizierungspasswort, Verschlüsselungsprotokoll (AES-128 oder DES) und Verschlüsselungspasswort passend zum Gerät angeben. Wenn unterstützt, sind SHA256 und AES-128 den älteren Verfahren vorzuziehen.
- **Bearbeiten:** Einstellungen ändern; leere Passwortfelder behalten die gespeicherten Passwörter.
- **Verbindung testen:** SNMP-Zugriff prüfen. Ein erfolgreicher Verbindungstest garantiert nicht, dass alle MIBs verfügbar sind.
- **Aktivieren / Deaktivieren:** Abfragen ein- oder ausschalten; Zugangsdaten bleiben erhalten.
- **Entfernen:** Zusätzliche SNMP-Konfiguration löschen, nicht das bekannte Netzwerkgerät.
- **Zurück:** Zum Hauptmenü wechseln.

Je nach Gerät werden Identität, LLDP-Nachbarn, FDB-Erreichbarkeit und IF-MIB-Portdaten ausgelesen. Ein nicht verwaltbarer Switch muss nicht als SNMP-Gerät eingerichtet werden. SNMPv1/v2c wird in diesem Dialog nicht konfiguriert.

### Optionale Systemressourcenüberwachung (Entwicklungsstand)

Unter **SNMP-Geräte → Bearbeiten → Systemressourcen überwachen** kann die CPU-/RAM-Überwachung pro erkanntem Switch aktiviert werden. Standardmäßig ist sie ausgeschaltet; bestehende SNMP-Zugangsdaten bleiben unverändert. Kein Neustart erforderlich. Die Erkennung bevorzugt HOST-RESOURCES-MIB (CPU pro gemeldetem Prozessorindex, RAM nur explizite hrStorageRam-Einträge); fehlende Kategorien können über passende Hersteller-MIBs ergänzt werden. Der TP-Link-Provider wurde in der manuellen Diagnose mit SG3428 und SG3210 geprüft. Die dauerhafte Erfassung ist noch im Praxistest. Keine Modellliste oder fest vorgegebenen Tabellenindizes.

Nach Erkennung liest ein eigener niedrig priorisierter Scheduler-Auftrag die bestätigten OID-Instanzen regulär alle fünf Minuten. Tatsächliche Intervalle können länger sein. Erkennung beim ersten gültigen Ziel, nach Ziel-/Konfigurationswechsel, nach fehlenden bestätigten Instanzen und regulär nach 30 Minuten. Nur tatsächlich gültige Werte erzeugen Messsensoren; vorhandene Entitäten werden beim Abschalten oder bei fehlenden Werten nicht gelöscht. Indizes verschiedener Quellen werden nicht zusammengeführt. Bei TP-Link werden dauerhaft nur CPU (5 Minuten) und RAM erfasst; CPU (5 Sekunden und 1 Minute) bleibt in der manuellen Diagnose verfügbar. Standard-CPU-Messungen behalten ihren tatsächlich gemeldeten 1-Minuten-Zeitraum. Bereits im Entwicklungsstand angelegte TP-Link-Kurzzeit-CPU-Entitäten werden deaktiviert, nicht gelöscht. Temperatur, Lüfter und sonstige Hardwaresensoren bleiben zunächst Diagnosewerte; keine Ressourcenwarnungen oder Kartenänderungen in diesem Entwicklungsschritt.

## ICMP-Statusprüfung

Die allgemeine Ping-Prüfung ergänzt die Statusmeldung der FRITZ!Box. Geräte mit aktuellem positivem FRITZ!Box- oder SNMP-Nachweis werden normalerweise übersprungen. Geeignete bekannte Geräte ohne solchen Nachweis können zusätzlich geprüft werden. Eine Antwort mit geprüfter Gerätezuordnung kann Online bestätigen; fehlende Antworten beweisen nicht Offline.

| Modus | Verwendung |
| --- | --- |
| Deaktiviert | Keine allgemeinen ICMP-Statusprüfungen. |
| Alle bekannten Geräte automatisch prüfen | Geeignete bekannte Geräte bei Bedarf prüfen, einschließlich neuer Geräte. |
| Nur ausgewählte Geräte prüfen | Prüfung auf explizit ausgewählte Geräte beschränken. |

Die Auswahl bleibt beim Moduswechsel gespeichert. Eine leere Auswahl im ausgewählten Modus prüft keine Geräte. Neue Integrationseinträge starten mit dem Modus „Alle bekannten Geräte“; bestehende Einträge ohne expliziten Modus behalten ihr bisheriges Opt-in-Verhalten. Die ICMP-Wiederherstellungsprüfung der separat eingerichteten LAN-Port-Überwachung bleibt unabhängig.

### Priorisierte Geräte

Im selben Dialog können unabhängig vom allgemeinen Prüfmodus bis zu acht Geräte anhand ihrer MAC-Adresse ausgewählt werden. Die Prüfintervalle sind 2, 5 (Standard), 10 und 15 Sekunden. Die Auswahl ist standardmäßig leer. Auch wenn der allgemeine Prüfmodus deaktiviert ist, werden priorisierte Geräte bei bekannter, eindeutiger lokaler IPv4-Adresse geprüft – auch wenn sie bereits online sind.

Eine erfolgreiche Ping-Antwort mit bestätigter MAC-/IP-Zuordnung wird unmittelbar für den vorhandenen Statussensor berücksichtigt. Dazu wird kein weiterer TR-064-, Mesh- oder SNMP-Scan gestartet. Antwortet ein Gerät nicht, entsteht dadurch kein neuer Offline-Nachweis; die vorhandene Ablaufzeit positiver ICMP-Nachweise und die bisherigen Statusquellen bleiben maßgeblich. Eine neue IP-Adresse muss zuerst bekannt sein. WLAN-Schlafmodus und ICMP-Filter können die Erkennung verzögern. Erreichbarkeit allein beweist keine persönliche Anwesenheit und eignet sich nicht als alleiniger Nachweis für eine Alarmfreigabe. Bereits online gemeldete Geräte erzeugen nicht bei jedem Ping eine neue Entitätsaktualisierung.

## LAN-Port-Statusprüfung

Nur für Endgeräte, die direkt per Kabel an einem konfigurierten, per SNMP auslesbaren Switch angeschlossen sind und keinen alternativen Netzwerkzugang haben. Beispiele: ein fest verkabelter Rechner oder ein NAS mit einem einzigen Netzwerkanschluss.

- Die direkte Verkabelung muss dem Anwender bekannt sein. FDB-Erreichbarkeit allein beweist sie nicht.
- Keine WLAN-Geräte, Router, Repeater, Geräte hinter weiteren Switches oder Geräte mit mehreren möglichen Netzwerkpfaden auswählen.
- Die Integration ermittelt Portzuordnungen automatisch und überwacht nur geeignete aktuelle, eindeutige Beobachtungen für die ausgewählten Geräte.
- Ein beobachteter Portverlust kann Offline auslösen; zusätzliche Ping-Abfragen dienen der Wiederherstellungsprüfung. Ein fehlgeschlagener Abruf ist nicht automatisch ein Portverlust.
- Eine leere Auswahl deaktiviert die zusätzliche LAN-Port-Statusüberwachung. Die normale Geräteerkennung bleibt aktiv.

## Zusammenspiel der Topologiequellen

AVM Mesh liefert die Grundlage. LLDP kann einen direkten Nachbarn nachweisen; FDB zeigt, über welchen Switch-Port eine MAC-Adresse erreichbar ist, nicht zwingend einen direkten Kabelanschluss. IF-MIB liefert Portmesswerte. Die zentrale Integration wertet diese Daten aus und unterscheidet bestätigte Verbindungen von Erreichbarkeit. WLAN-Geräte erhalten keine LAN-Portgeschwindigkeit. Die Karte stellt die Ergebnisse dar, ohne eine eigene Topologie zu berechnen.

## Fehlerbehebung

| Symptom | Prüfung |
| --- | --- |
| Repeater-Test fehlgeschlagen | Lokale Adresse, Erreichbarkeit und TR-064-Zugangsdaten prüfen. |
| SNMP-Authentifizierung oder Verschlüsselung fehlgeschlagen | SNMPv3-Benutzer, beide Protokolle und Passwörter mit den Geräteeinstellungen vergleichen. |
| SNMP-Timeout | Lokale Erreichbarkeit und aktivierten SNMP-Zugriff prüfen. |
| Gerät antwortet nicht auf Ping | ICMP-Unterstützung, Firewall und weitere Statusquellen prüfen; fehlender Ping allein ist kein Offline-Nachweis. |
| Port oder WLAN-Wert fehlt | Unterstützte MIBs bzw. Mesh-/Repeater-Daten prüfen. Fehlende Werte werden nicht erfunden. |
| Topologie unklar | Network Center, Geräteinformationen und Diagnoseinformationen öffnen. Unter Entwicklerwerkzeuge → Aktionen stehen lesende Diagnoseaktionen bereit, darunter `fritzbox_network_insight.topology_diagnostics` und `fritzbox_network_insight.device_details_diagnostics`. |

Keine Passwörter oder unbereinigten Diagnosedaten öffentlich teilen. Installations- und Update-Anleitung: [Marketplace-Releases](MARKETPLACE_RELEASES.md).
