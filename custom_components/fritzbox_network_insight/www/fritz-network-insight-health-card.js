/* Read-only Network Health card. All assessment and counts come from backend. */
(() => {
  "use strict";
  const TAG="fritz-network-insight-health-card";
  const EDITOR=TAG+"-editor";
  const TILE_OPTIONS=["show_router_tile","show_components_tile","show_fdb_tile","show_wlan_tile","show_port_errors_tile","show_freshness_tile","show_link_stability_tile","show_topology_conflicts_tile","show_rmon_utilization_tile","show_dns_tile","show_history_tile"];
  const DETAIL_OPTIONS=["show_components_details","show_fdb_details","show_wlan_details","show_source_details","show_status_hints","show_port_errors_details","show_freshness_details","show_link_stability_details","show_topology_conflicts_details","show_rmon_utilization_details","show_dns_details","show_history_details"];
  const DISPLAY_OPTIONS=[...TILE_OPTIONS,...DETAIL_OPTIONS];
  const visible=(config,key)=>config[key]!==false;
  const TEXT={
    de:{title:"Netzwerkgesundheit",router:"FRITZ!Box · TR-064",components:"Netzwerkkomponenten",fdb:"FDB-Ergebnisse",wlan:"Schwaches WLAN",online:"Online",offline:"Offline",unknown:"Unbekannt",success:"Erfolgreich",pending:"Ausstehend",failed:"Fehlgeschlagen",no_response:"Keine Antwort",no_observations:"Keine Beobachtungen",discarded:"Verworfen",incomplete:"Unvollständig",not_accepted:"Nicht übernommen",mac_not_verified:"MAC nicht bestätigt",last:"Letzter Erfolg",observed:"Beobachtet",measured:"Mit Messwert",scope:"Letzte gemeldete Werte · keine Echtzeitmessung",sources:"Abfragediagnose",tr064:"TR-064",mesh:"Mesh",snmp:"SNMP",live_port:"Live-Port",icmp:"ICMP",tplink:"TP-Link",wlan_source:"WLAN",none:"Keine Daten",waiting:"Warte auf Gesundheitsdaten …",entry_multiple:"Bitte Integrationseintrag über entry_id auswählen.",missing_data:"Keine Gesundheitsdaten verfügbar.",connection_error:"Verbindung nicht verfügbar.",host_failed:"Hostabfrage nicht erfolgreich; Erreichbarkeit und WLAN derzeit unbekannt.",poor_hint:"Schwach gemäß bestehender WLAN-Qualitätsbewertung",no_weak:"Keine schwachen Signale unter den gemessenen Geräten.",no_fdb:"Keine bekannten SNMP-überwachten Switches.",last_results:"Letzte Ergebnisse je Ziel, keine historische Erfolgsquote"},
    en:{title:"Network Health",router:"FRITZ!Box · TR-064",components:"Network components",fdb:"FDB results",wlan:"Weak Wi-Fi",online:"Online",offline:"Offline",unknown:"Unknown",success:"Successful",pending:"Pending",failed:"Failed",no_response:"No response",no_observations:"No observations",discarded:"Discarded",incomplete:"Incomplete",not_accepted:"Not accepted",mac_not_verified:"MAC not verified",last:"Last success",observed:"Observed",measured:"Measured",scope:"Last reported values · not real-time",sources:"Refresh diagnostics",tr064:"TR-064",mesh:"Mesh",snmp:"SNMP",live_port:"Live port",icmp:"ICMP",tplink:"TP-Link",wlan_source:"Wi-Fi",none:"No data",waiting:"Waiting for health data…",entry_multiple:"Select an integration entry using entry_id.",missing_data:"No health data available.",connection_error:"Connection unavailable.",host_failed:"Host scan unsuccessful; reachability and Wi-Fi currently unknown.",poor_hint:"Weak according to existing Wi-Fi quality classification",no_weak:"No weak signals among measured devices.",no_fdb:"No known SNMP-monitored switches.",last_results:"Latest results per target, not a historical success rate"},
    nl: {"title":"Netwerkgezondheid","router":"FRITZ!Box · TR-064","components":"Netwerkcomponenten","fdb":"FDB-resultaten","wlan":"Zwak wifi-signaal","online":"Online","offline":"Offline","unknown":"Onbekend","success":"Geslaagd","pending":"In behandeling","failed":"Mislukt","no_response":"Geen antwoord","no_observations":"Geen waarnemingen","discarded":"Verworpen","incomplete":"Onvolledig","not_accepted":"Niet geaccepteerd","mac_not_verified":"MAC niet geverifieerd","last":"Laatste succes","observed":"Waargenomen","measured":"Gemeten","scope":"Laatst gemelde waarden · geen realtimegegevens","sources":"Vernieuwingsdiagnose","tr064":"TR-064","mesh":"Mesh","snmp":"SNMP","live_port":"Livepoort","icmp":"ICMP","tplink":"TP-Link","wlan_source":"Wifi","none":"Geen gegevens","waiting":"Wachten op gezondheidsgegevens…","entry_multiple":"Selecteer een integratie-item via entry_id.","missing_data":"Geen gezondheidsgegevens beschikbaar.","connection_error":"Verbinding niet beschikbaar.","host_failed":"Hostscan mislukt; bereikbaarheid en wifi momenteel onbekend.","poor_hint":"Zwak volgens de bestaande wifi-kwaliteitsclassificatie","no_weak":"Geen zwakke signalen onder de gemeten apparaten.","no_fdb":"Geen bekende via SNMP bewaakte switches.","last_results":"Laatste resultaten per doel, geen historisch succespercentage"},
    it: {"title":"Salute della rete","router":"FRITZ!Box · TR-064","components":"Componenti di rete","fdb":"Risultati FDB","wlan":"Wi-Fi debole","online":"Online","offline":"Offline","unknown":"Sconosciuto","success":"Riuscito","pending":"In attesa","failed":"Non riuscito","no_response":"Nessuna risposta","no_observations":"Nessuna osservazione","discarded":"Scartato","incomplete":"Incompleto","not_accepted":"Non accettato","mac_not_verified":"MAC non verificato","last":"Ultimo esito positivo","observed":"Osservato","measured":"Misurato","scope":"Ultimi valori segnalati · non in tempo reale","sources":"Diagnostica aggiornamenti","tr064":"TR-064","mesh":"Mesh","snmp":"SNMP","live_port":"Porta live","icmp":"ICMP","tplink":"TP-Link","wlan_source":"Wi-Fi","none":"Nessun dato","waiting":"In attesa dei dati sullo stato della rete…","entry_multiple":"Seleziona una voce di integrazione tramite entry_id.","missing_data":"Nessun dato sullo stato della rete disponibile.","connection_error":"Connessione non disponibile.","host_failed":"Scansione host non riuscita; raggiungibilità e Wi-Fi attualmente sconosciuti.","poor_hint":"Debole secondo la classificazione esistente della qualità Wi-Fi","no_weak":"Nessun segnale debole tra i dispositivi misurati.","no_fdb":"Nessuno switch noto monitorato tramite SNMP.","last_results":"Ultimi risultati per destinazione, non un tasso di successo storico"},
    fr: {"title":"Santé du réseau","router":"FRITZ!Box · TR-064","components":"Composants réseau","fdb":"Résultats FDB","wlan":"Wi-Fi faible","online":"En ligne","offline":"Hors ligne","unknown":"Inconnu","success":"Réussi","pending":"En attente","failed":"Échec","no_response":"Aucune réponse","no_observations":"Aucune observation","discarded":"Rejeté","incomplete":"Incomplet","not_accepted":"Non accepté","mac_not_verified":"MAC non vérifiée","last":"Dernier succès","observed":"Observé","measured":"Mesuré","scope":"Dernières valeurs signalées · pas en temps réel","sources":"Diagnostic d’actualisation","tr064":"TR-064","mesh":"Mesh","snmp":"SNMP","live_port":"Port en direct","icmp":"ICMP","tplink":"TP-Link","wlan_source":"Wi-Fi","none":"Aucune donnée","waiting":"En attente des données de santé…","entry_multiple":"Sélectionnez une entrée d’intégration via entry_id.","missing_data":"Aucune donnée de santé disponible.","connection_error":"Connexion indisponible.","host_failed":"Analyse des hôtes échouée ; accessibilité et Wi-Fi actuellement inconnus.","poor_hint":"Faible selon la classification existante de la qualité Wi-Fi","no_weak":"Aucun signal faible parmi les appareils mesurés.","no_fdb":"Aucun switch connu surveillé par SNMP.","last_results":"Derniers résultats par cible, pas de taux de réussite historique"},
    pl: {"title":"Stan sieci","router":"FRITZ!Box · TR-064","components":"Komponenty sieciowe","fdb":"Wyniki FDB","wlan":"Słabe Wi-Fi","online":"Online","offline":"Offline","unknown":"Nieznany","success":"Powiodło się","pending":"Oczekujący","failed":"Niepowodzenie","no_response":"Brak odpowiedzi","no_observations":"Brak obserwacji","discarded":"Odrzucono","incomplete":"Niepełne","not_accepted":"Nie zaakceptowano","mac_not_verified":"MAC niezweryfikowany","last":"Ostatni sukces","observed":"Zaobserwowano","measured":"Zmierzone","scope":"Ostatnio zgłoszone wartości · nie w czasie rzeczywistym","sources":"Diagnostyka odświeżania","tr064":"TR-064","mesh":"Mesh","snmp":"SNMP","live_port":"Port na żywo","icmp":"ICMP","tplink":"TP-Link","wlan_source":"Wi-Fi","none":"Brak danych","waiting":"Oczekiwanie na dane o stanie sieci…","entry_multiple":"Wybierz wpis integracji za pomocą entry_id.","missing_data":"Brak danych o stanie sieci.","connection_error":"Połączenie niedostępne.","host_failed":"Skanowanie hostów nieudane; dostępność i Wi-Fi obecnie nieznane.","poor_hint":"Słaby według istniejącej klasyfikacji jakości Wi-Fi","no_weak":"Brak słabych sygnałów wśród zmierzonych urządzeń.","no_fdb":"Brak znanych przełączników monitorowanych przez SNMP.","last_results":"Ostatnie wyniki dla każdego celu, nie historyczny wskaźnik powodzenia"},
    es: {"title":"Salud de la red","router":"FRITZ!Box · TR-064","components":"Componentes de red","fdb":"Resultados FDB","wlan":"Wi-Fi débil","online":"En línea","offline":"Sin conexión","unknown":"Desconocido","success":"Correcto","pending":"Pendiente","failed":"Fallido","no_response":"Sin respuesta","no_observations":"Sin observaciones","discarded":"Descartado","incomplete":"Incompleto","not_accepted":"No aceptado","mac_not_verified":"MAC no verificada","last":"Último éxito","observed":"Observado","measured":"Medido","scope":"Últimos valores informados · no en tiempo real","sources":"Diagnóstico de actualización","tr064":"TR-064","mesh":"Mesh","snmp":"SNMP","live_port":"Puerto en directo","icmp":"ICMP","tplink":"TP-Link","wlan_source":"Wi-Fi","none":"Sin datos","waiting":"Esperando datos de salud…","entry_multiple":"Selecciona una entrada de integración mediante entry_id.","missing_data":"No hay datos de salud disponibles.","connection_error":"Conexión no disponible.","host_failed":"Escaneo de hosts fallido; accesibilidad y Wi-Fi desconocidos actualmente.","poor_hint":"Débil según la clasificación existente de calidad Wi-Fi","no_weak":"Sin señales débiles entre los dispositivos medidos.","no_fdb":"No hay switches conocidos supervisados por SNMP.","last_results":"Últimos resultados por destino, no una tasa histórica de éxito"}
  };
  const EDITOR_TEXT={
    de:{entry:"Integrationseintrag",automatic:"Automatische Auswahl",loading:"Integrationseinträge werden geladen …",error:"Integrationseinträge konnten nicht geladen werden.",retry:"Erneut versuchen",empty:"Keine Integrationseinträge verfügbar.",multiple:"Bitte einen Integrationseintrag auswählen.",missing:"Gespeicherter Eintrag",title:"Kartentitel",tiles:"Übersichtskacheln",details:"Detailinformationen",show_router_tile:"FRITZ!Box-Status",show_components_tile:"Netzwerkkomponenten",show_fdb_tile:"FDB-Ergebnisse",show_wlan_tile:"WLAN-Signalqualität",show_components_details:"Netzwerkkomponenten",show_fdb_details:"FDB-Diagnose",show_wlan_details:"Schwache WLAN-Signale",show_source_details:"Abfragediagnose",show_status_hints:"Allgemeine Statushinweise",no_sections:"Keine Anzeigebereiche ausgewählt."},
    en:{entry:"Integration entry",automatic:"Automatic selection",loading:"Loading integration entries…",error:"Could not load integration entries.",retry:"Retry",empty:"No integration entries available.",multiple:"Please select an integration entry.",missing:"Saved entry",title:"Card title",tiles:"Overview tiles",details:"Detail information",show_router_tile:"FRITZ!Box status",show_components_tile:"Network components",show_fdb_tile:"FDB results",show_wlan_tile:"Wi-Fi signal quality",show_components_details:"Network components",show_fdb_details:"FDB diagnostics",show_wlan_details:"Weak Wi-Fi signals",show_source_details:"Refresh diagnostics",show_status_hints:"General status hints",no_sections:"No display sections selected."},
    nl: {"entry":"Integratie-item","automatic":"Automatische selectie","loading":"Integratie-items laden…","error":"Integratie-items konden niet worden geladen.","retry":"Opnieuw proberen","empty":"Geen integratie-items beschikbaar.","multiple":"Selecteer een integratie-item.","missing":"Opgeslagen item","title":"Kaarttitel","tiles":"Overzichtstegels","details":"Detailinformatie","show_router_tile":"FRITZ!Box-status","show_components_tile":"Netwerkcomponenten","show_fdb_tile":"FDB-resultaten","show_wlan_tile":"Wifi-signaalkwaliteit","show_components_details":"Netwerkcomponenten","show_fdb_details":"FDB-diagnose","show_wlan_details":"Zwakke wifi-signalen","show_source_details":"Vernieuwingsdiagnose","show_status_hints":"Algemene statusmeldingen","no_sections":"Geen weergavesecties geselecteerd."},
    it: {"entry":"Voce di integrazione","automatic":"Selezione automatica","loading":"Caricamento voci di integrazione…","error":"Impossibile caricare le voci di integrazione.","retry":"Riprova","empty":"Nessuna voce di integrazione disponibile.","multiple":"Seleziona una voce di integrazione.","missing":"Voce salvata","title":"Titolo scheda","tiles":"Riquadri di riepilogo","details":"Informazioni dettagliate","show_router_tile":"Stato FRITZ!Box","show_components_tile":"Componenti di rete","show_fdb_tile":"Risultati FDB","show_wlan_tile":"Qualità del segnale Wi-Fi","show_components_details":"Componenti di rete","show_fdb_details":"Diagnostica FDB","show_wlan_details":"Segnali Wi-Fi deboli","show_source_details":"Diagnostica aggiornamenti","show_status_hints":"Indicazioni generali sullo stato","no_sections":"Nessuna sezione di visualizzazione selezionata."},
    fr: {"entry":"Entrée d’intégration","automatic":"Sélection automatique","loading":"Chargement des entrées d’intégration…","error":"Impossible de charger les entrées d’intégration.","retry":"Réessayer","empty":"Aucune entrée d’intégration disponible.","multiple":"Veuillez sélectionner une entrée d’intégration.","missing":"Entrée enregistrée","title":"Titre de la carte","tiles":"Vignettes d’aperçu","details":"Informations détaillées","show_router_tile":"État de la FRITZ!Box","show_components_tile":"Composants réseau","show_fdb_tile":"Résultats FDB","show_wlan_tile":"Qualité du signal Wi-Fi","show_components_details":"Composants réseau","show_fdb_details":"Diagnostic FDB","show_wlan_details":"Signaux Wi-Fi faibles","show_source_details":"Diagnostic d’actualisation","show_status_hints":"Indications générales d’état","no_sections":"Aucune section d’affichage sélectionnée."},
    pl: {"entry":"Wpis integracji","automatic":"Automatyczny wybór","loading":"Wczytywanie wpisów integracji…","error":"Nie udało się wczytać wpisów integracji.","retry":"Spróbuj ponownie","empty":"Brak dostępnych wpisów integracji.","multiple":"Wybierz wpis integracji.","missing":"Zapisany wpis","title":"Tytuł karty","tiles":"Kafelki przeglądu","details":"Informacje szczegółowe","show_router_tile":"Stan FRITZ!Box","show_components_tile":"Komponenty sieciowe","show_fdb_tile":"Wyniki FDB","show_wlan_tile":"Jakość sygnału Wi-Fi","show_components_details":"Komponenty sieciowe","show_fdb_details":"Diagnostyka FDB","show_wlan_details":"Słabe sygnały Wi-Fi","show_source_details":"Diagnostyka odświeżania","show_status_hints":"Ogólne wskazówki o stanie","no_sections":"Nie wybrano sekcji wyświetlania."},
    es: {"entry":"Entrada de integración","automatic":"Selección automática","loading":"Cargando entradas de integración…","error":"No se pudieron cargar las entradas de integración.","retry":"Reintentar","empty":"No hay entradas de integración disponibles.","multiple":"Selecciona una entrada de integración.","missing":"Entrada guardada","title":"Título de la tarjeta","tiles":"Mosaicos de resumen","details":"Información detallada","show_router_tile":"Estado de FRITZ!Box","show_components_tile":"Componentes de red","show_fdb_tile":"Resultados FDB","show_wlan_tile":"Calidad de señal Wi-Fi","show_components_details":"Componentes de red","show_fdb_details":"Diagnóstico FDB","show_wlan_details":"Señales Wi-Fi débiles","show_source_details":"Diagnóstico de actualización","show_status_hints":"Indicaciones generales de estado","no_sections":"No hay secciones de visualización seleccionadas."}
  };
  const PORT_TEXT={
    de:{title:"Portfehler und Discards",warning:"Auffällig",ok:"Keine neuen Fehler",unknown:"Unbekannt",partial:"Unvollständig",switches:"Switches ohne aktuelle Messung",none:"Keine auswertbaren Ports",scope:"Zählerzuwachs je gültigem Messintervall · FCS nicht zu RX-Fehlern addieren",if_in_errors:"RX-Fehler",if_out_errors:"TX-Fehler",if_in_discards:"RX-Discards",if_out_discards:"TX-Discards",dot3_fcs_errors:"FCS-Fehler"},
    en:{title:"Port errors and discards",warning:"Attention",ok:"No new errors",unknown:"Unknown",partial:"Incomplete",switches:"Switches without current sample",none:"No assessable ports",scope:"Counter increments per valid measurement interval · FCS not added to RX errors",if_in_errors:"RX errors",if_out_errors:"TX errors",if_in_discards:"RX discards",if_out_discards:"TX discards",dot3_fcs_errors:"FCS errors"},
    nl: {"title":"Poortfouten en verworpen pakketten","warning":"Let op","ok":"Geen nieuwe fouten","unknown":"Onbekend","partial":"Onvolledig","switches":"Switches zonder actuele meting","none":"Geen beoordeelbare poorten","scope":"Tellertoenames per geldig meetinterval · FCS niet opgeteld bij RX-fouten","if_in_errors":"RX-fouten","if_out_errors":"TX-fouten","if_in_discards":"Verworpen RX","if_out_discards":"Verworpen TX","dot3_fcs_errors":"FCS-fouten"},
    it: {"title":"Errori e scarti delle porte","warning":"Attenzione","ok":"Nessun nuovo errore","unknown":"Sconosciuto","partial":"Incompleto","switches":"Switch senza campione attuale","none":"Nessuna porta valutabile","scope":"Incrementi dei contatori per intervallo di misura valido · FCS non sommati agli errori RX","if_in_errors":"Errori RX","if_out_errors":"Errori TX","if_in_discards":"Scarti RX","if_out_discards":"Scarti TX","dot3_fcs_errors":"Errori FCS"},
    fr: {"title":"Erreurs et rejets des ports","warning":"Attention","ok":"Aucune nouvelle erreur","unknown":"Inconnu","partial":"Incomplet","switches":"Switches sans mesure actuelle","none":"Aucun port évaluable","scope":"Incréments de compteurs par intervalle de mesure valide · FCS non ajoutés aux erreurs RX","if_in_errors":"Erreurs RX","if_out_errors":"Erreurs TX","if_in_discards":"Rejets RX","if_out_discards":"Rejets TX","dot3_fcs_errors":"Erreurs FCS"},
    pl: {"title":"Błędy i odrzucenia portów","warning":"Uwaga","ok":"Brak nowych błędów","unknown":"Nieznany","partial":"Niepełne","switches":"Przełączniki bez aktualnej próbki","none":"Brak portów możliwych do oceny","scope":"Przyrost liczników na prawidłowy interwał pomiarowy · FCS nie są dodawane do błędów RX","if_in_errors":"Błędy RX","if_out_errors":"Błędy TX","if_in_discards":"Odrzucenia RX","if_out_discards":"Odrzucenia TX","dot3_fcs_errors":"Błędy FCS"},
    es: {"title":"Errores y descartes de puertos","warning":"Atención","ok":"Sin errores nuevos","unknown":"Desconocido","partial":"Incompleto","switches":"Switches sin muestra actual","none":"No hay puertos evaluables","scope":"Incrementos de contadores por intervalo válido · FCS no sumados a errores RX","if_in_errors":"Errores RX","if_out_errors":"Errores TX","if_in_discards":"Descartes RX","if_out_discards":"Descartes TX","dot3_fcs_errors":"Errores FCS"}
  };
  for(const l of ["de","en","nl","it","fr","pl","es"]){
    EDITOR_TEXT[l].show_port_errors_tile=PORT_TEXT[l].title;
    EDITOR_TEXT[l].show_port_errors_details=PORT_TEXT[l].title;
    TEXT[l].port_errors=PORT_TEXT[l].title;
  }
  const FRESH_TEXT={
    de:{title:"Datenaktualität",fresh:"Aktuell",stale:"Veraltet",pending:"Abfrage läuft",unknown:"Unbekannt",empty:"Keine Beobachtungen",limit:"Warngrenze",result:"Letzte Abfrage",scope:"Letzte erfolgreiche Beobachtung je Ziel · Bewertung bei vorhandenen Aktualisierungen",minute:"Min."},
    en:{title:"Data freshness",fresh:"Current",stale:"Stale",pending:"Query pending",unknown:"Unknown",empty:"No observations",limit:"Warning threshold",result:"Latest query",scope:"Last successful observation per target · assessed on existing updates",minute:"min"},
    nl: {"title":"Actualiteit van gegevens","fresh":"Actueel","stale":"Verouderd","pending":"Query in behandeling","unknown":"Onbekend","empty":"Geen waarnemingen","limit":"Waarschuwingsdrempel","result":"Laatste query","scope":"Laatste geslaagde waarneming per doel · beoordeeld bij bestaande updates","minute":"min"},
    it: {"title":"Attualità dei dati","fresh":"Attuale","stale":"Obsoleto","pending":"Interrogazione in corso","unknown":"Sconosciuto","empty":"Nessuna osservazione","limit":"Soglia di avviso","result":"Ultima interrogazione","scope":"Ultima osservazione riuscita per destinazione · valutata sugli aggiornamenti esistenti","minute":"min"},
    fr: {"title":"Fraîcheur des données","fresh":"À jour","stale":"Obsolète","pending":"Requête en attente","unknown":"Inconnu","empty":"Aucune observation","limit":"Seuil d’alerte","result":"Dernière requête","scope":"Dernière observation réussie par cible · évaluée lors des actualisations existantes","minute":"min"},
    pl: {"title":"Aktualność danych","fresh":"Aktualny","stale":"Nieaktualny","pending":"Zapytanie w toku","unknown":"Nieznany","empty":"Brak obserwacji","limit":"Próg ostrzeżenia","result":"Ostatnie zapytanie","scope":"Ostatnia udana obserwacja każdego celu · oceniana przy istniejących aktualizacjach","minute":"min"},
    es: {"title":"Actualidad de los datos","fresh":"Actual","stale":"Obsoleto","pending":"Consulta pendiente","unknown":"Desconocido","empty":"Sin observaciones","limit":"Umbral de advertencia","result":"Última consulta","scope":"Última observación correcta por destino · evaluada en las actualizaciones existentes","minute":"min"}
  };
  for(const l of ["de","en","nl","it","fr","pl","es"]){
    EDITOR_TEXT[l].show_freshness_tile=FRESH_TEXT[l].title;
    EDITOR_TEXT[l].show_freshness_details=FRESH_TEXT[l].title;
    TEXT[l].freshness=FRESH_TEXT[l].title;
  }
  const LINK_TEXT={
    de:{title:"Verbindungsstabilität",warning:"Auffällig",ok:"Keine häufigen Wechsel",observing:"Beobachtung läuft",unknown:"Unbekannt",up:"Verbunden",down:"Nicht verbunden",changes:"Beobachtete Link-Wechsel",coverage:"Beobachtungsdauer",last:"Letzter erkannter Wechsel",switches:"Switches ohne aktuelle Messung",scope:"Nur beobachtete Zustandswechsel physischer Switch-Ports; kein Nachweis eines Defekts",threshold:"Warngrenze",window:"Zeitfenster",none:"Keine auswertbaren Ports"},
    en:{title:"Link stability",warning:"Attention",ok:"No frequent changes",observing:"Observing",unknown:"Unknown",up:"Connected",down:"Disconnected",changes:"Observed link changes",coverage:"Observation duration",last:"Last detected change",switches:"Switches without current sample",scope:"Only observed physical switch-port state changes; not proof of a fault",threshold:"Warning threshold",window:"Time window",none:"No assessable ports"},
    nl: {"title":"Verbindingsstabiliteit","warning":"Let op","ok":"Geen frequente wijzigingen","observing":"Waarneming loopt","unknown":"Onbekend","up":"Verbonden","down":"Niet verbonden","changes":"Waargenomen verbindingswijzigingen","coverage":"Waarnemingsduur","last":"Laatst gedetecteerde wijziging","switches":"Switches zonder actuele meting","scope":"Alleen waargenomen statuswijzigingen van fysieke switchpoorten; geen bewijs van een defect","threshold":"Waarschuwingsdrempel","window":"Tijdvenster","none":"Geen beoordeelbare poorten"},
    it: {"title":"Stabilità del collegamento","warning":"Attenzione","ok":"Nessun cambiamento frequente","observing":"Osservazione in corso","unknown":"Sconosciuto","up":"Connesso","down":"Disconnesso","changes":"Cambiamenti di collegamento osservati","coverage":"Durata osservazione","last":"Ultimo cambiamento rilevato","switches":"Switch senza campione attuale","scope":"Solo cambiamenti di stato osservati delle porte fisiche dello switch; non prova di un guasto","threshold":"Soglia di avviso","window":"Finestra temporale","none":"Nessuna porta valutabile"},
    fr: {"title":"Stabilité des liens","warning":"Attention","ok":"Aucun changement fréquent","observing":"Observation en cours","unknown":"Inconnu","up":"Connecté","down":"Déconnecté","changes":"Changements de lien observés","coverage":"Durée d’observation","last":"Dernier changement détecté","switches":"Switches sans mesure actuelle","scope":"Uniquement les changements d’état observés des ports physiques ; pas une preuve de panne","threshold":"Seuil d’alerte","window":"Fenêtre temporelle","none":"Aucun port évaluable"},
    pl: {"title":"Stabilność łączy","warning":"Uwaga","ok":"Brak częstych zmian","observing":"Obserwacja w toku","unknown":"Nieznany","up":"Połączony","down":"Rozłączony","changes":"Zaobserwowane zmiany łącza","coverage":"Czas obserwacji","last":"Ostatnia wykryta zmiana","switches":"Przełączniki bez aktualnej próbki","scope":"Tylko zaobserwowane zmiany stanu fizycznych portów przełącznika; nie dowód usterki","threshold":"Próg ostrzeżenia","window":"Okno czasowe","none":"Brak portów możliwych do oceny"},
    es: {"title":"Estabilidad de enlaces","warning":"Atención","ok":"Sin cambios frecuentes","observing":"Observando","unknown":"Desconocido","up":"Conectado","down":"Desconectado","changes":"Cambios de enlace observados","coverage":"Duración de observación","last":"Último cambio detectado","switches":"Switches sin muestra actual","scope":"Solo cambios de estado observados de puertos físicos del switch; no demuestran un fallo","threshold":"Umbral de advertencia","window":"Ventana temporal","none":"No hay puertos evaluables"}
  };
  for(const l of ["de","en","nl","it","fr","pl","es"]){
    EDITOR_TEXT[l].show_link_stability_tile=LINK_TEXT[l].title;
    EDITOR_TEXT[l].show_link_stability_details=LINK_TEXT[l].title;
    TEXT[l].link_stability=LINK_TEXT[l].title;
  }
  const TOPO_TEXT={
    de:{title:"Topologiekonflikte",warning:"Warnung",info:"Hinweis",ok:"Keine gemeldeten Konflikte",unknown:"Unbekannt",multiple_wlan_parents:"Mehrere WLAN-Zugangspunkte gemeldet",unknown_mesh_medium:"Unbekannter Mesh-Verbindungstyp",parents:"Gemeldete Zugangspunkte",medium:"Gemeldeter Verbindungstyp",unresolved:"Nicht aufgelöste Mesh-Verbindungen",scope:"Vorhandene Konfliktmeldungen des zentralen Topologiemodells · keine neue Gerätezuordnung"},
    en:{title:"Topology conflicts",warning:"Warning",info:"Information",ok:"No reported conflicts",unknown:"Unknown",multiple_wlan_parents:"Multiple Wi-Fi access points reported",unknown_mesh_medium:"Unknown mesh connection type",parents:"Reported access points",medium:"Reported connection type",unresolved:"Unresolved mesh links",scope:"Existing central topology conflict diagnostics · no new device assignment"},
    nl: {"title":"Topologieconflicten","warning":"Waarschuwing","info":"Informatie","ok":"Geen gemelde conflicten","unknown":"Onbekend","multiple_wlan_parents":"Meerdere wifi-toegangspunten gemeld","unknown_mesh_medium":"Onbekend mesh-verbindingstype","parents":"Gemelde toegangspunten","medium":"Gemeld verbindingstype","unresolved":"Onopgeloste mesh-verbindingen","scope":"Bestaande centrale topologieconflictdiagnose · geen nieuwe apparaattoewijzing"},
    it: {"title":"Conflitti di topologia","warning":"Avviso","info":"Informazioni","ok":"Nessun conflitto segnalato","unknown":"Sconosciuto","multiple_wlan_parents":"Più access point Wi-Fi segnalati","unknown_mesh_medium":"Tipo di connessione mesh sconosciuto","parents":"Access point segnalati","medium":"Tipo di connessione segnalato","unresolved":"Collegamenti mesh non risolti","scope":"Diagnostica esistente dei conflitti della topologia centrale · nessuna nuova assegnazione dei dispositivi"},
    fr: {"title":"Conflits de topologie","warning":"Avertissement","info":"Information","ok":"Aucun conflit signalé","unknown":"Inconnu","multiple_wlan_parents":"Plusieurs points d’accès Wi-Fi signalés","unknown_mesh_medium":"Type de connexion mesh inconnu","parents":"Points d’accès signalés","medium":"Type de connexion signalé","unresolved":"Liens mesh non résolus","scope":"Diagnostic existant des conflits de topologie centrale · aucune nouvelle attribution d’appareil"},
    pl: {"title":"Konflikty topologii","warning":"Ostrzeżenie","info":"Informacja","ok":"Brak zgłoszonych konfliktów","unknown":"Nieznany","multiple_wlan_parents":"Zgłoszono wiele punktów dostępu Wi-Fi","unknown_mesh_medium":"Nieznany typ połączenia mesh","parents":"Zgłoszone punkty dostępu","medium":"Zgłoszony typ połączenia","unresolved":"Nierozwiązane połączenia mesh","scope":"Istniejąca centralna diagnostyka konfliktów topologii · bez nowego przypisywania urządzeń"},
    es: {"title":"Conflictos de topología","warning":"Advertencia","info":"Información","ok":"Sin conflictos informados","unknown":"Desconocido","multiple_wlan_parents":"Varios puntos de acceso Wi-Fi informados","unknown_mesh_medium":"Tipo de conexión mesh desconocido","parents":"Puntos de acceso informados","medium":"Tipo de conexión informado","unresolved":"Enlaces mesh sin resolver","scope":"Diagnóstico existente de conflictos de topología central · sin nueva asignación de dispositivos"}
  };
  for(const l of ["de","en","nl","it","fr","pl","es"]){
    EDITOR_TEXT[l].show_topology_conflicts_tile=TOPO_TEXT[l].title;
    EDITOR_TEXT[l].show_topology_conflicts_details=TOPO_TEXT[l].title;
    TEXT[l].topology_conflicts=TOPO_TEXT[l].title;
  }
  const RMON_HEALTH_TEXT={
    de:{title:"RMON-Portauslastung",warning:"Hohe Auslastung",ok:"Keine anhaltend hohe Last",unknown:"Unbekannt",threshold:"Warngrenze",window:"Mindestzeitfenster",coverage:"Ausgewertete Messdauer",latest:"Letztes Intervall",peak:"Maximum",mean:"Mittelwert",end:"Messzeitraum bis",without_controls:"Switches ohne aktive RMON-Verläufe",unknown_switches:"Switches ohne aktuelle RMON-Daten",scope:"Nur validierte, zusammenhängende RMON-Intervalle; Auslastung je Messintervall, keine Momentanwerte",none:"Keine auswertbaren RMON-Verläufe"},
    en:{title:"RMON port utilization",warning:"High utilization",ok:"No sustained high load",unknown:"Unknown",threshold:"Warning threshold",window:"Minimum window",coverage:"Evaluated sample duration",latest:"Latest interval",peak:"Maximum",mean:"Mean",end:"Measurement period end",without_controls:"Switches without active RMON histories",unknown_switches:"Switches without current RMON data",scope:"Validated contiguous RMON intervals only; utilization per interval, not instantaneous values",none:"No assessable RMON histories"},
    nl: {"title":"RMON-poortbenutting","warning":"Hoge benutting","ok":"Geen aanhoudend hoge belasting","unknown":"Onbekend","threshold":"Waarschuwingsdrempel","window":"Minimaal tijdvenster","coverage":"Beoordeelde meetduur","latest":"Laatste interval","peak":"Maximum","mean":"Gemiddelde","end":"Einde meetperiode","without_controls":"Switches zonder actieve RMON-geschiedenis","unknown_switches":"Switches zonder actuele RMON-gegevens","scope":"Alleen gevalideerde aaneengesloten RMON-intervallen; benutting per interval, geen momentwaarden","none":"Geen beoordeelbare RMON-geschiedenis"},
    it: {"title":"Utilizzo porte RMON","warning":"Utilizzo elevato","ok":"Nessun carico elevato persistente","unknown":"Sconosciuto","threshold":"Soglia di avviso","window":"Finestra minima","coverage":"Durata dei campioni valutati","latest":"Ultimo intervallo","peak":"Massimo","mean":"Media","end":"Fine periodo di misurazione","without_controls":"Switch senza cronologia RMON attiva","unknown_switches":"Switch senza dati RMON attuali","scope":"Solo intervalli RMON contigui convalidati; utilizzo per intervallo, non valori istantanei","none":"Nessuna cronologia RMON valutabile"},
    fr: {"title":"Utilisation des ports RMON","warning":"Utilisation élevée","ok":"Aucune charge élevée persistante","unknown":"Inconnu","threshold":"Seuil d’alerte","window":"Fenêtre minimale","coverage":"Durée des échantillons évalués","latest":"Dernier intervalle","peak":"Maximum","mean":"Moyenne","end":"Fin de période de mesure","without_controls":"Switches sans historique RMON actif","unknown_switches":"Switches sans données RMON actuelles","scope":"Uniquement les intervalles RMON contigus validés ; utilisation par intervalle, pas de valeurs instantanées","none":"Aucun historique RMON évaluable"},
    pl: {"title":"Wykorzystanie portów RMON","warning":"Wysokie wykorzystanie","ok":"Brak utrzymującego się wysokiego obciążenia","unknown":"Nieznany","threshold":"Próg ostrzeżenia","window":"Minimalne okno","coverage":"Czas ocenianych próbek","latest":"Ostatni interwał","peak":"Maksimum","mean":"Średnia","end":"Koniec okresu pomiarowego","without_controls":"Przełączniki bez aktywnej historii RMON","unknown_switches":"Przełączniki bez aktualnych danych RMON","scope":"Tylko zweryfikowane ciągłe interwały RMON; wykorzystanie na interwał, nie wartości chwilowe","none":"Brak historii RMON możliwej do oceny"},
    es: {"title":"Utilización de puertos RMON","warning":"Utilización alta","ok":"Sin carga alta sostenida","unknown":"Desconocido","threshold":"Umbral de advertencia","window":"Ventana mínima","coverage":"Duración de muestras evaluadas","latest":"Último intervalo","peak":"Máximo","mean":"Media","end":"Fin del período de medición","without_controls":"Switches sin historiales RMON activos","unknown_switches":"Switches sin datos RMON actuales","scope":"Solo intervalos RMON contiguos validados; utilización por intervalo, no valores instantáneos","none":"No hay historiales RMON evaluables"}
  };
  for(const l of ["de","en","nl","it","fr","pl","es"]){
    EDITOR_TEXT[l].show_rmon_utilization_tile=RMON_HEALTH_TEXT[l].title;
    EDITOR_TEXT[l].show_rmon_utilization_details=RMON_HEALTH_TEXT[l].title;
    TEXT[l].rmon_utilization=RMON_HEALTH_TEXT[l].title;
  }
  const HISTORY_TEXT={
    de:{title:"Gesundheitsverlauf",clear:"Verlauf leeren",confirm:"Alle behobenen Vorgänge dauerhaft löschen? Offene und nicht überprüfbare Warnungen bleiben erhalten.",clearing:"Wird geleert …",clear_error:"Verlauf konnte nicht dauerhaft gelöscht werden. Bitte erneut versuchen.",active:"Aktiv",unconfirmed:"Nicht überprüfbar",resolved:"Behoben",unknown:"Unbekannt",started:"Erkannt am",changed:"Letzte Zustandsänderung",duration:"Zeit zwischen Meldungen",gap:"Messunterbrechung · Dauer nicht sicher bestimmbar",details:"Was ist passiert?",scope:"Nur Zustandsänderungen bereits erkannter Warnungen · Zeitpunkte der Erkennung",none:"Noch keine erkannten Warnungsvorgänge",storage:"Verlauf wird derzeit nur im Arbeitsspeicher gehalten",capacity:"Speichergrenze für offene Vorgänge erreicht",limit:"Angezeigte Vorgänge",router_query:"FRITZ!Box-Abfrage fehlgeschlagen",component_offline:"Netzwerkkomponente offline",fdb_query:"FDB-Abfrage fehlgeschlagen",weak_wifi:"Schwaches WLAN-Signal",port_health:"Portfehler und Discards",freshness:"Veraltete Daten",link_stability:"Häufige Link-Wechsel",topology_conflicts:"Topologiekonflikte",rmon_utilization:"Anhaltend hohe RMON-Auslastung",router:"FRITZ!Box",result:"Abfrageergebnis",value:"Signal",source:"Datenquelle",last_success:"Letzter Erfolg",changes:"Beobachtete Link-Wechsel",warning:"Warnungen",devices:"Betroffene Geräte",parents:"Zugangspunkte",latest_percent:"Letztes Intervall",peak_percent:"Maximum",mean_percent:"Mittelwert",coverage_seconds:"Messdauer"},
    en:{title:"Health history",clear:"Clear history",confirm:"Permanently delete all resolved episodes? Active and unconfirmed warnings are retained.",clearing:"Clearing …",clear_error:"History could not be permanently cleared. Please try again.",active:"Active",unconfirmed:"Unconfirmed",resolved:"Resolved",unknown:"Unknown",started:"Detected at",changed:"Last state change",duration:"Time between detections",gap:"Observation gap · duration cannot be established reliably",details:"What happened?",scope:"State changes of detected warnings only · detection timestamps",none:"No warning episodes detected yet",storage:"History is currently held in memory only",capacity:"Open episode storage limit reached",limit:"Displayed episodes",router_query:"FRITZ!Box query failed",component_offline:"Network component offline",fdb_query:"FDB query failed",weak_wifi:"Weak Wi-Fi signal",port_health:"Port errors and discards",freshness:"Stale data",link_stability:"Frequent link changes",topology_conflicts:"Topology conflicts",rmon_utilization:"Sustained high RMON utilization",router:"FRITZ!Box",result:"Query result",value:"Signal",source:"Data source",last_success:"Last success",changes:"Observed link changes",warning:"Warnings",devices:"Affected devices",parents:"Access points",latest_percent:"Latest interval",peak_percent:"Maximum",mean_percent:"Mean",coverage_seconds:"Sample duration"},
    nl: {"title":"Gezondheidsgeschiedenis","clear":"Geschiedenis wissen","confirm":"Alle opgeloste gebeurtenissen definitief verwijderen? Actieve en onbevestigde waarschuwingen blijven behouden.","clearing":"Wissen…","clear_error":"Geschiedenis kon niet definitief worden gewist. Probeer het opnieuw.","active":"Actief","unconfirmed":"Onbevestigd","resolved":"Opgelost","unknown":"Onbekend","started":"Gedetecteerd op","changed":"Laatste statuswijziging","duration":"Tijd tussen detecties","gap":"Waarnemingsonderbreking · duur niet betrouwbaar vast te stellen","details":"Wat is er gebeurd?","scope":"Alleen statuswijzigingen van gedetecteerde waarschuwingen · detectietijdstippen","none":"Nog geen waarschuwingen gedetecteerd","storage":"Geschiedenis wordt momenteel alleen in het geheugen bewaard","capacity":"Opslaglimiet voor open gebeurtenissen bereikt","limit":"Getoonde gebeurtenissen","router_query":"FRITZ!Box-query mislukt","component_offline":"Netwerkcomponent offline","fdb_query":"FDB-query mislukt","weak_wifi":"Zwak wifi-signaal","port_health":"Poortfouten en verworpen pakketten","freshness":"Verouderde gegevens","link_stability":"Frequente verbindingswijzigingen","topology_conflicts":"Topologieconflicten","rmon_utilization":"Aanhoudend hoge RMON-benutting","router":"FRITZ!Box","result":"Aanvraagresultaat","value":"Signaal","source":"Gegevensbron","last_success":"Laatste succes","changes":"Waargenomen verbindingswijzigingen","warning":"Waarschuwingen","devices":"Betrokken apparaten","parents":"Toegangspunten","latest_percent":"Laatste interval","peak_percent":"Maximum","mean_percent":"Gemiddelde","coverage_seconds":"Meetduur"},
    it: {"title":"Cronologia dello stato della rete","clear":"Cancella cronologia","confirm":"Eliminare definitivamente tutti gli episodi risolti? Gli avvisi attivi e non confermati vengono conservati.","clearing":"Cancellazione…","clear_error":"Impossibile cancellare definitivamente la cronologia. Riprova.","active":"Attivo","unconfirmed":"Non confermato","resolved":"Risolto","unknown":"Sconosciuto","started":"Rilevato il","changed":"Ultimo cambio di stato","duration":"Tempo tra rilevamenti","gap":"Interruzione delle osservazioni · durata non determinabile con affidabilità","details":"Cosa è successo?","scope":"Solo cambiamenti di stato degli avvisi rilevati · orari di rilevamento","none":"Nessun episodio di avviso ancora rilevato","storage":"La cronologia è attualmente conservata solo in memoria","capacity":"Limite di archiviazione degli episodi aperti raggiunto","limit":"Episodi visualizzati","router_query":"Interrogazione FRITZ!Box non riuscita","component_offline":"Componente di rete offline","fdb_query":"Interrogazione FDB non riuscita","weak_wifi":"Segnale Wi-Fi debole","port_health":"Errori e scarti delle porte","freshness":"Dati obsoleti","link_stability":"Cambiamenti frequenti del collegamento","topology_conflicts":"Conflitti di topologia","rmon_utilization":"Utilizzo RMON elevato persistente","router":"FRITZ!Box","result":"Risultato query","value":"Segnale","source":"Fonte dati","last_success":"Ultimo esito positivo","changes":"Cambiamenti di collegamento osservati","warning":"Avvisi","devices":"Dispositivi interessati","parents":"Punti di accesso","latest_percent":"Ultimo intervallo","peak_percent":"Massimo","mean_percent":"Media","coverage_seconds":"Durata campione"},
    fr: {"title":"Historique de santé","clear":"Effacer l’historique","confirm":"Supprimer définitivement tous les épisodes résolus ? Les avertissements actifs et non confirmés sont conservés.","clearing":"Effacement…","clear_error":"Impossible d’effacer définitivement l’historique. Veuillez réessayer.","active":"Actif","unconfirmed":"Non confirmé","resolved":"Résolu","unknown":"Inconnu","started":"Détecté le","changed":"Dernier changement d’état","duration":"Temps entre détections","gap":"Interruption d’observation · durée impossible à établir de façon fiable","details":"Que s’est-il passé ?","scope":"Uniquement les changements d’état des avertissements détectés · horodatage de détection","none":"Aucun épisode d’alerte détecté pour le moment","storage":"L’historique est actuellement conservé uniquement en mémoire","capacity":"Limite de stockage des épisodes ouverts atteinte","limit":"Épisodes affichés","router_query":"Requête FRITZ!Box échouée","component_offline":"Composant réseau hors ligne","fdb_query":"Requête FDB échouée","weak_wifi":"Signal Wi-Fi faible","port_health":"Erreurs et rejets des ports","freshness":"Données obsolètes","link_stability":"Changements de lien fréquents","topology_conflicts":"Conflits de topologie","rmon_utilization":"Utilisation RMON élevée persistante","router":"FRITZ!Box","result":"Résultat de la requête","value":"Signal","source":"Source de données","last_success":"Dernier succès","changes":"Changements de lien observés","warning":"Avertissements","devices":"Appareils concernés","parents":"Points d'accès","latest_percent":"Dernier intervalle","peak_percent":"Maximum","mean_percent":"Moyenne","coverage_seconds":"Durée de l’échantillon"},
    pl: {"title":"Historia stanu sieci","clear":"Wyczyść historię","confirm":"Trwale usunąć wszystkie rozwiązane zdarzenia? Aktywne i niepotwierdzone ostrzeżenia zostaną zachowane.","clearing":"Czyszczenie…","clear_error":"Nie udało się trwale wyczyścić historii. Spróbuj ponownie.","active":"Aktywne","unconfirmed":"Niepotwierdzone","resolved":"Rozwiązane","unknown":"Nieznany","started":"Wykryto","changed":"Ostatnia zmiana stanu","duration":"Czas między wykryciami","gap":"Przerwa obserwacji · czasu trwania nie można wiarygodnie określić","details":"Co się stało?","scope":"Tylko zmiany stanu wykrytych ostrzeżeń · czasy wykrycia","none":"Nie wykryto jeszcze zdarzeń ostrzegawczych","storage":"Historia jest obecnie przechowywana tylko w pamięci","capacity":"Osiągnięto limit przechowywania otwartych zdarzeń","limit":"Wyświetlane zdarzenia","router_query":"Zapytanie FRITZ!Box nieudane","component_offline":"Komponent sieci offline","fdb_query":"Zapytanie FDB nieudane","weak_wifi":"Słaby sygnał Wi-Fi","port_health":"Błędy i odrzucenia portów","freshness":"Nieaktualne dane","link_stability":"Częste zmiany łącza","topology_conflicts":"Konflikty topologii","rmon_utilization":"Utrzymujące się wysokie wykorzystanie RMON","router":"FRITZ!Box","result":"Wynik zapytania","value":"Sygnał","source":"Źródło danych","last_success":"Ostatni sukces","changes":"Zaobserwowane zmiany łącza","warning":"Ostrzeżenia","devices":"Urządzenia objęte problemem","parents":"Punkty dostępowe","latest_percent":"Ostatni interwał","peak_percent":"Maksimum","mean_percent":"Średnia","coverage_seconds":"Czas trwania próbki"},
    es: {"title":"Historial de salud","clear":"Borrar historial","confirm":"¿Eliminar permanentemente todos los episodios resueltos? Las advertencias activas y no confirmadas se conservan.","clearing":"Borrando…","clear_error":"No se pudo borrar permanentemente el historial. Inténtalo de nuevo.","active":"Activo","unconfirmed":"Sin confirmar","resolved":"Resuelto","unknown":"Desconocido","started":"Detectado el","changed":"Último cambio de estado","duration":"Tiempo entre detecciones","gap":"Interrupción de observación · duración no determinable de forma fiable","details":"¿Qué ha ocurrido?","scope":"Solo cambios de estado de advertencias detectadas · marcas de tiempo de detección","none":"Aún no se han detectado episodios de advertencia","storage":"El historial se conserva actualmente solo en memoria","capacity":"Límite de almacenamiento de episodios abiertos alcanzado","limit":"Episodios mostrados","router_query":"Consulta FRITZ!Box fallida","component_offline":"Componente de red sin conexión","fdb_query":"Consulta FDB fallida","weak_wifi":"Señal Wi-Fi débil","port_health":"Errores y descartes de puertos","freshness":"Datos obsoletos","link_stability":"Cambios frecuentes de enlace","topology_conflicts":"Conflictos de topología","rmon_utilization":"Utilización RMON alta sostenida","router":"FRITZ!Box","result":"Resultado de consulta","value":"Señal","source":"Fuente de datos","last_success":"Último éxito","changes":"Cambios de enlace observados","warning":"Advertencias","devices":"Dispositivos afectados","parents":"Puntos de acceso","latest_percent":"Último intervalo","peak_percent":"Máximo","mean_percent":"Media","coverage_seconds":"Duración de muestra"}
  };
  for(const l of ["de","en","nl","it","fr","pl","es"]){
    Object.assign(HISTORY_TEXT[l],({de:{ended:"Beendet",end_reason:"Grund der Beendigung",device_offline:"Gerät offline",signal_recovered:"Signalqualität wieder ausreichend"},en:{ended:"Ended",end_reason:"Reason ended",device_offline:"Device offline",signal_recovered:"Signal quality recovered"},nl:{"ended":"Beëindigd","end_reason":"Reden beëindiging","device_offline":"Apparaat offline","signal_recovered":"Signaalkwaliteit hersteld"},it:{"ended":"Terminato","end_reason":"Motivo della conclusione","device_offline":"Dispositivo offline","signal_recovered":"Qualità del segnale ripristinata"},fr:{"ended":"Terminé","end_reason":"Motif de fin","device_offline":"Appareil hors ligne","signal_recovered":"Qualité du signal rétablie"},pl:{"ended":"Zakończone","end_reason":"Powód zakończenia","device_offline":"Urządzenie offline","signal_recovered":"Jakość sygnału przywrócona"},es:{"ended":"Finalizado","end_reason":"Motivo de finalización","device_offline":"Dispositivo sin conexión","signal_recovered":"Calidad de señal recuperada"}})[l]);
    EDITOR_TEXT[l].show_history_tile=HISTORY_TEXT[l].title;
    EDITOR_TEXT[l].show_history_details=HISTORY_TEXT[l].title;
    TEXT[l].history=HISTORY_TEXT[l].title;
  }
  for(const l of ["de","en","nl","it","fr","pl","es"]){
    const labels=({de:{dns:"DNS-Server (HA)",dns_local_resolver:"Lokaler DNS-Resolver/Proxy",dns_local_scope:"Vorgeschaltete Server nicht ermittelbar",dns_scope:"PTR-Test ohne angeforderte Rekursion · Erreichbarkeit, keine Prüfung der Internet-Namensauflösung",dns_query:"DNS-Test fehlgeschlagen",transport_error:"Verbindungsfehler",dns_error:"DNS-Fehlerantwort",dns_ptr_success:"PTR-Antwort vorhanden",nxdomain:"Name nicht vorhanden (NXDOMAIN)",servfail:"Serverfehler (SERVFAIL)",refused:"Abfrage abgelehnt (REFUSED)",truncated:"Gekürzte DNS-Antwort",no_answer:"Keine passende Antwort",invalid_response:"Ungültige Antwort",unsupported:"Transport nicht geprüft",configuration_unknown:"DNS-Konfiguration nicht verfügbar",stale:"Messung veraltet"},en:{dns:"DNS servers (HA)",dns_local_resolver:"Local DNS resolver/proxy",dns_local_scope:"Upstream servers not discoverable",dns_scope:"PTR test without requested recursion · reachability, not internet name resolution",dns_query:"DNS test failed",transport_error:"Transport error",dns_error:"DNS error response",dns_ptr_success:"PTR answer received",nxdomain:"Name does not exist (NXDOMAIN)",servfail:"Server failure (SERVFAIL)",refused:"Query refused (REFUSED)",truncated:"Truncated DNS reply",no_answer:"No matching answer",invalid_response:"Invalid response",unsupported:"Transport not tested",configuration_unknown:"DNS configuration unavailable",stale:"Stale measurement"},nl:{"dns":"DNS-servers (HA)","dns_local_resolver":"Lokale DNS-resolver/proxy","dns_local_scope":"Bovenliggende servers niet detecteerbaar","dns_scope":"PTR-test zonder gevraagde recursie · bereikbaarheid, geen internetnaamomzetting","dns_query":"DNS-test mislukt","transport_error":"Transportfout","dns_error":"DNS-foutantwoord","dns_ptr_success":"PTR-antwoord ontvangen","nxdomain":"Naam bestaat niet (NXDOMAIN)","servfail":"Serverfout (SERVFAIL)","refused":"Aanvraag geweigerd (REFUSED)","truncated":"Afgekapt DNS-antwoord","no_answer":"Geen passend antwoord","invalid_response":"Ongeldig antwoord","unsupported":"Transport niet getest","configuration_unknown":"DNS-configuratie niet beschikbaar","stale":"Verouderde meting"},it:{"dns":"Server DNS (HA)","dns_local_resolver":"Resolver/proxy DNS locale","dns_local_scope":"Server a monte non individuabili","dns_scope":"Test PTR senza ricorsione richiesta · raggiungibilità, non risoluzione dei nomi Internet","dns_query":"Test DNS non riuscito","transport_error":"Errore di trasporto","dns_error":"Risposta di errore DNS","dns_ptr_success":"Risposta PTR ricevuta","nxdomain":"Nome inesistente (NXDOMAIN)","servfail":"Errore server (SERVFAIL)","refused":"Query rifiutata (REFUSED)","truncated":"Risposta DNS troncata","no_answer":"Nessuna risposta corrispondente","invalid_response":"Risposta non valida","unsupported":"Trasporto non testato","configuration_unknown":"Configurazione DNS non disponibile","stale":"Misura obsoleta"},fr:{"dns":"Serveurs DNS (HA)","dns_local_resolver":"Résolveur/proxy DNS local","dns_local_scope":"Serveurs en amont non détectables","dns_scope":"Test PTR sans récursion demandée · accessibilité, pas la résolution de noms Internet","dns_query":"Test DNS échoué","transport_error":"Erreur de transport","dns_error":"Réponse d'erreur DNS","dns_ptr_success":"Réponse PTR reçue","nxdomain":"Nom inexistant (NXDOMAIN)","servfail":"Erreur serveur (SERVFAIL)","refused":"Requête refusée (REFUSED)","truncated":"Réponse DNS tronquée","no_answer":"Aucune réponse correspondante","invalid_response":"Réponse invalide","unsupported":"Transport non testé","configuration_unknown":"Configuration DNS indisponible","stale":"Mesure obsolète"},pl:{"dns":"Serwery DNS (HA)","dns_local_resolver":"Lokalny resolver/proxy DNS","dns_local_scope":"Serwery nadrzędne niewykrywalne","dns_scope":"Test PTR bez żądanej rekursji · dostępność, nie rozwiązywanie nazw internetowych","dns_query":"Test DNS nieudany","transport_error":"Błąd transportu","dns_error":"Odpowiedź błędu DNS","dns_ptr_success":"Odebrano odpowiedź PTR","nxdomain":"Nazwa nie istnieje (NXDOMAIN)","servfail":"Błąd serwera (SERVFAIL)","refused":"Zapytanie odrzucone (REFUSED)","truncated":"Obcięta odpowiedź DNS","no_answer":"Brak pasującej odpowiedzi","invalid_response":"Nieprawidłowa odpowiedź","unsupported":"Transport nietestowany","configuration_unknown":"Konfiguracja DNS niedostępna","stale":"Nieaktualny pomiar"},es:{"dns":"Servidores DNS (HA)","dns_local_resolver":"Resolvedor/proxy DNS local","dns_local_scope":"Servidores ascendentes no detectables","dns_scope":"Prueba PTR sin recursión solicitada · accesibilidad, no resolución de nombres de Internet","dns_query":"Prueba DNS fallida","transport_error":"Error de transporte","dns_error":"Respuesta de error DNS","dns_ptr_success":"Respuesta PTR recibida","nxdomain":"El nombre no existe (NXDOMAIN)","servfail":"Error del servidor (SERVFAIL)","refused":"Consulta rechazada (REFUSED)","truncated":"Respuesta DNS truncada","no_answer":"Sin respuesta coincidente","invalid_response":"Respuesta no válida","unsupported":"Transporte no comprobado","configuration_unknown":"Configuración DNS no disponible","stale":"Medición obsoleta"}})[l];
    Object.assign(TEXT[l],labels);
    HISTORY_TEXT[l].dns_query=labels.dns_query;
    EDITOR_TEXT[l].show_dns_tile=labels.dns;
    EDITOR_TEXT[l].show_dns_details=labels.dns;
  }
  const esc=v=>String(v??"—").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
  const language=h=>{
    const code=String(h?.language||h?.locale?.language||"en").toLowerCase().split(/[-_]/)[0];
    return Object.hasOwn(TEXT,code)?code:"en";
  };
  function formatTimestamp(value,hass,full=true){
    const ms=typeof value==="number"?value:typeof value==="string"&&value.trim()?Date.parse(value):NaN;
    if(!Number.isFinite(ms)||!Number.isFinite(new Date(ms).getTime()))return "—";
    const date=new Date(ms),locale=hass?.locale||{};
    const language=locale.language||hass?.language||undefined;
    const timeZone=locale.time_zone==="local"?undefined:hass?.config?.time_zone;
    const formatter=(language,options)=>{
      try{return new Intl.DateTimeFormat(language,{...options,timeZone});}
      catch(e){
        // Invalid locale or timezone: do not prevent rendering the card.
        try{return new Intl.DateTimeFormat(undefined,{...options,timeZone});}
        catch(e){return new Intl.DateTimeFormat(undefined,options);}
      }
    };
    const timeLanguage=locale.time_format==="system"?undefined:language;
    const timeOptions={hour:"2-digit",minute:"2-digit",...(full?{second:"2-digit"}:{})};
    if(locale.time_format==="12")timeOptions.hourCycle="h12";
    if(locale.time_format==="24")timeOptions.hourCycle="h23";
    const time=formatter(timeLanguage,timeOptions).format(date);
    if(!full)return time;
    const dateFormatter=formatter(locale.date_format==="system"?undefined:language,
      {day:"2-digit",month:"2-digit",year:"numeric"});
    let dateText=dateFormatter.format(date);
    if(["DMY","MDY","YMD"].includes(locale.date_format)){
      const parts=dateFormatter.formatToParts(date);
      const values=Object.fromEntries(parts.filter(p=>["day","month","year"].includes(p.type)).map(p=>[p.type,p.value]));
      const separator=parts.find(p=>p.type==="literal")?.value||"/";
      const keys={D:"day",M:"month",Y:"year"};
      if(values.day&&values.month&&values.year)
        dateText=[...locale.date_format].map(k=>values[keys[k]]).join(separator);
    }
    return dateText+", "+time;
  }
  class HealthCard extends HTMLElement {
    constructor(){super();this.attachShadow({mode:"open"});this._signature="";this._active=false;}
    setConfig(config){
      if(config.entry_id!=null&&(typeof config.entry_id!=="string"||!config.entry_id.trim()))throw Error("entry_id must be a non-empty string");
      if(this.config?.entry_id!==config.entry_id){this._stop();this._data=null;this._error=null;}
      this.config={...config};this._render();this._subscribe();
    }
    static getConfigElement(){return document.createElement(EDITOR);}
    static getStubConfig(){return {};}
    getCardSize(){return 6;}
    getGridOptions(){return {columns:"full",rows:"auto"};}
    connectedCallback(){this._active=true;this._render();this._subscribe();}
    disconnectedCallback(){this._active=false;this._stop();this._data=null;this._error=null;this._signature="";}
    set hass(value){
      if(this._hass?.connection!==value?.connection){this._stop();this._data=null;this._error=null;}
      this._hass=value;this._render();this._subscribe();
    }
    _stop(){
      const token=this._subscription;this._subscription=null;this._clearRequest=null;this._clearError=false;
      if(token?.unsubscribe)Promise.resolve().then(()=>token.unsubscribe()).catch(()=>{});
    }
    _subscribe(){
      const connection=this._hass?.connection;
      if(!this._active||!this.config||this._subscription||!connection)return;
      if(typeof connection.subscribeMessage!=="function"){this._error="connection_error";this._render();return;}
      const token={};this._subscription=token;
      const msg={type:"fritzbox_network_insight/subscribe_network_health"};
      if(this.config.entry_id)msg.entry_id=this.config.entry_id;
      void(async()=>{
        try{
          const unsubscribe=await connection.subscribeMessage(data=>{
            if(!this._active||this._subscription!==token)return;
            this._data=data?.network_health?.schema_version===1?data.network_health:null;
            this._error=this._data?null:data?.error||"missing_data";this._render();
          },msg);
          if(!this._active||this._subscription!==token){await unsubscribe();return;}
          token.unsubscribe=unsubscribe;
        }catch(e){if(this._subscription===token){this._data=null;this._error="connection_error";this._render();}}
      })();
    }
    async _clearHistory(){
      const d=this._data,hh=d?.history,hass=this._hass;
      if(!this._active||!hass?.user?.is_admin||typeof hass.callWS!=="function"||
          !d?.entry_id||!hh?.persistent||!hh.resolved||this._clearRequest)return;
      if(!window.confirm(HISTORY_TEXT[language(hass)].confirm))return;
      const token={};this._clearRequest=token;this._clearError=false;this._render();
      try{
        await hass.callWS({type:"fritzbox_network_insight/clear_health_history",entry_id:d.entry_id});
      }catch(e){if(this._clearRequest===token)this._clearError=true;}
      finally{if(this._clearRequest===token){this._clearRequest=null;this._render();}}
    }
    _date(value){
      return formatTimestamp(value,this._hass);
    }
    _render(){
      if(!this.config)return;
      const l=language(this._hass),d=this._data,t=k=>esc(TEXT[l][k]||TEXT[l].unknown);
      const signature=JSON.stringify([l,this._hass?.locale,this._hass?.config?.time_zone,this.config.title,DISPLAY_OPTIONS.map(k=>visible(this.config,k)),d,this._error,this._hass?.user?.is_admin,!!this._clearRequest,!!this._clearError]);
      if(this._signature===signature)return;this._signature=signature;
      const status=k=>'<span class="result '+(k==="success"?"ok":["failed","incomplete","not_accepted"].includes(k)?"warn":"neutral")+'">'+t(k)+'</span>';
      const tile=(key,value,note)=>'<div class="tile"><small>'+t(key)+'</small><strong>'+value+'</strong><small>'+note+'</small></div>';
      const row=(name,value,note="")=>'<div class="item"><div>'+name+(note?'<small>'+note+'</small>':"")+'</div><div>'+value+'</div></div>';
      let body='<p class="muted">'+t(this._error||"waiting")+'</p>';
      if(d){
        const c=d.components,f=d.fdb,w=d.wlan,r=d.router,p=d.port_health,fr=d.freshness,ls=d.link_stability,tc=d.topology_conflicts,rh=d.rmon_utilization,dd=d.dns,hh=d.history;
        const ht=key=>esc(HISTORY_TEXT[l][key]||HISTORY_TEXT[l].unknown);
        const rt=key=>esc(RMON_HEALTH_TEXT[l][key]||RMON_HEALTH_TEXT[l].unknown);
        const tt=key=>esc(TOPO_TEXT[l][key]||TOPO_TEXT[l].unknown);
        const lt=key=>esc(LINK_TEXT[l][key]||key);
        const ft=key=>esc(FRESH_TEXT[l][key]||key);
        const pt=key=>esc(PORT_TEXT[l][key]||key);
        const ratio=(n,total)=>total==null||total===0?"—":esc(n)+" / "+esc(total);
        const show=key=>visible(this.config,key);
        const tiles=[];
        if(show("show_router_tile"))tiles.push(tile("router",status(r.result),t("last")+": "+esc(this._date(r.last_success))));
        if(show("show_components_tile"))tiles.push(tile("components",ratio(c.online,c.total),t("offline")+": "+esc(c.offline)+" · "+t("unknown")+": "+esc(c.unknown)));
        if(show("show_fdb_tile"))tiles.push(tile("fdb",ratio(f.successful,f.total),t("last_results")));
        if(show("show_wlan_tile"))tiles.push(tile("wlan",ratio(w.poor,w.measured),t("measured")+": "+ratio(w.measured,w.online)));
        if(show("show_port_errors_tile"))tiles.push(tile("port_errors",p?ratio(p.warning,p.total):"—",p?pt("unknown")+": "+esc(p.unknown)+" · "+pt("partial")+": "+esc(p.partial)+" · "+pt("switches")+": "+esc(p.unknown_switches):pt("unknown")));
        if(show("show_freshness_tile"))tiles.push(tile("freshness",fr?ratio(fr.stale,fr.total):"—",fr?ft("stale")+" · "+ft("fresh")+": "+esc(fr.fresh)+" · "+ft("pending")+": "+esc(fr.pending)+" · "+ft("unknown")+": "+esc(fr.unknown):ft("unknown")));
        if(show("show_link_stability_tile"))tiles.push(tile("link_stability",ls?ratio(ls.warning,ls.total):"—",ls?lt("warning")+" · "+lt("observing")+": "+esc(ls.observing)+" · "+lt("unknown")+": "+esc(ls.unknown)+" · "+lt("switches")+": "+esc(ls.unknown_switches):lt("unknown")));
        if(show("show_topology_conflicts_tile"))tiles.push(tile("topology_conflicts",tc?.status==="unknown"||!tc?"—":'<span class="result '+(tc.status==="warning"?"warn":tc.status==="ok"?"ok":"neutral")+'">'+esc(tc.warning)+'</span>',tc?tt(tc.status)+" · "+tt("info")+": "+esc(tc.info)+" · "+tt("unresolved")+": "+esc(tc.unresolved):tt("unknown")));
        if(show("show_rmon_utilization_tile"))tiles.push(tile("rmon_utilization",rh&&rh.total?'<span class="result '+(rh.status==="warning"?"warn":rh.status==="ok"?"ok":"neutral")+'">'+ratio(rh.warning,rh.total)+'</span>':"—",rh?rt("warning")+" · "+rt("unknown")+": "+esc(rh.unknown)+" · "+rt("unknown_switches")+": "+esc(rh.unknown_switches):rt("unknown")));
        if(show("show_dns_tile"))tiles.push(tile("dns",dd?.total?'<span class="result '+(dd.failed?"warn":dd.unknown?"neutral":"ok")+'">'+ratio(dd.successful,dd.total)+'</span>':"—",dd?.total?t("failed")+": "+esc(dd.failed)+" · "+t("unknown")+": "+esc(dd.unknown):t("unknown")));
        if(show("show_history_tile"))tiles.push(tile("history",hh?'<span class="result '+(hh.active?"warn":hh.unconfirmed?"neutral":"ok")+'">'+esc(hh.active)+'</span>':"—",hh?ht("active")+" · "+ht("unconfirmed")+": "+esc(hh.unconfirmed)+" · "+ht("resolved")+": "+esc(hh.resolved):ht("unknown")));
        body="";
        if(show("show_status_hints")&&!d.host_scan_ok)body+='<p class="notice">'+t("host_failed")+'</p>';
        if(tiles.length)body+='<div class="tiles">'+tiles.join("")+'</div>';
        if(show("show_components_details"))body+='<section><h3>'+t("components")+'</h3>'+ (c.items.map(x=>row(esc(x.name),'<span class="result '+(x.online===true?"ok":x.online===false?"warn":"neutral")+'">'+t(x.online===true?"online":x.online===false?"offline":"unknown")+'</span>')).join("")||t("none"))+'</section>';
        if(show("show_fdb_details"))body+='<section><h3>'+t("fdb")+'</h3>'+ (f.items.map(x=>row(esc(x.name),status(x.result),t("last")+": "+esc(this._date(x.last_success)))).join("")||t("no_fdb"))+'</section>';
        if(show("show_wlan_details"))body+='<section><h3>'+t("wlan")+'</h3><small>'+t("poor_hint")+'</small>'+
          (w.items.map(x=>row(esc(x.name),esc(x.value)+" "+esc(x.unit),t("observed")+": "+esc(this._date(x.observed_at)))).join("")||(w.measured>0?t("no_weak"):t("none")))+'</section>';
        if(show("show_source_details"))body+='<section><h3>'+t("sources")+'</h3><small>'+t("last_results")+'</small>'+
          d.sources.map(x=>row(t(x.source==="wlan"?"wlan_source":x.source==="fdb"?"fdb":x.source),
            Object.entries(x.results).map(([k,n])=>esc(n)+" × "+t(k)).join(" · ")||t("none"),t("last")+": "+esc(this._date(x.last_success)))).join("")+'</section>';
        if(show("show_port_errors_details")){
          const items=(p?.items||[]).map(x=>{
            const readings=Object.entries(x.counters).map(([field,v])=>pt(field)+": +"+esc(v.delta)+" / "+esc(v.sample_seconds)+" s").join(" · ");
            const result='<span class="result '+(x.status==="warning"?"warn":x.status==="ok"?"ok":"neutral")+'">'+pt(x.status)+'</span>';
            const note=[readings,!x.complete?pt("partial"):"",x.observed_at?t("observed")+": "+esc(this._date(x.observed_at)):""].filter(Boolean).join(" · ");
            return row(esc(x.name)+" · "+esc(x.interface),result,note);
          }).join("");
          body+='<section><h3>'+pt("title")+'</h3><small>'+pt("scope")+'</small>'+
            (p?'<small>'+pt("switches")+": "+esc(p.unknown_switches)+'</small>':"")+
            (items||pt("none"))+'</section>';
        }
        if(show("show_freshness_details")){
          const items=(fr?.items||[]).map(x=>{
            const source=t(x.source==="wlan"?"wlan_source":x.source==="fdb"?"fdb":x.source);
            const name=source+(x.target==="router"?"":" · "+esc(x.name));
            const state='<span class="result '+(x.status==="stale"?"warn":x.status==="fresh"?"ok":"neutral")+'">'+ft(x.status)+'</span>';
            const note=[t("last")+": "+esc(this._date(x.last_success)),ft("limit")+": "+esc(x.limit_seconds/60)+" "+ft("minute"),ft("result")+": "+t(x.result)].filter(Boolean).join(" · ");
            return row(name,state,note);
          }).join("");
          body+='<section><h3>'+ft("title")+'</h3><small>'+ft("scope")+'</small>'+(items||ft("unknown"))+'</section>';
        }
        if(show("show_link_stability_details")){
          const items=(ls?.items||[]).map(x=>{
            const state='<span class="result '+(x.status==="warning"?"warn":x.status==="ok"?"ok":"neutral")+'">'+lt(x.status)+'</span>';
            const note=[lt(x.link||"unknown"),lt("changes")+": "+esc(x.changes),lt("coverage")+": "+(x.observed_seconds==null?"—":esc(x.observed_seconds)+" s"),x.last_change_observed_at?lt("last")+": "+esc(this._date(x.last_change_observed_at)):""].filter(Boolean).join(" · ");
            return row(esc(x.name)+" · "+esc(x.interface),state,note);
          }).join("");
          body+='<section><h3>'+lt("title")+'</h3><small>'+lt("scope")+'</small>'+
            (ls?'<small>'+lt("threshold")+": "+esc(ls.warning_changes)+" · "+lt("window")+": "+esc(ls.window_seconds/60)+" min · "+lt("switches")+": "+esc(ls.unknown_switches)+'</small>':"")+
            (items||lt("none"))+'</section>';
        }
        if(show("show_topology_conflicts_details")){
          const items=(tc?.items||[]).map(x=>{
            const state='<span class="result '+(x.severity==="warning"?"warn":"neutral")+'">'+tt(x.severity)+'</span>';
            const note=x.reason==="multiple_wlan_parents"?tt("parents")+": "+(x.parents||[]).map(p=>esc(p.name)).join(", "):esc(x.peer_name)+" · "+tt("medium")+": "+esc(x.reported_medium);
            return row(esc(x.name)+" · "+tt(x.reason),state,note);
          }).join("");
          body+='<section><h3>'+tt("title")+'</h3><small>'+tt("scope")+'</small>'+
            (tc&&tc.status!=="unknown"?'<small>'+tt("unresolved")+": "+esc(tc.unresolved)+'</small>':"")+
            (items||tt(tc?.status||"unknown"))+'</section>';
        }
        if(show("show_rmon_utilization_details")){
          const items=(rh?.items||[]).map(x=>{
            const state='<span class="result '+(x.status==="warning"?"warn":x.status==="ok"?"ok":"neutral")+'">'+rt(x.status)+'</span>';
            const percent=value=>value==null?"—":esc(value)+" %";
            const note=[rt("latest")+": "+percent(x.latest_percent),rt("peak")+": "+percent(x.peak_percent),rt("mean")+": "+percent(x.mean_percent),rt("coverage")+": "+(x.coverage_seconds==null?"—":esc(x.coverage_seconds)+" s"),x.period_end_ms!=null?rt("end")+": "+esc(this._date(new Date(x.period_end_ms).toISOString())):""].filter(Boolean).join(" · ");
            return row(esc(x.name)+" · "+esc(x.interface||("ifIndex "+x.if_index)),state,note);
          }).join("");
          body+='<section><h3>'+rt("title")+'</h3><small>'+rt("scope")+'</small>'+
            (rh?'<small>'+rt("threshold")+": "+esc(rh.threshold_percent)+" % · "+rt("window")+": "+esc(rh.window_seconds/60)+" min</small><small>"+rt("without_controls")+": "+esc(rh.without_controls)+" · "+rt("unknown_switches")+": "+esc(rh.unknown_switches)+"</small>":"")+
            (items||rt("none"))+'</section>';
        }
        if(show("show_dns_details")){
          const items=(dd?.items||[]).map(x=>row(esc(x.local_resolver?t("dns_local_resolver"):x.name)+" · "+esc(x.address),status(x.status),
            t(x.result==="success"?"dns_ptr_success":x.result)+(x.local_resolver?" · "+t("dns_local_scope"):"")+(x.response_ms!=null?" · "+esc(new Intl.NumberFormat(l,{maximumFractionDigits:1}).format(x.response_ms))+" ms":"")+" · "+t("observed")+": "+esc(this._date(x.observed_at)))).join("");
          body+='<section><h3>'+t("dns")+'</h3><small>'+t("dns_scope")+'</small>'+(items||t("none"))+'</section>';
        }
        if(show("show_history_details")){
          const items=(hh?.items||[]).map(x=>{
            const offlineEnd=x.category==="weak_wifi"&&x.state==="resolved"&&x.end_reason==="device_offline";
            const state='<span class="result '+(x.state==="active"?"warn":x.state==="resolved"&&!offlineEnd?"ok":"neutral")+'">'+ht(offlineEnd?"ended":x.state)+'</span>';
            const target=x.target==="router"?ht("router"):esc(x.name);
            const details=Object.entries(x.details||{}).filter(([key])=>key!=="unit").map(([key,v])=>{
              const label=key.startsWith("if_")||key==="dot3_fcs_errors"?pt(key):ht(key);
              const value=key==="result"?t(v):key==="source"?t(v==="wlan"?"wlan_source":v==="fdb"?"fdb":v):key==="last_success"?esc(this._date(v)):esc(v)+(key.endsWith("_percent")?" %":key==="coverage_seconds"?" s":key==="value"?" "+esc(x.details.unit||""):"");
              return label+": "+value;
            }).join(" · ");
            const note=[ht("started")+": "+esc(this._date(x.started_at)),ht("changed")+": "+esc(this._date(x.changed_at)),x.duration_seconds!=null?ht("duration")+": "+esc(x.duration_seconds)+" s":"",x.gap?ht("gap"):""].filter(Boolean).join(" · ");
            return '<div class="history-episode">'+row(target+(x.interface?" · "+esc(x.interface):"")+" · "+ht(x.category),state,note)+(details?'<small>'+ht("details")+" "+details+'</small>':"")+(x.category==="weak_wifi"&&x.state==="resolved"&&["device_offline","signal_recovered"].includes(x.end_reason)?'<small>'+ht("end_reason")+": "+ht(x.end_reason)+'</small>':"")+'</div>';
          }).join("");
          const clearButton=this._hass?.user?.is_admin&&d.entry_id&&hh?
            '<button type="button" class="history-clear" '+(!hh.persistent||!hh.resolved||this._clearRequest?"disabled":"")+'>'+ht(this._clearRequest?"clearing":"clear")+'</button>':"";
          body+='<section><div class="history-heading"><h3>'+ht("title")+'</h3>'+clearButton+'</div><small>'+ht("scope")+'</small>'+
            (this._clearError?'<p role="alert" class="notice">'+ht("clear_error")+'</p>':"")+
            (hh?'<small>'+ht("limit")+": "+esc(hh.items.length)+" / "+esc(hh.total)+'</small>'+(!hh.persistent?'<p class="notice">'+ht("storage")+'</p>':"")+(hh.capacity_reached?'<p class="notice">'+ht("capacity")+'</p>':""):"")+
            (items||ht(hh?"none":"unknown"))+'</section>';
        }
        if(show("show_status_hints"))body+='<small>'+t("scope")+'</small>';
        if(!body)body='<p class="muted">'+esc(EDITOR_TEXT[l].no_sections)+'</p>';
      }
      this.shadowRoot.innerHTML='<style>'+STYLE+'</style><ha-card><h2>'+esc(this.config.title||TEXT[l].title)+'</h2>'+body+'</ha-card>';
      this.shadowRoot.querySelector?.(".history-clear")?.addEventListener("click",()=>void this._clearHistory());
    }
  }
  const STYLE=`:host{display:block}ha-card{padding:16px;background:#091925;color:#e5f1fb;border:1px solid #245167;border-radius:16px;box-sizing:border-box}h2,h3{color:#00c4ef;margin:0 0 10px}h2{font-size:20px}h3{font-size:15px}small,.muted{color:#a0bdce;font-size:12px}small{display:block}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:8px}.tile,section{background:#102838;border:1px solid #245167;border-radius:10px;padding:12px;min-width:0}.tile strong{display:block;font-size:22px;margin:6px 0;overflow-wrap:anywhere}section{margin:12px 0}.item{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:8px 0;border-bottom:1px solid #245167;overflow-wrap:anywhere}.item:last-child{border-bottom:0}.history-heading{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:10px}.history-heading h3{margin:0}.history-clear{font:inherit;font-size:12px;color:#00c4ef;background:transparent;border:1px solid #33718b;border-radius:6px;padding:6px 10px;cursor:pointer}.history-clear:disabled{opacity:.45;cursor:default}.history-clear:focus-visible{outline:2px solid #00c4ef;outline-offset:2px}.history-episode{padding:0 0 8px;border-bottom:1px solid #245167}.history-episode:last-child{border-bottom:0}.history-episode>.item{border-bottom:0}.item>div:last-child{text-align:right}.result{font-weight:600}.ok{color:#65df86}.warn,.notice{color:#e8bc5c}.neutral{color:#a0bdce}@media(max-width:600px){ha-card{padding:10px}.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}.tile{padding:8px}.tile strong{font-size:18px}}`;
  class HealthCardEditor extends HTMLElement {
    setConfig(config){this._config={...config};this._render();this._loadEntries();}
    set hass(hass){
      if(this._hass?.connection!==hass?.connection){this._entries=null;this._entryError=false;this._entryRequest=null;}
      this._hass=hass;this._render();this._loadEntries();
    }
    connectedCallback(){this._render();this._loadEntries();}
    async _loadEntries(){
      if(!this.isConnected||!this._hass||!this._config||this._entryRequest||this._entries||this._entryError)return;
      const token={};this._entryRequest=token;
      try{
        const response=await this._hass.callWS({type:"call_service",domain:"fritzbox_network_insight",service:"network_center_entries",service_data:{},return_response:true});
        if(this._entryRequest!==token)return;
        const data=response?.response??response?.service_response??response;
        if(!Array.isArray(data?.entries))throw Error("Invalid integration entry list");
        this._entries=data.entries.filter(e=>typeof e?.entry_id==="string"&&e.entry_id&&typeof e.label==="string");
      }catch(error){if(this._entryRequest===token)this._entryError=true;}
      finally{if(this._entryRequest===token){this._entryRequest=null;this._render();}}
    }
    _entryOptions(t){
      const options=[{value:"__automatic__",label:t.automatic},...(this._entries||[]).map(e=>({value:e.entry_id,label:e.label}))];
      const id=this._config.entry_id;
      if(id&&!options.some(e=>e.value===id))options.push({value:id,label:t.missing+": "+id});
      return options;
    }
    _applyValues(values,keys){
      const config={...this._config};
      for(const key of keys){
        if(!Object.prototype.hasOwnProperty.call(values,key))continue;
        if(key==="entry_id"){
          if(values[key]==="__automatic__"||values[key]===""||values[key]==null)delete config.entry_id;
          else if(typeof values[key]==="string"&&values[key].trim())config.entry_id=values[key];
        }else if(key==="title"){
          if(typeof values[key]==="string")config.title=values[key];
        }else if(typeof values[key]==="boolean")config[key]=values[key];
      }
      if(JSON.stringify(config)===JSON.stringify(this._config))return;
      this._config=config;
      this.dispatchEvent(new CustomEvent("config-changed",{detail:{config},bubbles:true,composed:true}));
      this._render();
    }
    _render(){
      if(!this._hass||!this._config)return;
      const l=language(this._hass),t=EDITOR_TEXT[l];
      if(!this._forms){
        this.innerHTML='<style>.health-editor-group{display:block;margin:16px 0 8px;font-weight:600}.health-editor-note{font-size:12px;opacity:.8}</style><ha-form data-group="general"></ha-form><p class="health-editor-note" role="status"></p><button type="button" class="health-editor-retry" hidden></button><div class="health-editor-group" data-heading="tiles"></div><ha-form data-group="tiles"></ha-form><div class="health-editor-group" data-heading="details"></div><ha-form data-group="details"></ha-form>';
        const groups=[["general",["entry_id","title"]],["tiles",TILE_OPTIONS],["details",DETAIL_OPTIONS]];
        this._forms=groups.map(([group,keys])=>{
          const form=this.querySelector('ha-form[data-group="'+group+'"]');
          form.addEventListener("value-changed",ev=>{ev.stopPropagation();this._applyValues(ev.detail?.value||{},keys);});
          return {group,keys,form};
        });
        this.querySelector(".health-editor-retry").addEventListener("click",()=>{this._entries=null;this._entryError=false;this._render();this._loadEntries();});
      }
      this.querySelector('[data-heading="tiles"]').textContent=t.tiles;
      this.querySelector('[data-heading="details"]').textContent=t.details;
      const note=this.querySelector(".health-editor-note");
      note.textContent=this._entryError?t.error:!this._entries?t.loading:this._entries.length===0?t.empty:this._entries.length>1&&!this._config.entry_id?t.multiple:"";
      const retry=this.querySelector(".health-editor-retry");retry.hidden=!this._entryError;retry.textContent=t.retry;
      for(const {group,keys,form} of this._forms){
        form.hass=this._hass;
        const data=group==="general"?{entry_id:this._config.entry_id||"__automatic__",title:this._config.title??TEXT[l].title}:Object.fromEntries(keys.map(key=>[key,visible(this._config,key)]));
        const options=group==="general"?this._entryOptions(t):null;
        const signature=JSON.stringify([l,data,options]);
        if(form._healthSignature===signature)continue;
        form._healthSignature=signature;
        form.computeLabel=schema=>t[schema.name]||schema.name;
        form.schema=group==="general"?[{name:"entry_id",selector:{select:{mode:"dropdown",options}}},{name:"title",selector:{text:{}}}]:keys.map(name=>({name,selector:{boolean:{}}}));
        form.data=data;
      }
    }
  }
  if(!customElements.get(EDITOR))customElements.define(EDITOR,HealthCardEditor);
  if(!customElements.get(TAG))customElements.define(TAG,HealthCard);
  window.customCards=window.customCards||[];
  if(!window.customCards.some(c=>c.type===TAG))window.customCards.push({type:TAG,name:"FRITZ!Box Network Insight – Network Health",description:"Read-only health observations",preview:false});
  if(typeof module!=="undefined"&&module.exports)module.exports={HealthCard,HealthCardEditor,DISPLAY_OPTIONS,formatTimestamp};
})();
