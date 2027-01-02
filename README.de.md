# FRITZ!Box Network Insight

[![Home Assistant Custom Integration](https://img.shields.io/badge/Home%20Assistant-Custom%20Integration-18BCF2?logo=homeassistant&logoColor=white)](https://www.home-assistant.io/)
[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://hacs.xyz/)
[![Latest stable release](https://img.shields.io/github/v/release/arator68/fritzbox-network-insight?label=stable&sort=semver)](https://github.com/arator68/fritzbox-network-insight/releases/latest)
[![Latest pre-release](https://img.shields.io/github/v/release/arator68/fritzbox-network-insight?include_prereleases&sort=semver&filter=*-dev.*&label=pre-release&color=orange)](https://github.com/arator68/fritzbox-network-insight/releases)
[![Downloads](https://img.shields.io/github/downloads/arator68/fritzbox-network-insight/total)](https://github.com/arator68/fritzbox-network-insight/releases)
[![Validate develop](https://github.com/arator68/fritzbox-network-insight/actions/workflows/validate.yml/badge.svg?branch=develop&event=push)](https://github.com/arator68/fritzbox-network-insight/actions/workflows/validate.yml?query=branch%3Adevelop)
[![MIT License](https://img.shields.io/github/license/arator68/fritzbox-network-insight)](https://github.com/arator68/fritzbox-network-insight/blob/main/LICENSE)


[English](README.md) · **Deutsch**

**Dein Heimnetz im Blick – Geräte, Verbindungen und Netzwerkqualität direkt in Home Assistant.**

FRITZ!Box Network Insight ist eine kostenlose, quelloffene Custom Integration für Home Assistant. Sie verbindet die Geräteinformationen deiner FRITZ!Box mit zusätzlichen Netzwerkdaten und stellt sie in einem gemeinsamen Network Center bereit. So erkennst du, welche Geräte in deinem Netzwerk bekannt sind, ob sie erreichbar sind, wie sie verbunden sind und welche technischen Informationen verfügbar sind – ohne ständig zwischen verschiedenen Geräteoberflächen wechseln zu müssen.

**Community:** Stelle Fragen, teile Ideen und zeige dein Netzwerk oder Dashboard in [GitHub Discussions](https://github.com/arator68/fritzbox-network-insight/discussions). Reproduzierbare Fehler bitte unter [Issues](https://github.com/arator68/fritzbox-network-insight/issues) melden. Deutsch- und englischsprachige Beiträge sind willkommen.

> **Release-Kanäle:** Für den Alltag wird die neueste veröffentlichte reguläre Version empfohlen. Diese Dokumentation beschreibt Version 0.10.1. `develop` kann neuere experimentelle Funktionen enthalten. Marketplace-Installation, Übernahme einer vorhandenen Installation, Updates und manuelle Entwicklungsreleases wurden in einer Home-Assistant-Installation praktisch geprüft. Die Screenshots stammen aus dem Praxistest; lokale Namen und Adressen wurden anonymisiert.

## Network Center – dein Netzwerk auf einen Blick

![Network Center mit Geräteübersicht, Netzwerkkomponenten und Offline-Geräten](docs/images/network-center.png)

Das mitgelieferte Network Center ist eine eigene Lovelace-Karte für dein Dashboard. Es zeigt bekannte Geräte, Online-/Offline-Anzahlen, Netzwerkkomponenten und Verbindungen. Geräte lassen sich nach Name, IP- oder MAC-Adresse suchen und filtern. Die Netzwerkkomponenten können aufgeklappt werden. Über die Netzwerk-Map und die Gerätedialoge gelangst du zu weiteren Details.

### Optionale holografische Netzwerkkarte

![Holografische Netzwerk-Map mit Router, Repeatern, Switches, LAN-/WLAN-Verbindungen und Netzwerkstatus (anonymisiert)](docs/images/network-map-holographic.webp)

Im visuellen Karteneditor zwischen Holografisch / 3D und Klassisch wählen. Automatische Einpassung, optionale Leuchteffekte, dekorative Verbindungsanimationen und vier konfigurierbare Informationsfelder stehen zur Verfügung. Der Netzwerkstatus zeigt Erreichbarkeit, SNMP-Ergebnisse, AVM-Aktualität und WAN-Verbindungsstatus; der WAN-Durchsatz ist ein gemittelter Messwert, keine Echtzeitanzeige. Siehe [Einrichtungsanleitung](docs/NETWORK_MAP_CARD_SETUP.md).

**Individuelle Gerätesymbole:** Beide Kartenlayouts zeigen Symbole für unterstützte Gerätearten wie Saugroboter, Steckdosenleisten, Kameras und intelligente Steckdosen. Ein verifizierter Raspberry-Pi-MAC-Hersteller kann ein einfaches π-Symbol auswählen, sofern keine spezifischere oder widersprüchliche Identität vorliegt. Geräte ohne zuverlässige Zuordnung behalten ein neutrales Symbol. Seit 0.8.0 kann das Backend Symbole auch aus unterstützten funktionalen Home-Assistant-Entitätstypen (z. B. Kamera, Saugroboter und Luftbefeuchter) auswählen, wenn sie zum gleichen per MAC zugeordneten Gerät und einer vertrauenswürdigen Integration gehören. Explizite Gerätearten und etablierte Modellnachweise haben Vorrang; mehrdeutige Nachweise bleiben neutral. Lokale Gerätenamen oder IP-Adressen müssen nicht fest im Code hinterlegt werden.

![Verschiedene Endgerätesymbole in der holografischen Netzwerk-Map (anonymisiert)](docs/images/network-map-device-icons.webp)

## Automatische Geräteerkennung und Status

- Erfassung bekannter Geräte über die lokale TR-064-Schnittstelle der FRITZ!Box.
- Stabile Geräteidentität anhand der MAC-Adresse, auch wenn sich IP-Adresse oder Name ändern.
- IP-Adresse, DNS-Name, Hersteller/OUI, Geräteart, Modell, Hardware- und Softwareversion, soweit tatsächlich verfügbar.
- Online-, Offline-, Unbekannt- und Nicht-gefunden-Status; optionale ICMP-Prüfungen ergänzen die Routerinformationen. Ein fehlender Ping allein ist kein Offline-Nachweis.
- Optionale priorisierte ICMP-Prüfungen für bis zu acht Geräte können bestätigte Online-Wechsel beschleunigen, ohne die Offline-Erkennung zu verändern.
- Zusätzliche Geräteidentifikation aus unterstützten Home-Assistant-Integrationen, z. B. Shelly, Tapo, Meross LAN und Dreame, bei eindeutigem MAC-Abgleich, ohne maßgebliche Protokolldaten zu überschreiben. Auch TP-Link Easy Smart Switch Discovery wird unterstützt.
- Automatische Bereinigung dauerhaft entfernter Geräte: erst nach drei aufeinanderfolgenden erfolgreichen Scans und bestätigter MAC-Abwesenheit. Normale ausgeschaltete Geräte bleiben erhalten.

## Netzwerktopologie, LAN und WLAN

AVM Mesh bildet die Grundlage der Topologie. LLDP kann einen direkten Nachbarn nachweisen; SNMP-MAC-Tabellen (FDB) zeigen die Erreichbarkeit über Switch-Ports, nicht zwingend eine direkte Kabelverbindung. Die Integration berechnet die Topologie zentral; die Karte stellt sie dar. Keine manuell definierten Topologieverbindungen.

### LAN-Geräte

![Gerätedialog mit gemeldeter LAN-Verbindung und Geschwindigkeit](docs/images/lan-details.png)

Soweit die Datenquellen dies ermöglichen, werden Netzwerkpartner, Port, Verbindungsgeschwindigkeit, IF-MIB-Status, letzter Verbindungsnachweis und Port-Historie angezeigt. Für geeignete, direkt verkabelte Geräte ohne alternative Netzwerkpfade kann zusätzlich eine LAN-Port-Statusprüfung aktiviert werden. Nicht verwaltbare Switches können nicht auf Portebene ausgelesen werden.

### WLAN-Geräte

![WLAN-Gerätedialog mit Signalstärke, Kanal, Frequenzband und Datenraten](docs/images/wlan-details.png)

Bei WLAN-Geräten sind je nach Mesh-/Repeater-Daten Signalstärke in dBm, Frequenzband, Kanal, Kanalbreite und gemeldete RX-/TX-Verbindungsraten sichtbar. Diese Verbindungsraten sind nicht mit dem tatsächlich übertragenen Datenverkehr gleichzusetzen. LAN-Portgeschwindigkeiten werden WLAN-Geräten nicht zugewiesen. Kompatible Repeater können zusätzlich per TR-064 abgefragt werden.

## Managed Switches – Portüberwachung ohne Entitätenflut

![Kompakte Portliste des SG3428 mit Verbindungsstatus](docs/images/switch-ports.png)

Konfigurierte, als Switch erkannte SNMPv3-Geräte können zusätzlich überwacht werden. Die Messung erfolgt in einem eigenen, regulär 60-sekündigen Abfragezyklus; tatsächliche Messintervalle können länger sein. Pro erkannter Schnittstelle gibt es regulär eine Status-Entität mit Messwerten als Attribute, ergänzt durch eine separate SNMP-Agent-Betriebszeit pro Switch. Individuell angepasste Altentitäten können erhalten bleiben.

| Messinformation | Bedeutung |
| --- | --- |
| Verbindungsstatus, Portgeschwindigkeit, Duplex | Zustand der Schnittstelle |
| RX-/TX-Datenrate (Mbit/s) | Gemittelter Datenverkehr aus aufeinanderfolgenden gültigen 64-Bit-Zählerständen |
| RX-/TX-Auslastung (%) | Datenrate relativ zur gemeldeten Schnittstellengeschwindigkeit |
| Empfangene/gesendete Bytes | Ausgelesene kumulierte Zählerstände |
| Fehler, Discards, CRC/FCS | Hinweise auf Übertragungs- oder Portprobleme |
| SNMP-Agent-Betriebszeit | Zeit seit Initialisierung des Management-Subsystems |

Physische Ports werden bei ausreichendem Nachweis kompakt benannt; logische Schnittstellen bleiben separat. Die Portdaten beziehen sich auf die Schnittstelle, nicht zwangsläufig auf ein einzelnes angeschlossenes Gerät. Datenraten werden bei fehlender oder ungültiger Berechnungsgrundlage nicht angezeigt. Eine kurzfristig verschobene Abfrage kann die letzte gültige Messung begrenzt beibehalten; der ursprüngliche Messzeitpunkt bleibt nachvollziehbar.

Die Überwachung nutzt Standard-MIBs (IF-MIB, EtherLike-MIB, SNMPv2-MIB über SNMPv3). Die TP-Link SG3428 und SG3210 sind mit Entwicklungsbuilds von 0.3.0 praktisch getestet. Andere kompatible Switches können grundsätzlich unterstützt werden, sind aber noch nicht individuell verifiziert. Nicht alle Geräte liefern alle Messwerte.

## Switch Monitor und Gesundheitsübersicht

Beide Karten wurden mit Version 0.3.0 eingeführt und sind unabhängig zum Dashboard hinzufügbar. Version 0.4.0 ergänzt LLDP-/FDB-Portdetails für Touchscreens, kompakte Portkacheln, sicheres Löschen erledigter Gesundheitsereignisse, zentrale SNMP-Abfragesteuerung und Diagnosezähler je Abfrageart. Version 0.5.0 ergänzt optionale CPU-/RAM-Überwachung, verschiebbare und ausblendbare Kartenbereiche sowie eine gemeinsame quellenbewusste WLAN-Signalauswahl für Network Center und Gesundheitsübersicht.

### Switch Monitor

![Switch Monitor mit Portübersicht, Verkehr, Portdetails und RMON-Verlauf](docs/images/switch-monitor-sg3428.png)

Physische Ports, zuletzt beobachtete LLDP-Nachbarn und FDB-Erreichbarkeit, RX-/TX-Datenraten, Portdetails sowie Recorder- oder RMON-Verlauf. Bei zurückgestellten SNMP-Abfragen bleiben begrenzt gültige letzte Portmesswerte mit Hinweis sichtbar. Für unterstützte Switches können Systemressourcen optional eingeblendet und die Reihenfolge sowie Sichtbarkeit der Bereiche im visuellen Editor eingestellt werden.

[Einrichtung und Praxisbeispiele für SG3428 und SG3210](docs/SWITCH_MONITOR_CARD.md)

### Gesundheitsübersicht

![Übersichtskacheln der Netzwerk-Gesundheit](docs/images/health-overview.png)

Lesende Übersicht über Netzwerkkomponenten, Abfrageergebnisse, WLAN-Signalqualität, Portfehler, Datenaktualität, Verbindungsstabilität, gemeldete Topologiekonflikte, anhaltende RMON-Portauslastung und persistenten Gesundheitsverlauf. Übersichtskacheln und Detailbereiche sind unabhängig einstellbar.

[Einrichtung, Bedeutung und bebilderte Details der Gesundheitsübersicht](docs/NETWORK_HEALTH_CARD.md)

### Router Monitor (Entwicklung)

Lesende Router-Übersicht mit WAN-Verbindungsstatus, Durchsatz,
gemeldeter L2-Datenrate, Synchronisation und Kapazität, DSL-Leitungswerten,
beobachteter Fehlerentwicklung, optionalen Gesamtzählern, Verbindungsdetails
und einem 60-Minuten-Durchsatzverlauf.
Nutzt den vorhandenen unabhängigen Router-Messzyklus ohne weitere FRITZ!Box-Abfragen.

[Einrichtung und Messwerte des Router Monitors](docs/ROUTER_MONITOR_CARD.md)

## Was du für Home Assistant bekommst

- Geräte und Status-Entitäten mit technischen Attributen; je nach Verbindung zusätzliche relevante Sensoren.
- Fertige Lovelace-Karte samt Network Center, Netzwerk-Map und Gerätedialogen.
- Konfiguration für Repeater, SNMPv3-Geräte, ICMP und gezielte LAN-Port-Statusprüfung.
- Lesende Diagnoseaktionen für Topologie, Geräteinformationen und Switch-Messwerte.
- Deutsch, Englisch, Niederländisch, Italienisch, Französisch, Polnisch und Spanisch für Konfiguration, Entitäten und Karten.

Die Entitäten und Attribute können in Automatisierungen, Templates und Dashboards genutzt werden. Einzelne Attribute erzeugen nicht automatisch eigene Home-Assistant-Langzeitstatistiken. Das Auslesen der Geräte erfolgt lokal; die Integration ist kein Cloud-Monitoring-Dienst und verändert keine Switch-Konfiguration.

## Voraussetzungen und Grenzen

Eine erreichbare FRITZ!Box mit aktiviertem TR-064-Zugriff und entsprechend berechtigtem Benutzer ist die Grundlage. Weitere Datenquellen sind optional. Für SNMP benötigt der Switch einen lokalen SNMPv3-Benutzer mit Lesezugriff, Authentifizierung und Verschlüsselung (authPriv). SNMPv1/v2c wird derzeit nicht konfiguriert.

Die Integration zeigt nur Daten, die Geräte und Protokolle tatsächlich bereitstellen. Sie garantiert keine vollständige physische Topologie, keine vollständigen Geräteinformationen und keine lückenlose Messung für jedes Gerät. Unmanaged Switches bleiben hinsichtlich ihrer einzelnen Ports eine Blindstelle. WLAN-Linkraten sind keine Durchsatzmessung. Optionale CPU-/RAM-Sensoren sind nur bei tatsächlich lesbaren Standard- oder verifizierten Hersteller-MIBs verfügbar. TP-Link SG3428 und SG3210 wurden getestet. Temperatur bleibt ein Diagnosewert; weitere Hardwaresensoren werden nicht veröffentlicht. Der Switch Monitor zeigt nur beobachtete physische Schnittstellen.

## Installation und Updates

### Home Assistant Marketplace

FRITZ!Box Network Insight ist im [HACS-Standardkatalog](https://github.com/hacs/default/pull/15686) gelistet. Ein benutzerdefiniertes Repository oder die manuelle Eingabe der Repository-URL ist nicht mehr notwendig. Der native Marketplace erfordert Home Assistant ab Version 2026.11; bei Installationen mit HACS kann die Integration ebenfalls im Standardkatalog gesucht werden.

1. Erstelle ein Backup, insbesondere bei Übernahme einer bereits manuell installierten Integration.
2. Öffne **Einstellungen → Marketplace** (oder **HACS**) und suche nach **FRITZ!Box Network Insight**. Wähle die Integration aus dem Suchergebnis.

3. Verbinde GitHub, falls erforderlich. Für den normalen Betrieb **Vorabversionen einschließen** deaktiviert lassen und eine veröffentlichte reguläre Version wählen. Vorabversionen nur für bewusste Entwicklungstests aktivieren.
4. Installiere die ausgewählte Version und starte Home Assistant neu. Bei Neueinrichtung füge unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** die Integration **FRITZ!Box Network Insight** hinzu und konfiguriere die FRITZ!Box-Adresse und den berechtigten TR-064-Benutzer.
5. Weitere Versionen können im Marketplace oder unter **Einstellungen → Updates** nach Aktualisierung der Repository-Informationen ausgewählt werden.

Lösche bei der Marketplace-Übernahme nicht die bestehende Integration, ihre Geräte oder Entitäten. Falls die Integration noch nicht angezeigt wird, aktualisiere den Katalog und suche erneut. Wird keine passende veröffentlichte Version angeboten, prüfe die Repository-Informationen. Verwende bei Bedarf das passende veröffentlichte ZIP-Paket aus der manuellen Installationsanleitung statt eines beliebigen Quellcode-Stands.

Siehe [Marketplace- und Release-Anleitung](docs/MARKETPLACE_RELEASES.md).

### Manuelle Installation (Alternative)

1. Wähle die gewünschte [GitHub-Release](https://github.com/arator68/fritzbox-network-insight/releases).
2. Lade das Release-Asset `fritzbox_network_insight.zip` herunter (nicht den automatisch erzeugten Source-Code-ZIP).
3. Entpacke das Asset nach `config/custom_components/fritzbox_network_insight/`, sodass `manifest.json` direkt in diesem Verzeichnis liegt.
4. Starte Home Assistant neu und richte die Integration ein, falls noch nicht geschehen.

Das Release enthält Integration, Karte, Übersetzungen und Herstellerdaten. Die Version im Paketmanifest entspricht dem Release-Tag. Veröffentliche keine Zugangsdaten oder unbereinigten Diagnosedaten.

Vor einem Wechsel von einer Entwicklungsversion ein Backup erstellen, den bestehenden Integrationseintrag behalten und eine kompatible reguläre Version wählen. 0.5.0 ist neuer als 0.5.0-dev.*. Ein Downgrade von späteren Entwicklungsversionen ist nicht automatisch sicher. Hinweise zur Migration im [CHANGELOG](CHANGELOG.md).

## Konfigurationshilfe

Die Optionsdialoge enthalten deutsch- und englischsprachige Erklärungen und Kapitelverweise. Das Fragezeichen im Dialogkopf öffnet die [zweisprachige Hilfeseite](docs/HELP.md). Die Anleitungen beschreiben Repeater, SNMP, Statusprüfungen, Topologiequellen und Fehlerbehebung: [Deutsch](docs/CONFIGURATION.de.md) · [English](docs/CONFIGURATION.md).

## Network Center und Netzwerk-Map einrichten

**DNS-Überwachung:** Die für HA konfigurierten DNS-Endpunkte werden als freistehende Dienstsymbole in der Map dargestellt, ohne Topologieverbindung. Das Backend prüft unverschlüsseltes IPv4-/IPv6-DNS alle fünf Minuten und stellt gemessene Antwortzeit und Abfragestatus für die Map und Netzwerkgesundheit bereit. Die Anzeige beschreibt die HA-Konfiguration, nicht die DNS-Nutzung anderer Geräte. Installationen mit Supervisor verwenden dessen DNS-Konfiguration, Installationen ohne Supervisor die Nameserver aus ihrer eigenen `/etc/resolv.conf`. Loopback-Resolver/Proxys werden separat gekennzeichnet; verborgene vorgeschaltete DNS-Server werden nicht geraten. Nicht unterstützte Transporte werden nicht geprüft. Die Erreichbarkeit wird mit einer PTR-Abfrage der eigenen Resolver-Adresse ohne angeforderte Rekursion geprüft; auch eine gültige negative Antwort belegt die Erreichbarkeit. Die Prüfung ist kein Nachweis funktionierender rekursiver Namensauflösung oder einer Internetverbindung.

Die Lovelace-Karte wird mitgeliefert. Falls noch nicht registriert, füge nach der Installation und dem Neustart unter **Einstellungen → Dashboards → Ressourcen** folgendes JavaScript-Modul hinzu:

```text
/fritzbox_network_insight/fritz-network-insight-map-card.js
```

Füge die Custom Card zum Dashboard hinzu:

```yaml
type: custom:fritz-network-insight-map-card
```

Wähle bei Bedarf im Karteneditor den passenden Integrationseintrag. Die Karte stellt die Topologiedaten der Integration dar, ohne selbst eine Topologie zu berechnen.

Im Karteneditor lässt sich unter **Darstellungsmodus** zwischen dem bisherigen Network Center und **Nur Netzwerk-Map** wechseln. Im Map-Modus wird die Netzwerktopologie direkt im Dashboard angezeigt, einschließlich Zoom, Einpassen, Komponenten- und Gerätedetails. Die Kartenhöhe ist von 300 bis 1200 px einstellbar (Standard: 620 px). Beide Map-Layouts und alle bestehenden holografischen Optionen bleiben verfügbar. Bestehende Karten behalten ohne Änderung den Network-Center-Modus.

Mit **Infrastruktur / Alle Geräte** in der Map-Werkzeugleiste wechselst du zwischen der bisherigen Komponentenübersicht und dem vollständigen, vom Backend bereitgestellten Netz. Auch nicht zugeordnete und Offline-Geräte werden ohne erfundene Verbindungen dargestellt; Offline-Geräte sind ausblendbar. Ziehe die freie Kartenfläche mit der Maus, zoome mit dem Mausrad oder nutze sanftes Touchpad-Scrollen zum Verschieben und die Zwei-Finger-Zoomgeste. Auf Touchscreens verschiebst du die Karte mit einem Finger und zoomst mit zwei Fingern. Zusätzlich stehen Einpassen, Gerätesuche nach Name/IP/MAC, eine Übersichtskarte und (sofern vom Browser unterstützt) Vollbild zur Verfügung. Suchergebnisse zentrieren das Gerät; ein Klick öffnet seine Details. Zoom und Ausschnitt bleiben bei Datenaktualisierungen erhalten, solange sich die tatsächliche Topologie nicht ändert. Bewegte Verbindungspulse sind nur in der Gesamtansicht deaktiviert, um die Darstellung großer Netze zu entlasten. Maus- und Touchpad-Ereignisse unterscheiden sich je nach Gerät und Browser; Zoom-Schaltflächen stehen immer zur Verfügung.

```yaml
type: custom:fritz-network-insight-map-card
display_mode: map
map_layout: holographic
height: 620
```

Die Anleitungen für [Switch Monitor](docs/SWITCH_MONITOR_CARD.md) und [Gesundheitsübersicht](docs/NETWORK_HEALTH_CARD.md) erklären die zusätzlichen Dashboard-Ressourcen und visuellen Karteneditoren.

## Entwicklung und Qualitätssicherung

- `develop`: aktueller Entwicklungszweig; erfolgreiche Validierung des aktuellen Stands veröffentlicht ein versioniertes GitHub-Vorabrelease.
- `feature/*` und `fix/*`: isolierte Änderungen mit Pull Requests nach develop. Manuelle Validate-Läufe können Testreleases veröffentlichen.
- `release/*`: eingefrorene Release-Kandidaten mit vollständiger Validierung und installierbaren CI-Artefakten; keine automatische öffentliche Veröffentlichung.
- `main`: geschützter Standardzweig für stabile Releases und öffentliche Projektinformationen. Reguläre Release-Entwürfe entstehen nur durch ausdrücklich gestartete, validierte Workflows und werden erst nach Freigabe veröffentlicht.

Der [Validate-Workflow](https://github.com/arator68/fritzbox-network-insight/actions/workflows/validate.yml?query=branch%3Adevelop) prüft Python, JavaScript, die vollständigen Regressionstests und Hassfest. Neue Tests werden automatisch erkannt. Der unabhängige HACS-Validierungsworkflow prüft die Marketplace-Metadaten ohne übersprungene Prüfungen. Der [Entwicklungsstatus](docs/DEVELOPMENT_STATUS.md) dokumentiert geprüfte Funktionen, Praxistests, Grenzen und offene Aufgaben.

## Sprachunterstützung und bestehende Entitätsnamen

Die Integration und ihre Karten unterstützen Deutsch (`de`), Englisch (`en`), Niederländisch (`nl`), Italienisch (`it`), Französisch (`fr`), Polnisch (`pl`) und Spanisch (`es`). Die Dokumentation bleibt deutsch und englisch; die zusätzlichen Sprachen verlinken auf die englische Dokumentation.

FRITZ!Box Network Insight nutzt die nativen Home-Assistant-Entitätsübersetzungen. Entitätsnamen werden bei der erstmaligen Registrierung anhand der Backend-Sprache aufgelöst. Eine Änderung allein der Frontend-Sprache benennt bestehende Entitäten nicht um. Vorhandene Namen und Entity-IDs bleiben bewusst erhalten, damit Dashboards und Automatisierungen weiter funktionieren. Entitäten nicht allein für einen Sprachtest löschen oder neu anlegen.

**Geräterolle – Änderung des Rohzustands:** Die Anzeige wird übersetzt; der Sensor `*_connection_role` liefert jetzt die sprachneutralen Zustände `router`, `switch`, `repeater`, `access_point` und `end_device` statt `Router`, `Switch`, `Repeater`, `Access Point` und `Endgerät`. Die bisherige Zeichenfolge ist weiterhin als Attribut `legacy_state` verfügbar. Bestehende Automationen oder Templates, die den Rohzustand direkt vergleichen, müssen entsprechend angepasst werden. Entity-ID, Unique-ID und Netzwerkklassifizierung bleiben unverändert. Verbindungsnachweise behalten ihre bisherigen Rohzustände.

## Lizenz

MIT-Lizenz. Siehe [LICENSE](https://github.com/arator68/fritzbox-network-insight/blob/main/LICENSE). Unabhängiges Community-Projekt; keine offizielle Integration von AVM oder TP-Link.
