/* Read-only router monitor. All rates, utilization and data selection come from the backend. */
(() => {
  "use strict";
  const TAG = "fritz-network-insight-router-card";
  const EDITOR = TAG + "-editor";
  const TEXT = {
  "de": {
    "title": "Router Monitor",
    "session": "Internet-Verbindung",
    "connected": "Verbunden",
    "disconnected": "Getrennt",
    "pending": "Verbindungsaufbau",
    "not_configured": "Nicht konfiguriert",
    "unknown": "Unbekannt",
    "up": "Aktiv",
    "down": "Inaktiv",
    "initializing": "Initialisierung",
    "unavailable": "Keine aktuellen Messwerte",
    "waiting": "Warte auf Router-Messwerte …",
    "stale": "Letzte Messung veraltet",
    "missing_data": "Keine Routerdaten verfügbar.",
    "entry_multiple": "Bitte einen Integrationseintrag auswählen.",
    "connection_error": "Verbindung zu Home Assistant nicht verfügbar.",
    "observed": "Letzte Messung",
    "reported": "Gemeldete Werte · keine Echtzeitmessung",
    "download": "Download",
    "upload": "Upload",
    "throughput": "Aktueller Durchsatz",
    "l2": "WAN-L2-Datenrate",
    "utilization": "Auslastung (L2)",
    "dsl_sync": "DSL-Synchronisation",
    "wan_sync": "WAN-Synchronisation",
    "max_rate": "Maximale Datenrate",
    "dsl_capacity": "DSL-Leitungskapazität",
    "gross": "Bruttodatenrate",
    "tariff": "Tarifdatenrate",
    "dsl": "DSL-Leitung",
    "snr": "Störabstand",
    "attenuation": "Leitungsdämpfung",
    "errors": "Fehlerentwicklung",
    "local": "Lokal",
    "remote": "Gegenstelle",
    "retrains": "Neusynchronisationen",
    "es": "Fehlersekunden (ES)",
    "ses": "Schwerfehlersekunden (SES)",
    "details": "Verbindungsdetails",
    "access_type": "Anschlussart",
    "physical_link": "Physischer WAN-Link",
    "firmware": "FRITZ!OS",
    "external_ipv4": "Externe IPv4",
    "uptime": "Verbindungsdauer",
    "router_uptime": "Router-Betriebszeit",
    "received": "Empfangen",
    "sent": "Gesendet",
    "counter_note": "Gemeldete Gesamtzähler · können zurückgesetzt werden",
    "entry": "Integrationseintrag",
    "automatic": "Automatische Auswahl",
    "loading_entries": "Integrationseinträge werden geladen …",
    "entry_error": "Integrationseinträge konnten nicht geladen werden.",
    "retry": "Erneut versuchen",
    "saved": "Gespeicherter Eintrag",
    "card_title": "Kartentitel",
    "show_dsl": "DSL-Leitungswerte anzeigen",
    "show_details": "Verbindungsdetails anzeigen",
    "show_advanced": "Brutto- und Tarifdatenraten anzeigen",
    "show_errors": "DSL-Fehlerentwicklung anzeigen",
    "day": "T",
    "hour": "h",
    "minute": "min",
    "second": "s",
    "errors_per_minute": "Ø pro Minute",
    "error_window": "Messfenster (max. 15 Min.)",
    "crc": "CRC · nicht korrigiert",
    "fec": "FEC · korrigiert",
    "error_totals": "Gesamtzähler (TR-064)",
    "error_waiting": "Mehr Messwerte erforderlich",
    "error_activity_note": "Aus beobachteten Zählerdifferenzen; Zeitfenster können kürzer sein. Keine DTU-Statistik.",
    "show_error_totals": "DSL-Gesamtzähler anzeigen",
    "show_physical_link": "Physischen WAN-Link immer anzeigen",
    "show_throughput_history": "Durchsatzverlauf anzeigen",
    "throughput_history": "Durchsatzverlauf",
    "history_window": "Letzte {minutes} Min.",
    "history_waiting": "Warte auf Durchsatzmessungen …",
    "history_note": "Gemessene Werte · Lücken bei fehlenden Messungen"
  },
  "en": {
    "title": "Router Monitor",
    "session": "Internet connection",
    "connected": "Connected",
    "disconnected": "Disconnected",
    "pending": "Connecting",
    "not_configured": "Not configured",
    "unknown": "Unknown",
    "up": "Up",
    "down": "Down",
    "initializing": "Initializing",
    "unavailable": "No current measurements",
    "waiting": "Waiting for router measurements…",
    "stale": "Last measurement is stale",
    "missing_data": "No router data available.",
    "entry_multiple": "Select an integration entry.",
    "connection_error": "Home Assistant connection unavailable.",
    "observed": "Last measurement",
    "reported": "Reported values · not real-time",
    "download": "Download",
    "upload": "Upload",
    "throughput": "Current throughput",
    "l2": "WAN L2 rate",
    "utilization": "Utilization (L2)",
    "dsl_sync": "DSL sync",
    "wan_sync": "WAN sync",
    "max_rate": "Maximum rate",
    "dsl_capacity": "DSL attainable rate",
    "gross": "Gross rate",
    "tariff": "Tariff rate",
    "dsl": "DSL line",
    "snr": "Noise margin",
    "attenuation": "Line attenuation",
    "errors": "Error activity",
    "local": "Local",
    "remote": "Remote",
    "retrains": "Retrains",
    "es": "Errored seconds (ES)",
    "ses": "Severely errored seconds (SES)",
    "details": "Connection details",
    "access_type": "Access type",
    "physical_link": "Physical WAN link",
    "firmware": "FRITZ!OS",
    "external_ipv4": "External IPv4",
    "uptime": "Connection uptime",
    "router_uptime": "Router uptime",
    "received": "Received",
    "sent": "Sent",
    "counter_note": "Reported totals · may reset",
    "entry": "Integration entry",
    "automatic": "Automatic selection",
    "loading_entries": "Loading integration entries…",
    "entry_error": "Could not load integration entries.",
    "retry": "Retry",
    "saved": "Saved entry",
    "card_title": "Card title",
    "show_dsl": "Show DSL line metrics",
    "show_details": "Show connection details",
    "show_advanced": "Show gross and tariff rates",
    "show_errors": "Show DSL error activity",
    "day": "d",
    "hour": "h",
    "minute": "min",
    "second": "s",
    "errors_per_minute": "Mean per minute",
    "error_window": "Observed window (max. 15 min)",
    "crc": "CRC · uncorrected",
    "fec": "FEC · corrected",
    "error_totals": "Total counters (TR-064)",
    "error_waiting": "Waiting for more observations",
    "error_activity_note": "Observed counter differences; windows may be shorter. Not DTU statistics.",
    "show_error_totals": "Show DSL total counters",
    "show_physical_link": "Always show physical WAN link",
    "show_throughput_history": "Show throughput history",
    "throughput_history": "Throughput history",
    "history_window": "Last {minutes} min",
    "history_waiting": "Waiting for throughput measurements…",
    "history_note": "Observed values · gaps for missing samples"
  },
  "nl": {
    "title": "Routermonitor",
    "session": "Internetverbinding",
    "connected": "Verbonden",
    "disconnected": "Verbroken",
    "pending": "Verbinding maken",
    "not_configured": "Niet geconfigureerd",
    "unknown": "Onbekend",
    "up": "Actief",
    "down": "Inactief",
    "initializing": "Initialiseren",
    "unavailable": "Geen actuele metingen",
    "waiting": "Wachten op routermetingen…",
    "stale": "Laatste meting is verouderd",
    "missing_data": "Geen routergegevens beschikbaar.",
    "entry_multiple": "Selecteer een integratie-item.",
    "connection_error": "Verbinding met Home Assistant niet beschikbaar.",
    "observed": "Laatste meting",
    "reported": "Gemelde waarden · niet realtime",
    "download": "Download",
    "upload": "Upload",
    "throughput": "Huidige doorvoer",
    "l2": "WAN-L2-datasnelheid",
    "utilization": "Benutting (L2)",
    "dsl_sync": "DSL-synchronisatie",
    "wan_sync": "WAN-synchronisatie",
    "max_rate": "Maximale datasnelheid",
    "dsl_capacity": "DSL-lijncapaciteit",
    "gross": "Bruto datasnelheid",
    "tariff": "Abonnementssnelheid",
    "dsl": "DSL-lijn",
    "snr": "Ruismarge",
    "attenuation": "Lijndemping",
    "errors": "Foutontwikkeling",
    "local": "Lokaal",
    "remote": "Op afstand",
    "retrains": "Hersynchronisaties",
    "es": "Foutseconden (ES)",
    "ses": "Ernstige foutseconden (SES)",
    "details": "Verbindingsdetails",
    "access_type": "Aansluittype",
    "physical_link": "Fysieke WAN-link",
    "firmware": "FRITZ!OS",
    "external_ipv4": "Externe IPv4",
    "uptime": "Verbindingsduur",
    "router_uptime": "Routerbedrijfstijd",
    "received": "Ontvangen",
    "sent": "Verzonden",
    "counter_note": "Gemelde totalen · kunnen worden gereset",
    "entry": "Integratie-item",
    "automatic": "Automatische selectie",
    "loading_entries": "Integratie-items laden…",
    "entry_error": "Kan integratie-items niet laden.",
    "retry": "Opnieuw proberen",
    "saved": "Opgeslagen item",
    "card_title": "Kaarttitel",
    "show_dsl": "DSL-lijnwaarden tonen",
    "show_details": "Verbindingsdetails tonen",
    "show_advanced": "Bruto- en abonnementssnelheden tonen",
    "show_errors": "DSL-foutontwikkeling tonen",
    "day": "d",
    "hour": "u",
    "minute": "min",
    "second": "s",
    "errors_per_minute": "Gemiddeld per minuut",
    "error_window": "Meetvenster (max. 15 min)",
    "crc": "CRC · niet gecorrigeerd",
    "fec": "FEC · gecorrigeerd",
    "error_totals": "Totaaltellers (TR-064)",
    "error_waiting": "Meer metingen nodig",
    "error_activity_note": "Waargenomen tellerverschillen; meetvensters kunnen korter zijn. Geen DTU-statistieken.",
    "show_error_totals": "DSL-totaaltellers tonen",
    "show_physical_link": "Fysieke WAN-link altijd tonen",
    "show_throughput_history": "Doorvoergeschiedenis tonen",
    "throughput_history": "Doorvoergeschiedenis",
    "history_window": "Laatste {minutes} min",
    "history_waiting": "Wachten op doorvoermetingen…",
    "history_note": "Gemeten waarden · onderbrekingen bij ontbrekende metingen"
  },
  "it": {
    "title": "Monitor del router",
    "session": "Connessione Internet",
    "connected": "Connesso",
    "disconnected": "Disconnesso",
    "pending": "Connessione in corso",
    "not_configured": "Non configurato",
    "unknown": "Sconosciuto",
    "up": "Attivo",
    "down": "Inattivo",
    "initializing": "Inizializzazione",
    "unavailable": "Nessuna misura attuale",
    "waiting": "In attesa delle misure del router…",
    "stale": "Ultima misura non aggiornata",
    "missing_data": "Nessun dato del router disponibile.",
    "entry_multiple": "Seleziona una voce di integrazione.",
    "connection_error": "Connessione a Home Assistant non disponibile.",
    "observed": "Ultima misura",
    "reported": "Valori rilevati · non in tempo reale",
    "download": "Download",
    "upload": "Upload",
    "throughput": "Traffico attuale",
    "l2": "Velocità WAN L2",
    "utilization": "Utilizzo (L2)",
    "dsl_sync": "Sincronizzazione DSL",
    "wan_sync": "Sincronizzazione WAN",
    "max_rate": "Velocità massima",
    "dsl_capacity": "Capacità della linea DSL",
    "gross": "Velocità lorda",
    "tariff": "Velocità contrattuale",
    "dsl": "Linea DSL",
    "snr": "Margine di rumore",
    "attenuation": "Attenuazione linea",
    "errors": "Andamento degli errori",
    "local": "Locale",
    "remote": "Remoto",
    "retrains": "Risincronizzazioni",
    "es": "Secondi con errori (ES)",
    "ses": "Secondi con errori gravi (SES)",
    "details": "Dettagli della connessione",
    "access_type": "Tipo di accesso",
    "physical_link": "Collegamento WAN fisico",
    "firmware": "FRITZ!OS",
    "external_ipv4": "IPv4 esterno",
    "uptime": "Durata connessione",
    "router_uptime": "Tempo di attività del router",
    "received": "Ricevuti",
    "sent": "Inviati",
    "counter_note": "Totali rilevati · possono azzerarsi",
    "entry": "Voce di integrazione",
    "automatic": "Selezione automatica",
    "loading_entries": "Caricamento voci di integrazione…",
    "entry_error": "Impossibile caricare le voci.",
    "retry": "Riprova",
    "saved": "Voce salvata",
    "card_title": "Titolo scheda",
    "show_dsl": "Mostra misure DSL",
    "show_details": "Mostra dettagli connessione",
    "show_advanced": "Mostra velocità lorda e contrattuale",
    "show_errors": "Mostra andamento degli errori DSL",
    "day": "g",
    "hour": "h",
    "minute": "min",
    "second": "s",
    "errors_per_minute": "Media al minuto",
    "error_window": "Finestra osservata (max. 15 min)",
    "crc": "CRC · non corretti",
    "fec": "FEC · corretti",
    "error_totals": "Contatori totali (TR-064)",
    "error_waiting": "Servono altre misurazioni",
    "error_activity_note": "Differenze dei contatori osservate; le finestre possono essere più brevi. Non sono statistiche DTU.",
    "show_error_totals": "Mostra contatori DSL totali",
    "show_physical_link": "Mostra sempre il collegamento WAN fisico",
    "show_throughput_history": "Mostra andamento del traffico",
    "throughput_history": "Andamento del traffico",
    "history_window": "Ultimi {minutes} min",
    "history_waiting": "In attesa delle misurazioni del traffico…",
    "history_note": "Valori misurati · interruzioni per dati mancanti"
  },
  "fr": {
    "title": "Moniteur du routeur",
    "session": "Connexion Internet",
    "connected": "Connecté",
    "disconnected": "Déconnecté",
    "pending": "Connexion en cours",
    "not_configured": "Non configuré",
    "unknown": "Inconnu",
    "up": "Actif",
    "down": "Inactif",
    "initializing": "Initialisation",
    "unavailable": "Aucune mesure actuelle",
    "waiting": "En attente des mesures du routeur…",
    "stale": "Dernière mesure obsolète",
    "missing_data": "Aucune donnée du routeur disponible.",
    "entry_multiple": "Sélectionnez une entrée d’intégration.",
    "connection_error": "Connexion à Home Assistant indisponible.",
    "observed": "Dernière mesure",
    "reported": "Valeurs relevées · pas en temps réel",
    "download": "Réception",
    "upload": "Envoi",
    "throughput": "Débit actuel",
    "l2": "Débit WAN L2",
    "utilization": "Utilisation (L2)",
    "dsl_sync": "Synchronisation DSL",
    "wan_sync": "Synchronisation WAN",
    "max_rate": "Débit maximal",
    "dsl_capacity": "Capacité de la ligne DSL",
    "gross": "Débit brut",
    "tariff": "Débit contractuel",
    "dsl": "Ligne DSL",
    "snr": "Marge de bruit",
    "attenuation": "Affaiblissement de ligne",
    "errors": "Évolution des erreurs",
    "local": "Local",
    "remote": "Distant",
    "retrains": "Resynchronisations",
    "es": "Secondes erronées (ES)",
    "ses": "Secondes gravement erronées (SES)",
    "details": "Détails de connexion",
    "access_type": "Type d’accès",
    "physical_link": "Lien WAN physique",
    "firmware": "FRITZ!OS",
    "external_ipv4": "IPv4 externe",
    "uptime": "Durée de connexion",
    "router_uptime": "Durée de fonctionnement",
    "received": "Reçus",
    "sent": "Envoyés",
    "counter_note": "Totaux relevés · réinitialisables",
    "entry": "Entrée d’intégration",
    "automatic": "Sélection automatique",
    "loading_entries": "Chargement des entrées…",
    "entry_error": "Impossible de charger les entrées.",
    "retry": "Réessayer",
    "saved": "Entrée enregistrée",
    "card_title": "Titre de la carte",
    "show_dsl": "Afficher les mesures DSL",
    "show_details": "Afficher les détails de connexion",
    "show_advanced": "Afficher les débits brut et contractuel",
    "show_errors": "Afficher l’évolution des erreurs DSL",
    "day": "j",
    "hour": "h",
    "minute": "min",
    "second": "s",
    "errors_per_minute": "Moyenne par minute",
    "error_window": "Fenêtre observée (max. 15 min)",
    "crc": "CRC · non corrigées",
    "fec": "FEC · corrigées",
    "error_totals": "Compteurs totaux (TR-064)",
    "error_waiting": "En attente de mesures supplémentaires",
    "error_activity_note": "Différences de compteurs observées ; fenêtres parfois plus courtes. Pas de statistiques DTU.",
    "show_error_totals": "Afficher les compteurs DSL totaux",
    "show_physical_link": "Toujours afficher le lien WAN physique",
    "show_throughput_history": "Afficher l’historique du débit",
    "throughput_history": "Historique du débit",
    "history_window": "Dernières {minutes} min",
    "history_waiting": "En attente des mesures de débit…",
    "history_note": "Valeurs mesurées · interruptions en cas de données manquantes"
  },
  "pl": {
    "title": "Monitor routera",
    "session": "Połączenie internetowe",
    "connected": "Połączono",
    "disconnected": "Rozłączono",
    "pending": "Łączenie",
    "not_configured": "Nie skonfigurowano",
    "unknown": "Nieznany",
    "up": "Aktywne",
    "down": "Nieaktywne",
    "initializing": "Inicjalizacja",
    "unavailable": "Brak aktualnych pomiarów",
    "waiting": "Oczekiwanie na pomiary routera…",
    "stale": "Ostatni pomiar jest nieaktualny",
    "missing_data": "Brak danych routera.",
    "entry_multiple": "Wybierz wpis integracji.",
    "connection_error": "Połączenie z Home Assistant jest niedostępne.",
    "observed": "Ostatni pomiar",
    "reported": "Zgłoszone wartości · nie w czasie rzeczywistym",
    "download": "Pobieranie",
    "upload": "Wysyłanie",
    "throughput": "Bieżąca przepustowość",
    "l2": "Prędkość WAN L2",
    "utilization": "Wykorzystanie (L2)",
    "dsl_sync": "Synchronizacja DSL",
    "wan_sync": "Synchronizacja WAN",
    "max_rate": "Maksymalna prędkość",
    "dsl_capacity": "Pojemność linii DSL",
    "gross": "Prędkość brutto",
    "tariff": "Prędkość taryfowa",
    "dsl": "Linia DSL",
    "snr": "Margines szumu",
    "attenuation": "Tłumienie linii",
    "errors": "Zmiany liczby błędów",
    "local": "Lokalnie",
    "remote": "Zdalnie",
    "retrains": "Resynchronizacje",
    "es": "Sekundy z błędami (ES)",
    "ses": "Sekundy z poważnymi błędami (SES)",
    "details": "Szczegóły połączenia",
    "access_type": "Typ łącza",
    "physical_link": "Fizyczne łącze WAN",
    "firmware": "FRITZ!OS",
    "external_ipv4": "Zewnętrzny IPv4",
    "uptime": "Czas połączenia",
    "router_uptime": "Czas pracy routera",
    "received": "Odebrano",
    "sent": "Wysłano",
    "counter_note": "Zgłoszone sumy · mogą się zerować",
    "entry": "Wpis integracji",
    "automatic": "Automatyczny wybór",
    "loading_entries": "Wczytywanie wpisów…",
    "entry_error": "Nie udało się wczytać wpisów.",
    "retry": "Spróbuj ponownie",
    "saved": "Zapisany wpis",
    "card_title": "Tytuł karty",
    "show_dsl": "Pokaż pomiary DSL",
    "show_details": "Pokaż szczegóły połączenia",
    "show_advanced": "Pokaż prędkość brutto i taryfową",
    "show_errors": "Pokaż zmiany liczby błędów DSL",
    "day": "d",
    "hour": "h",
    "minute": "min",
    "second": "s",
    "errors_per_minute": "Średnio na minutę",
    "error_window": "Okno pomiarowe (maks. 15 min)",
    "crc": "CRC · nieskorygowane",
    "fec": "FEC · skorygowane",
    "error_totals": "Liczniki całkowite (TR-064)",
    "error_waiting": "Potrzeba więcej pomiarów",
    "error_activity_note": "Zaobserwowane różnice liczników; okna mogą być krótsze. To nie statystyki DTU.",
    "show_error_totals": "Pokaż liczniki całkowite DSL",
    "show_physical_link": "Zawsze pokazuj fizyczne łącze WAN",
    "show_throughput_history": "Pokaż historię przepustowości",
    "throughput_history": "Historia przepustowości",
    "history_window": "Ostatnie {minutes} min",
    "history_waiting": "Oczekiwanie na pomiary przepustowości…",
    "history_note": "Wartości zmierzone · przerwy przy braku pomiarów"
  },
  "es": {
    "title": "Monitor del router",
    "session": "Conexión a Internet",
    "connected": "Conectado",
    "disconnected": "Desconectado",
    "pending": "Conectando",
    "not_configured": "Sin configurar",
    "unknown": "Desconocido",
    "up": "Activo",
    "down": "Inactivo",
    "initializing": "Inicializando",
    "unavailable": "Sin mediciones actuales",
    "waiting": "Esperando mediciones del router…",
    "stale": "Última medición desactualizada",
    "missing_data": "No hay datos del router disponibles.",
    "entry_multiple": "Selecciona una entrada de integración.",
    "connection_error": "Conexión con Home Assistant no disponible.",
    "observed": "Última medición",
    "reported": "Valores informados · no en tiempo real",
    "download": "Descarga",
    "upload": "Subida",
    "throughput": "Caudal actual",
    "l2": "Tasa WAN L2",
    "utilization": "Utilización (L2)",
    "dsl_sync": "Sincronización DSL",
    "wan_sync": "Sincronización WAN",
    "max_rate": "Tasa máxima",
    "dsl_capacity": "Capacidad de línea DSL",
    "gross": "Tasa bruta",
    "tariff": "Tasa contratada",
    "dsl": "Línea DSL",
    "snr": "Margen de ruido",
    "attenuation": "Atenuación de línea",
    "errors": "Evolución de errores",
    "local": "Local",
    "remote": "Remoto",
    "retrains": "Resincronizaciones",
    "es": "Segundos con errores (ES)",
    "ses": "Segundos con errores graves (SES)",
    "details": "Detalles de conexión",
    "access_type": "Tipo de acceso",
    "physical_link": "Enlace WAN físico",
    "firmware": "FRITZ!OS",
    "external_ipv4": "IPv4 externa",
    "uptime": "Tiempo de conexión",
    "router_uptime": "Tiempo de actividad del router",
    "received": "Recibidos",
    "sent": "Enviados",
    "counter_note": "Totales informados · pueden reiniciarse",
    "entry": "Entrada de integración",
    "automatic": "Selección automática",
    "loading_entries": "Cargando entradas…",
    "entry_error": "No se pudieron cargar las entradas.",
    "retry": "Reintentar",
    "saved": "Entrada guardada",
    "card_title": "Título de la tarjeta",
    "show_dsl": "Mostrar métricas DSL",
    "show_details": "Mostrar detalles de conexión",
    "show_advanced": "Mostrar tasas bruta y contratada",
    "show_errors": "Mostrar evolución de errores DSL",
    "day": "d",
    "hour": "h",
    "minute": "min",
    "second": "s",
    "errors_per_minute": "Media por minuto",
    "error_window": "Ventana observada (máx. 15 min)",
    "crc": "CRC · no corregidos",
    "fec": "FEC · corregidos",
    "error_totals": "Contadores totales (TR-064)",
    "error_waiting": "Se necesitan más mediciones",
    "error_activity_note": "Diferencias observadas de contadores; las ventanas pueden ser más cortas. No son estadísticas DTU.",
    "show_error_totals": "Mostrar contadores DSL totales",
    "show_physical_link": "Mostrar siempre el enlace WAN físico",
    "show_throughput_history": "Mostrar historial de tráfico",
    "throughput_history": "Historial de tráfico",
    "history_window": "Últimos {minutes} min",
    "history_waiting": "Esperando mediciones de tráfico…",
    "history_note": "Valores medidos · interrupciones cuando faltan datos"
  }
};
  const OPTIONS = ["show_dsl", "show_details", "show_advanced", "show_errors", "show_error_totals", "show_physical_link", "show_throughput_history"];
  const DEFAULTS = {show_dsl:true, show_details:true, show_advanced:false, show_errors:true, show_error_totals:false, show_physical_link:false, show_throughput_history:true};
  const visible = (config, key) => config[key] ?? DEFAULTS[key];

  function language(hass) {
    const code = String(hass?.locale?.language || hass?.language || "en").toLowerCase().split(/[-_]/)[0];
    return Object.prototype.hasOwnProperty.call(TEXT, code) ? code : "en";
  }

  const esc = value => String(value ?? "").replace(/[&<>"']/g, char =>
    ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
  const numeric = value => typeof value === "number" && Number.isFinite(value) && value >= 0;
  const locale = hass => String(hass?.locale?.language || hass?.language || "en").replace(/_/g,"-");
  function number(value, hass, decimals=2, fixed=false) {
    if (!numeric(value)) return "—";
    try { return new Intl.NumberFormat(locale(hass), {minimumFractionDigits:fixed?decimals:0,maximumFractionDigits:decimals}).format(value); }
    catch (_) { return new Intl.NumberFormat("en", {minimumFractionDigits:fixed?decimals:0,maximumFractionDigits:decimals}).format(value); }
  }
  function formatTimestamp(value, hass) {
    if (!value) return "—";
    const date = new Date(value);
    if (!Number.isFinite(date.getTime())) return "—";
    const options = {dateStyle:"short", timeStyle:"medium"};
    if (hass?.config?.time_zone) options.timeZone = hass.config.time_zone;
    try { return new Intl.DateTimeFormat(locale(hass), options).format(date); }
    catch (_) { return new Intl.DateTimeFormat("en", {dateStyle:"short",timeStyle:"medium"}).format(date); }
  }
  function formatClock(value, hass) {
    if (!value) return "—";
    const date = new Date(value);
    if (!Number.isFinite(date.getTime())) return "—";
    const options = {hour:"2-digit", minute:"2-digit"};
    if (hass?.config?.time_zone) options.timeZone = hass.config.time_zone;
    try { return new Intl.DateTimeFormat(locale(hass), options).format(date); }
    catch (_) { return new Intl.DateTimeFormat("en", {hour:"2-digit",minute:"2-digit"}).format(date); }
  }
  // Coordinates, time/scale ticks and segments are supplied by the backend.
  // This helper only renders the chart; it never calculates historical rates.
  function historyMarkup(history, hass, text, standalone=false) {
    const t=key=>esc(text[key]??text.unknown);
    const heading=standalone?"section-head":"history-head";
    const period=numeric(history?.window_minutes)
      ? esc(text.history_window.replace("{minutes}",number(history.window_minutes,hass,0))) : "";
    const header='<div class="'+heading+'"><h3>'+t("throughput_history")+'</h3>'+
      (period?'<span class="small">'+period+'</span>':"")+'</div>';
    const trace=[];
    const coordinate=value=>numeric(value)&&value<=1000;
    for(const direction of ["download","upload"]){
      const segments=history?.segments?.[direction];
      if(!Array.isArray(segments))continue;
      for(const segment of segments){
        if(!Array.isArray(segment)||!segment.length||!segment.every(p=>coordinate(p?.x)&&coordinate(p?.y)))continue;
        // A separate path per segment prevents connecting across missing samples.
        const path=segment.map((p,i)=>(i?"L":"M")+p.x+" "+p.y).join(" ");
        const single=segment.length===1?" h 0.01":"";
        const title=segment.length===1&&numeric(segment[0].mbps)
          ? '<title>'+t(direction)+': '+esc(number(segment[0].mbps,hass,2,true))+' Mbit/s · '+esc(formatTimestamp(segment[0].observed_at,hass))+'</title>':"";
        trace.push('<path class="history-trace '+direction+'" d="'+path+single+'">'+title+'</path>');
      }
    }
    const ticks=history?.value_ticks,times=history?.time_ticks;
    if(!trace.length||!Array.isArray(ticks)||ticks.length!==5||!ticks.every(numeric)||!Array.isArray(times)||times.length!==3)
      return header+'<div class="history-empty small" role="status">'+t("history_waiting")+'</div>';
    const grid=[0,250,500,750,1000].map(y=>'<line x1="0" x2="1000" y1="'+y+'" y2="'+y+'"/>').join("");
    return header+'<div class="history-topline"><span class="small">Mbit/s</span><div class="history-legend">'+
      '<span class="download">'+t("download")+'</span><span class="upload">'+t("upload")+'</span></div></div>'+
      '<div class="history-grid"><div class="history-value-axis">'+ticks.map(value=>'<span>'+esc(number(value,hass,2))+'</span>').join("")+'</div>'+
      '<svg class="history-plot" viewBox="0 0 1000 1000" preserveAspectRatio="none" role="img" aria-label="'+t("throughput_history")+' (Mbit/s)">'+
      '<g class="history-gridlines">'+grid+'</g>'+trace.join("")+'</svg>'+
      '<div class="history-time-axis">'+times.map(time=>'<span>'+esc(formatClock(time,hass))+'</span>').join("")+'</div></div>'+
      '<div class="small counter-note">'+t("history_note")+'</div>';
  }
  function duration(value, hass, text) {
    if (!value) return "—";
    const parts = [["days","day"],["hours","hour"],["minutes","minute"],["seconds","second"]]
      .filter(([key]) => numeric(value[key]) && value[key] > 0)
      .map(([key,label]) => number(value[key],hass,0)+" "+text[label]);
    return parts.length ? parts.join(" ") : numeric(value.seconds) ? "0 "+text.second : "—";
  }
  const validConfig = config => {
    if (config.entry_id != null && (typeof config.entry_id !== "string" || !config.entry_id.trim()))
      throw Error("entry_id must be a non-empty string");
    if (config.title != null && typeof config.title !== "string") throw Error("title must be a string");
    for (const key of OPTIONS) if (config[key] != null && typeof config[key] !== "boolean")
      throw Error(key+" must be a boolean");
  };
  const tone = status => ["connected","up"].includes(status) ? "good" :
    ["disconnected","down","unavailable"].includes(status) ? "bad" :
      ["pending","initializing","stale"].includes(status) ? "warn" : "neutral";

  const CSS = `
    :host{display:block;container-type:inline-size;--rm-bg:#091925;--rm-panel:#102838;--rm-line:#245167;--rm-text:#e5f1fb;--rm-sub:#a0bdce;--rm-accent:#00c4ef}
    ha-card{display:block;box-sizing:border-box;padding:16px;overflow:hidden;background:var(--rm-bg);color:var(--rm-text);border:1px solid var(--rm-line);border-radius:16px;font-family:inherit;font-variant-numeric:tabular-nums}
    *{box-sizing:border-box}
    .header{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:12px}
    .heading{min-width:0}.heading h2{margin:0;color:var(--rm-accent);font-size:20px;line-height:1.3;font-weight:650;overflow-wrap:anywhere}
    .subtitle{display:flex;flex-wrap:wrap;gap:5px 9px;margin-top:5px;color:var(--rm-sub);font-size:13px}
    .pill{display:inline-flex;align-items:center;gap:6px;min-height:26px;padding:4px 9px;border:1px solid var(--rm-line);border-radius:15px;font-size:12px;font-weight:600;white-space:normal;max-width:100%}
    .dot{display:inline-block;width:7px;height:7px;flex:0 0 7px;background:currentColor;border-radius:50%}
    .good{color:#65df86}.bad{color:#ff858a}.warn{color:#e8bc5c}.neutral{color:var(--rm-sub)}
    h3{margin:0;color:var(--rm-accent);font-size:15px;font-weight:600;line-height:1.3}
    .directions,.sections{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
    .sections{margin-top:10px}
    .section:only-child{grid-column:1/-1}
    .direction,.section{background:var(--rm-panel);border:1px solid var(--rm-line);border-radius:10px;padding:12px;min-width:0}
    .direction.upload{--dir-color:#e8bc5c}.direction.download{--dir-color:var(--rm-accent)}
    .dir-head{display:flex;gap:8px;align-items:center;margin-bottom:12px}
    .dir-head ha-icon{color:var(--dir-color);--mdc-icon-size:22px}
    .small{color:var(--rm-sub);font-size:12px;line-height:1.4}
    .rate{display:flex;flex-wrap:wrap;align-items:baseline;gap:5px 7px;margin:5px 0 10px;min-height:34px}
    .rate strong{font-size:clamp(25px,3vw,32px);line-height:1.15;letter-spacing:-.7px;font-weight:650;overflow-wrap:anywhere}
    .unit{color:var(--rm-sub);font-size:13px}
    .meter{height:7px;border-radius:5px;background:var(--rm-line);overflow:hidden}
    .fill{display:block;height:100%;background:var(--dir-color);border-radius:5px;transition:width .3s ease}
    .meter-label{display:flex;justify-content:space-between;gap:9px;margin-top:6px;color:var(--rm-sub);font-size:12px}
    .rows{margin-top:10px;border-top:1px solid var(--rm-line)}
    .row{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:8px 0;min-height:34px;border-bottom:1px solid var(--rm-line);font-size:13px;line-height:1.4}
    .row:last-child{border-bottom:0}
    .row .label{min-width:0;color:var(--rm-sub);overflow-wrap:anywhere}
    .row .value{font-weight:550;min-width:0;text-align:right;overflow-wrap:anywhere}
    .section-head{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;min-height:26px;margin-bottom:8px}
    .matrix-row{display:grid;grid-template-columns:minmax(0,1.3fr) repeat(2,minmax(0,1fr));align-items:center;gap:8px;padding:8px 0;min-height:36px;border-bottom:1px solid var(--rm-line)}
    .matrix-row>*{min-width:0;overflow-wrap:anywhere;font-size:13px;line-height:1.4}
    .matrix-row>*:nth-child(2),.matrix-row>*:nth-child(3){text-align:right}
    .matrix-row .table-label{color:var(--rm-sub);font-size:12px}
    .matrix-row strong{display:block;font-weight:550}
    .matrix-head{min-height:30px;padding:5px 0}
    .matrix-value .small{display:block;margin-top:2px;font-weight:400;font-size:11px}
    .error-heading{margin:16px 0 6px}
    .error-period{margin:10px 0 0;color:var(--rm-sub);font-size:12px;font-weight:600}
    .counter-note{margin-top:8px}
    .totals{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:12px 0 0}
    .total{background:var(--rm-bg);border:1px solid var(--rm-line);padding:10px;border-radius:8px;min-width:0}
    .total strong{display:block;font-size:20px;margin-top:4px;overflow-wrap:anywhere}
    .history{margin-top:14px;padding-top:12px;border-top:1px solid var(--rm-line)}
    .history-head{display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap;margin-bottom:8px}
    .history-topline{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin:2px 0 8px}
    .history-legend{display:flex;gap:12px;flex-wrap:wrap;font-size:12px}
    .history-legend span{display:inline-flex;align-items:center;gap:5px}
    .history-legend span:before{content:"";width:13px;height:3px;border-radius:2px;background:currentColor}
    .history-legend .download{color:var(--rm-accent)}.history-legend .upload{color:#e8bc5c}
    .history-grid{display:grid;grid-template-columns:max-content minmax(0,1fr);column-gap:8px;row-gap:6px;min-width:0}
    .history-value-axis{display:flex;flex-direction:column;justify-content:space-between;color:var(--rm-sub);font-size:11px;line-height:1;text-align:right}
    .history-plot{display:block;width:100%;height:130px;overflow:visible}
    .history-gridlines line{stroke:var(--rm-line);stroke-width:1;vector-effect:non-scaling-stroke}
    .history-trace{fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;vector-effect:non-scaling-stroke}
    .history-trace.download{stroke:var(--rm-accent)}.history-trace.upload{stroke:#e8bc5c}
    .history-time-axis{grid-column:2;display:flex;justify-content:space-between;gap:4px;color:var(--rm-sub);font-size:11px}
    .history-empty{min-height:96px;display:flex;align-items:center;justify-content:center;text-align:center;border:1px dashed var(--rm-line);border-radius:8px}
    .footer{display:flex;flex-wrap:wrap;justify-content:space-between;gap:6px 12px;padding-top:12px;color:var(--rm-sub);font-size:11px;line-height:1.4}
    .message{margin:8px 0;color:var(--rm-sub)}
    button{font:inherit;color:var(--rm-accent);background:transparent;border:1px solid var(--rm-line);border-radius:6px;padding:8px 12px;cursor:pointer}
    button:focus-visible{outline:2px solid var(--rm-accent);outline-offset:2px}
    @media(prefers-reduced-motion:reduce){.fill{transition:none}}
    @container(max-width:620px){ha-card{padding:10px}.direction,.section{padding:10px}.directions,.sections{grid-template-columns:minmax(0,1fr)}}
    @media(max-width:600px){ha-card{padding:10px}.direction,.section{padding:10px}.directions,.sections{grid-template-columns:minmax(0,1fr)}}
  `;

  class RouterCard extends HTMLElement {
    constructor() {
      super(); this.attachShadow({mode:"open"}); this._signature=""; this._active=false;
    }
    setConfig(config) {
      validConfig(config);
      if (this.config?.entry_id !== config.entry_id) {
        this._stop(); this._data=null; this._error=null;
      }
      this.config={...config}; this._render(); this._subscribe();
    }
    static getConfigElement() { return document.createElement(EDITOR); }
    static getStubConfig() { return {}; }
    getCardSize() { return 7; }
    getGridOptions() { return {columns:"full", rows:"auto"}; }
    connectedCallback() { this._active=true; this._render(); this._subscribe(); }
    disconnectedCallback() {
      this._active=false; this._stop(); this._data=null; this._error=null; this._signature="";
    }
    set hass(value) {
      if (this._hass?.connection !== value?.connection) {
        this._stop(); this._data=null; this._error=null;
      }
      this._hass=value; this._render(); this._subscribe();
    }
    _stop() {
      const token=this._subscription; this._subscription=null;
      if (token?.unsubscribe) Promise.resolve().then(()=>token.unsubscribe()).catch(()=>{});
    }
    _subscribe() {
      const connection=this._hass?.connection;
      if (!this._active || !this.config || this._subscription || !connection) return;
      if (typeof connection.subscribeMessage !== "function") {
        this._error="connection_error"; this._render(); return;
      }
      const token={}; this._subscription=token;
      const message={type:"fritzbox_network_insight/subscribe_router_monitor"};
      if (this.config.entry_id) message.entry_id=this.config.entry_id;
      void (async()=>{
        try {
          const unsubscribe=await connection.subscribeMessage(data=>{
            if (!this._active || this._subscription!==token) return;
            this._data=data?.router_monitor?.schema_version===1 ? data.router_monitor : null;
            this._error=this._data ? null : ["entry_multiple","missing_data"].includes(data?.error) ? data.error : "missing_data";
            this._render();
          },message);
          if (!this._active || this._subscription!==token) { await unsubscribe(); return; }
          token.unsubscribe=unsubscribe;
        } catch (_) {
          if (this._subscription===token) {
            this._data=null; this._error="connection_error"; this._render();
          }
        }
      })();
    }
    _render() {
      if (!this.config) return;
      const h=this._hass, l=language(h), text=TEXT[l], d=this._data;
      const signature=JSON.stringify([l,h?.locale,h?.config?.time_zone,this.config,d,this._error]);
      if (this._signature===signature) return;
      this._signature=signature;
      const t=key=>esc(text[key]??text.unknown);
      const str=value=>value==null||value===""?"—":esc(value);
      const n=(value,unit="",digits=2,fixed=false)=>numeric(value)?esc(number(value,h,digits,fixed)+(unit?" "+unit:"")):"—";
      const mbps=value=>n(value,"Mbit/s",2,true);
      const pill=status=>'<span class="pill '+tone(status)+'"><span class="dot" aria-hidden="true"></span>'+t(status)+'</span>';
      const row=(label,value)=>'<div class="row"><span class="label">'+t(label)+'</span><span class="value">'+value+'</span></div>';
      const matrixRow=(label,a,b)=>'<div class="matrix-row"><span class="table-label">'+label+'</span><div class="matrix-value"><strong>'+a+'</strong></div><div class="matrix-value"><strong>'+b+'</strong></div></div>';
      const matrixHead=(a,b)=>'<div class="matrix-row matrix-head"><span></span><span class="table-label">'+t(a)+'</span><span class="table-label">'+t(b)+'</span></div>';
      const title=this.config.title??text.title;
      let html='<div class="header"><div class="heading"><h2>'+esc(title)+'</h2>';
      if (d?.model) html+='<div class="subtitle">'+str(d.model)+(d.connection?.access_type?' · '+str(d.connection.access_type):"")+'</div>';
      html+='</div>';
      if(d?.state==="success") html+='<div aria-label="'+t("session")+'">'+pill(d.connection?.session ?? "unknown")+'</div>';
      html+='</div>';
      if (!d || d.state!=="success") {
        html+='<p class="message" role="status">'+t(this._error||d?.state||"waiting")+'</p>';
        if (this._error==="connection_error") html+='<button type="button" class="retry">'+t("retry")+'</button>';
      } else {
        const c=d.connection||{}, a=d.download||{}, b=d.upload||{};
        const direction=(key,values)=>{
          const rate=values.current_mbps, percent=values.utilization_percent, bar=values.bar_percent;
          const validBar=numeric(bar)&&bar<=100;
          let out='<section class="direction '+key+'"><div class="dir-head"><ha-icon icon="mdi:arrow-'+(key==="download"?"down":"up")+'-bold" aria-hidden="true"></ha-icon><h3>'+t(key)+'</h3></div>'+
            '<div class="small">'+t("throughput")+'</div><div class="rate"><strong>'+n(rate,"",2,true)+'</strong><span class="unit">Mbit/s</span></div>'+
            '<div class="meter" aria-hidden="true">'+(validBar?'<span class="fill" style="width:'+esc(bar)+'%"></span>':"")+'</div>'+
            '<div class="meter-label"><span>'+t("utilization")+'</span><strong>'+n(percent,"%",1)+'</strong></div>'+
            '<div class="rows">'+row("l2",mbps(values.l2_mbps));
          out+=row(values.sync_source==="dsl_sync"?"dsl_sync":"wan_sync",mbps(values.sync_mbps));
          out+=row(values.capacity_source==="dsl_capacity"?"dsl_capacity":"max_rate",mbps(values.capacity_mbps));
          if(visible(this.config,"show_advanced")) out+=row("gross",mbps(values.gross_mbps))+row("tariff",mbps(values.tariff_mbps));
          return out+'</div></section>';
        };
        html+='<div class="directions">'+direction("download",a)+direction("upload",b)+'</div>';
        const sections=[];
        if (visible(this.config,"show_dsl") && d.dsl) {
          const x=d.dsl;
          let section='<section class="section"><div class="section-head"><h3>'+t("dsl")+'</h3>'+pill(x.status)+'</div>'+
            '<div class="matrix">'+matrixHead("download","upload")+
            matrixRow(t("snr"),n(x.snr_download_db,"dB",1),n(x.snr_upload_db,"dB",1))+
            matrixRow(t("attenuation"),n(x.attenuation_download_db,"dB",1),n(x.attenuation_upload_db,"dB",1))+'</div>';
          if(visible(this.config,"show_errors")) {
            const activity=x.error_activity||{};
            const rate=name=>n(activity[name]?.per_minute,"",2);
            const window=name=>{
              const a=activity[name];
              if(!numeric(a?.window_count)||!numeric(a?.window_minutes))return "—";
              return n(a.window_count,"",0)+'<span class="small">'+n(a.window_minutes,text.minute,1)+'</span>';
            };
            section+='<h3 class="error-heading">'+t("errors")+'</h3>'+
              '<div class="error-period">'+t("errors_per_minute")+'</div><div class="matrix">'+matrixHead("local","remote")+
              matrixRow(t("crc"),rate("crc_local"),rate("crc_remote"))+
              matrixRow(t("fec"),rate("fec_local"),rate("fec_remote"))+'</div>'+
              '<div class="error-period">'+t("error_window")+'</div><div class="matrix">'+matrixHead("local","remote")+
              matrixRow(t("crc"),window("crc_local"),window("crc_remote"))+
              matrixRow(t("fec"),window("fec_local"),window("fec_remote"))+'</div>'+
              (!Object.keys(activity).length?'<div class="small counter-note" role="status">'+t("error_waiting")+'</div>':"")+
              '<div class="small counter-note">'+t("error_activity_note")+'</div>';
          }
          if(visible(this.config,"show_error_totals")) section+='<h3 class="error-heading">'+t("error_totals")+'</h3><div class="matrix">'+matrixHead("local","remote")+
            matrixRow(t("crc"),n(x.crc_local,"",0),n(x.crc_remote,"",0))+
            matrixRow(t("fec"),n(x.fec_local,"",0),n(x.fec_remote,"",0))+'</div>'+
            row("retrains",n(x.retrains,"",0))+row("es",n(x.errored_seconds,"s",0))+
            row("ses",n(x.severely_errored_seconds,"s",0))+'<div class="small counter-note">'+t("counter_note")+'</div>';
          sections.push(section+'</section>');
        }
        if (visible(this.config,"show_details")) {
          const traffic=d.traffic||{};
          const showPhysical=visible(this.config,"show_physical_link") ||
            !visible(this.config,"show_dsl") || !d.dsl || c.physical_link_redundant!==true;
          const history=visible(this.config,"show_throughput_history")
            ? '<div class="history">'+historyMarkup(d.throughput_history,h,text)+'</div>':"";
          sections.push('<section class="section"><div class="section-head"><h3>'+t("details")+'</h3></div>'+
            row("access_type",str(c.access_type))+(showPhysical?row("physical_link",pill(c.physical_link??"unknown")):"")+
            row("firmware",str(c.firmware_display??c.firmware))+row("external_ipv4",str(c.external_ipv4))+
            row("uptime",esc(duration(c.uptime,h,text)))+row("router_uptime",esc(duration(c.router_uptime,h,text)))+
            '<div class="totals"><div class="total"><span class="small">'+t("received")+'</span><strong>'+n(traffic.received_gb,"GB",2)+'</strong></div>'+
            '<div class="total"><span class="small">'+t("sent")+'</span><strong>'+n(traffic.sent_gb,"GB",2)+'</strong></div></div>'+
            '<div class="small counter-note">'+t("counter_note")+'</div>'+history+'</section>');
        } else if(visible(this.config,"show_throughput_history")) {
          sections.push('<section class="section">'+historyMarkup(d.throughput_history,h,text,true)+'</section>');
        }
        if(sections.length)html+='<div class="sections">'+sections.join("")+'</div>';
      }
      if(d?.observed_at) html+='<div class="footer"><span>'+t("observed")+': '+esc(formatTimestamp(d.observed_at,h))+'</span><span>'+t("reported")+'</span></div>';
      this.shadowRoot.innerHTML='<style>'+CSS+'</style><ha-card>'+html+'</ha-card>';
      const retry=this.shadowRoot.querySelector(".retry");
      if(retry)retry.addEventListener("click",()=>{this._stop();this._error=null;this._render();this._subscribe();});
    }
  }

  class RouterCardEditor extends HTMLElement {
    setConfig(config) { validConfig(config); this._config={...config}; this._render(); this._loadEntries(); }
    set hass(hass) {
      if(this._hass?.connection!==hass?.connection){this._entries=null;this._entryError=false;this._entryRequest=null;}
      this._hass=hass;this._render();this._loadEntries();
    }
    connectedCallback(){this._render();this._loadEntries();}
    disconnectedCallback(){this._entryRequest=null;}
    async _loadEntries(){
      if(!this.isConnected||!this._hass||!this._config||this._entryRequest||this._entries||this._entryError)return;
      const token={};this._entryRequest=token;
      try{
        const response=await this._hass.callWS({type:"call_service",domain:"fritzbox_network_insight",service:"network_center_entries",service_data:{},return_response:true});
        if(this._entryRequest!==token)return;
        const data=response?.response??response?.service_response??response;
        if(!Array.isArray(data?.entries))throw Error("Invalid integration entry list");
        this._entries=data.entries.filter(e=>typeof e?.entry_id==="string"&&e.entry_id&&typeof e.label==="string");
      }catch(_){if(this._entryRequest===token)this._entryError=true;}
      finally{if(this._entryRequest===token){this._entryRequest=null;this._render();}}
    }
    _applyValues(values){
      const config={...this._config};
      if(Object.prototype.hasOwnProperty.call(values,"entry_id")){
        if(values.entry_id==="__automatic__"||values.entry_id==="")delete config.entry_id;
        else if(typeof values.entry_id==="string"&&values.entry_id.trim())config.entry_id=values.entry_id;
      }
      if(typeof values.title==="string")config.title=values.title;
      for(const key of OPTIONS)if(typeof values[key]==="boolean")config[key]=values[key];
      if(JSON.stringify(config)===JSON.stringify(this._config))return;
      this._config=config;
      this.dispatchEvent(new CustomEvent("config-changed",{detail:{config},bubbles:true,composed:true}));
      this._render();
    }
    _render(){
      if(!this._hass||!this._config)return;
      const l=language(this._hass),text=TEXT[l];
      if(!this._form){
        this.innerHTML='<ha-form></ha-form><p class="note" role="status"></p><button hidden type="button"></button>';
        this._form=this.querySelector("ha-form");
        this._form.addEventListener("value-changed",ev=>{ev.stopPropagation();this._applyValues(ev.detail?.value||{});});
        this.querySelector("button").addEventListener("click",()=>{this._entryError=false;this._entries=null;this._render();this._loadEntries();});
      }
      const note=this.querySelector(".note"),retry=this.querySelector("button");
      note.textContent=this._entryError?text.entry_error:!this._entries?text.loading_entries:!this._entries.length?text.missing_data:this._entries.length>1&&!this._config.entry_id?text.entry_multiple:"";
      retry.hidden=!this._entryError;retry.textContent=text.retry;
      const options=[{value:"__automatic__",label:text.automatic},...(this._entries||[]).map(e=>({value:e.entry_id,label:e.label}))];
      const id=this._config.entry_id;
      if(id&&!options.some(e=>e.value===id))options.push({value:id,label:text.saved+": "+id});
      const data={entry_id:id||"__automatic__",title:this._config.title??text.title,...Object.fromEntries(OPTIONS.map(key=>[key,visible(this._config,key)]))};
      const signature=JSON.stringify([l,data,options]);
      this._form.hass=this._hass;
      if(this._form._routerSignature===signature)return;
      this._form._routerSignature=signature;
      this._form.computeLabel=schema=>text[schema.name==="title"?"card_title":schema.name]||schema.name;
      this._form.schema=[{name:"entry_id",selector:{select:{mode:"dropdown",options}}},{name:"title",selector:{text:{}}},...OPTIONS.map(name=>({name,selector:{boolean:{}}}))];
      this._form.data=data;
    }
  }
  if(!customElements.get(EDITOR))customElements.define(EDITOR,RouterCardEditor);
  if(!customElements.get(TAG))customElements.define(TAG,RouterCard);
  window.customCards=window.customCards||[];
  if(!window.customCards.some(card=>card.type===TAG))window.customCards.push({type:TAG,name:"FRITZ!Box Network Insight – Router Monitor",description:"Read-only WAN and DSL measurements",preview:false});
  if(typeof module!=="undefined"&&module.exports)module.exports={RouterCard,RouterCardEditor,TEXT,language,number,duration,formatTimestamp,historyMarkup};
})();
