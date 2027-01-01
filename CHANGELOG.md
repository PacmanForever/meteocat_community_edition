# Changelog

Tots els canvis notables del projecte es documenten aquí.

El format es basa en [Keep a Changelog](https://keepachangelog.com/ca/1.0.0/),
i el projecte segueix [Semantic Versioning](https://semver.org/lang/ca/).

## [1.2.152] - 2026-12-25

### Arreglat
- Els sensors de quota i dies disponibles s'afegeixen quan les dades de quotes arriben després de carregar la plataforma.

## [1.2.153] - 2027-01-01

### Canviat
- La configuració d'una estació Meteocat ja no demana l'URL de l'API i utilitza l'endpoint oficial per defecte.
- Els noms dels sensors ESI es tradueixen als tres idiomes i la clau del sensor textual s'alinea amb la nomenclatura `description`, mantenint els identificadors d'entitat existents.
- S'aclareix que l'estimació de dies disponibles és per estació i que les estacions amb la mateixa clau API comparteixen quota.

## [1.2.151] - 2026-12-20

### Arreglat
- Les animacions Meteocons es mantenen actives quan Home Assistant mostra la imatge SVG.

## [1.2.150] - 2026-12-20

### Afegit
- Entitat d'imatge «Avisos actius» amb SVG animat i transparent dels avisos SMP vigents, reutilitzant les dades existents i sense consultes addicionals a l'API.

## [1.2.149] - 2026-12-20

### Canviat
- S'unifica la nomenclatura visible «Estació Meteocat» a les entitats, dispositius i documentació, mantenint els identificadors interns per compatibilitat.
- S'actualitza la captura del selector de tipus de concentrador.

### Arreglat
- L'atribució de l'entitat meteorològica ja no presenta l'estació com a «externa».

## [1.2.148] - 2026-12-20

### Afegit
- Interval mínim configurable entre execucions de cada automatització de llindar, per evitar repeticions quan el valor oscil·la al voltant del llindar. El valor `0` desactiva l’interval.

## [1.2.147] - 2026-12-20

### Afegit
- Confirmació abans d’eliminar una automatització, amb l’opció de conservar-la.

### Canviat
- La selecció de concentrador mostra només els tipus pendents com a opcions directes, sense el camp intern `mode`.
- S'unifica el nom visible «Estació Meteocat» a la interfície i la documentació.
- S'actualitza la captura del flux de configuració i les seves descripcions en català, castellà i anglès.

## [1.2.146] - 2026-12-19

### Canviat
- La configuració de concentradors només mostra els tipus pendents i informa quan ja estan tots configurats.
- La configuració d’una estació ofereix un menú navegable d’un sol clic amb les opcions traduïdes.

## [1.2.145] - 2026-12-19

### Canviat
- Les opcions del menú d’automatitzacions fan servir verbs en infinitiu en català.

## [1.2.144] - 2026-12-19

### Afegit
- Camp «Activada» per activar o desactivar cada automatització; les desactivades no s'avaluen ni executen accions.

### Canviat
- S'elimina el selector «En acabar»: **Envia** desa l'automatització i la **X** descarta els canvis pendents.

## [1.2.143] - 2026-12-19

### Arreglat
- El flux dels serveis d'estació desa correctament la configuració i les automatitzacions sense provocar errors.

### Canviat
- La pantalla d'automatitzacions ja no mostra el text introductori i identifica l'opció del menú amb ⚡.
- S'oculta l'etiqueta interna «task» del menú.

## [1.2.142] - 2026-12-19

### Arreglat
- Les pantalles de configuració de l’estació i les seves traduccions es mostren correctament en els tres idiomes.
- La gestió d’automatitzacions no queda bloquejada per una validació de clau API que correspon només a la configuració de l’estació.

## [1.2.141] - 2026-12-19

### Canviat
- La configuració de l’estació i la gestió d’automatitzacions s’obren des d’opcions separades i es desen de manera independent.
- El marcador ⚡ de les estacions amb automatitzacions té més espai respecte del nom i es netegen els marcadors antics en actualitzar-lo.
- Simplificada la descripció catalana de les automatitzacions de l’estació.

## [1.2.140] - 2026-12-19

### Canviat
- La configuració d'accions amb desencadenants s'anomena «Automatitzacions de l’estació» a la interfície i a la documentació en els tres idiomes.
- El marcador d'estacions amb automatitzacions passa a ser ⚡, amb més espai respecte del nom.
- La categoria mixta de l’ESI es tradueix com «Aiguaneu», «Sleet» i «Aguanieve».

## [1.2.139] - 2026-12-18

### Afegit
- Sensors numèric i literal de l’European Snow Index (ESI), disponibles per a les estacions locals i Meteocat i traduïts als tres idiomes.

## [1.2.138] - 2026-12-18

### Arreglat
- El concentrador delega l'estat de configuració al servei d'estació perquè Home Assistant pugui completar la primera actualització del coordinador.

## [1.2.137] - 2026-12-18

### Arreglat
- El workflow de compatibilitat diària utilitza Python 3.13 per instal·lar les dependències actuals de Home Assistant.

## [1.2.136] - 2026-12-18

### Arreglat
- Home Assistant troba correctament el handler de migració de les entrades d'estació existents.

## [1.2.135] - 2026-12-18

### Arreglat
- Les traduccions dels serveis d'estació declaren correctament `entry_type` i passen la validació de Hassfest.

### Canviat
- El botó per afegir un concentrador utilitza una etiqueta més concisa en català i castellà.
- La versió mínima de Home Assistant passa a ser la 2025.3.0, que inclou l'API necessària per als serveis d'estació.

## [1.2.134] - 2026-12-18

### Afegit
- Concentradors independents per a estacions Meteocat i estacions locals, amb cada estació configurada com a servei propi.

### Canviat
- Les configuracions d'estació existents es migren automàticament al nou model de concentradors i serveis.

## [1.2.133] - 2026-12-17

### Arreglat
- En mode estació local, el càlcul de «Boira» requereix humitat igual o superior al 95%, pluja a 0, vent inferior a 5 km/h i una diferència inferior a 0,5 °C entre la temperatura i el punt de rosada.

## [1.2.132] - 2026-12-14

### Canviat
- El botó per afegir una instància de la integració mostra «Afegeix estació» en català, amb les traduccions corresponents en anglès i castellà.

## [1.2.131] - 2026-12-14

### Canviat
- La integració es classifica com a dispositiu perquè Home Assistant mostri «Dispositius» i «Afegeix dispositiu»; el flux de configuració es manté igual.

## [1.2.130] - 2026-12-03

### Arreglat
- L'entitat meteorològica local declara la visibilitat en metres perquè Home Assistant la representi amb les unitats configurades.

### Canviat
- El selector del sensor d'ozó indica la unitat DU esperada pel camp meteorològic.
- La memòria cau persistent de prediccions es pot reutilitzar fins a 24 hores després del reinici.

## [1.2.129] - 2026-12-01

### Canviat
- S'actualitza el títol de la configuració d'actualitzacions automàtiques de prediccions en català, castellà i anglès.

## [1.2.128] - 2026-12-01

### Canviat
- El sensor de dies de predicció s'anomena «Dies disponibles predicció/avisos» i mostra si els avisos SMP estan activats per al càlcul.

## [1.2.127] - 2026-12-01

### Arreglat
- En mode local, la cache de predicció recent també s'utilitza durant la primera actualització després de reiniciar Home Assistant.

## [1.2.126] - 2026-12-01

### Canviat
- El sensor d'estat de l'última actualització utilitza un nom traduït sense «correcte»; el sensor de quotes segueix el mateix format que els altres timestamps.
- A l'arrencada, es consulten els avisos SMP activats si no se'n poden restaurar les dades anteriors.
- S'afegeixen missatges de diagnòstic per a la restauració de les dades de predicció i avisos.

## [1.2.125] - 2026-12-01

### Canviat
- A l'arrencada, es consulta la quota una vegada si cap actualització l'ha consultada abans.
- Es registra centralment cada intent de consulta per evitar peticions duplicades, també quan la petició falla.

## [1.2.124] - 2026-12-01

### Afegit
- Sensor visible de l'última consulta de quotes i atributs per consultar-ne l'hora o l'error.
- Restauració de l'estat dels avisos SMP després de reiniciar Home Assistant.

### Canviat
- L'entity ID de l'estat d'actualització acaba en `_update`; els IDs anteriors es migren automàticament.
- Les icones dels avisos SMP reflecteixen si hi ha un avís actiu.

## [1.2.123] - 2026-12-01

### Afegit
- Botó per actualitzar les quotes manualment sense refrescar altres dades.
- Sensor de l'última actualització d'avisos SMP, separat del de predicció.

### Canviat
- Els sensors d'avisos SMP mostren estats activat/desactivat localitzats, en lloc de la classe de seguretat.

## [1.2.122] - 2026-12-01

### Canviat
- Les quotes es refresquen després de consultar prediccions o avisos SMP.
- Afegida la icona d'actualització als avisos i normalitzada la minúscula de «predicció» als botons.

### Arreglat
- Els sensors binaris d'avisos continuen disponibles després d'una consulta manual quan la consulta automàtica està desactivada.
- Els errors en refrescar les quotes no descarten els avisos SMP obtinguts correctament.

## [1.2.121] - 2026-12-01

### Canviat
- Els `entity_id` generats per la integració fan servir sufixos anglesos estables, independentment de l'idioma de la interfície. Els IDs ja desats a Home Assistant no es migren automàticament.

### Afegit
- El botó per actualitzar avisos SMP està disponible encara que la consulta automàtica estigui desactivada.

### Arreglat
- L'estimació dels dies de quota de predicció inclou la consulta SMP diària quan està activada.

## [1.2.120] - 2026-12-01

### Afegit
- Botó per actualitzar manualment els avisos SMP, disponible a les estacions locals i Meteocat quan els avisos estan activats.
- Estats «Sí/No» per als sensors binaris de glaçada, pluja, vent i xafogor.

### Arreglat
- El callback d'alba i capvespre ja no genera un error per un argument inexistent.
- Les actualitzacions d'avisos no sobreescriuen dades de previsió actualitzades mentre la consulta és en curs.

## [1.2.119] - 2026-12-01

### Afegit
- Sensors binaris de diagnòstic per indicar si les prediccions diària i horària estan activades.
- Avís per temps violent com a tipus específic de sensor.

### Canviat
- El sensor resum d'avisos ara s'anomena «Avisos actius».

### Arreglat
- Afegides icones al sensor binari de configuració dels avisos.

## [1.2.118] - 2026-12-01

### Afegit
- Sensor binari de diagnòstic que indica si els avisos de perill estan activats.

## [1.2.117] - 2026-12-01

### Canviat
- Eliminada l'actualització automàtica dels IDs d'entitat i la neteja del registre SMP; els IDs es poden regenerar des de Home Assistant.

## [1.2.116] - 2026-12-01

### Canviat
- Aclarit en català, castellà i anglès que els avisos només es consulten a les 07:00.

## [1.2.115] - 2026-12-01

### Arreglat
- Migrats els IDs numerats dels sensors SMP a IDs descriptius basats en l'estació i el meteor.
- Els noms visibles dels sensors per meteor indiquen «Avís per ...».

## [1.2.114] - 2026-12-01

### Arreglat
- Els sensors binaris d'avisos mostren els noms dels meteors en lloc del nom de l'estació.
- Retirat el sensor específic de temps violent i eliminada la seva entitat antiga del registre.

## [1.2.113] - 2026-12-01

### Afegit
- Avisos SMP vigents com a sensors binaris, amb resum general i entitats per meteor, filtrats per comarca.
- Opció per activar la consulta diària d'avisos a les 07:00; desactivada per defecte i sense consulta inicial ni preavisos.

### Canviat
- Aclarides les etiquetes dels sensors de quota i l'estat del resum de quotes.
- El text del flux de configuració avisa que activar avisos consumeix una consulta addicional diària.

### Arreglat
- Les fallades de consulta dels avisos es mostren com a error i no com si no hi hagués cap avís.
- La consulta SMP no fa reintents automàtics per evitar crides addicionals.

## [1.2.112] - 2026-11-30

### Canviat
- Els sensors de predicció diària i horària apareixen entre els sensors normals, no dins de Diagnòstics.

## [1.2.111] - 2026-11-30

### Arreglat
- Les respostes HTTP 429 ja no es reintenten immediatament ni deixen fora de servei el coordinador local; es conserven les dades existents i es podrà tornar a provar en una actualització manual o programada.

## [1.2.110] - 2026-11-30

### Afegit
- Sensor de diagnòstic amb el resum de quotes de tots els plans de l'API i els seus detalls als atributs.

### Canviat
- El coordinador i les plataformes fan servir `ConfigEntry.runtime_data` i segueixen el cicle de vida recomanat per Home Assistant.
- Els sensors de darrera i pròxima actualització del mode local s'identifiquen com a actualitzacions de predicció; el mode d'estació manté separades les mesures i les prediccions.

### Arreglat
- Millorada la gestió de reintents, errors i planificació per evitar consums innecessaris de quota i actualitzacions marcades com a correctes quan fallen.
- Corregides les conversions d'unitats de sensors locals i l'associació ambigua d'estacions a municipis.
- Mantinguda la compatibilitat amb versions antigues de Home Assistant per al tipus `ConfigEntry` i la inicialització del coordinador.

## [1.2.109] - 2026-11-29

### Afegit
- Memòria cau persistent de prediccions, reutilitzada després d'un reinici si té com a màxim 8 hores i correspon al municipi configurat.
- Neteja de la memòria cau quan s'elimina una entrada de la integració.

## [1.2.108] - 2026-11-29

### Arreglat
- L'estació local continua operativa quan la predicció no està disponible per manca de quota.

### Canviat
- Les recàrregues de configuració reutilitzen les dades existents quan no cal consultar l'API.

## [1.2.107] - 2026-11-28

### Arreglat
- Les accions de les regles per estació ara són compatibles amb els formats antics i actuals de Home Assistant.

### Canviat
- La informació dels dispositius ja no presenta la versió de la integració com a microprogramari.

## [1.2.106] - 2026-11-28

### Afegit
- Permesa la cancel·lació d'una regla mentre es configura, sense sortir de les opcions de l'estació.

### Canviat
- La pantalla de regles apareix sempre al final del flux d'opcions; els selectors de comparació i gestió s'han convertit en desplegables.
- Simplificades les etiquetes dels paràmetres i aclarit que els llindars es comparen amb els valors directes de la font, sense conversió d'unitats.

## [1.2.105] - 2026-11-28

### Afegit
- Regles opcionals per estació que comparen paràmetres locals o de Meteocat amb un llindar i executen les accions configurades en passar de falsa a certa. La primera lectura inicialitza cada regla sense executar-ne l'acció.

### Canviat
- «Fa xafogor» ara es basa en un punt de rosada ≥ 18 °C: en mode local prioritza el sensor configurat i, si no n'hi ha, el calcula amb temperatura i humitat; en mode Meteocat el calcula amb les mesures XEMA de temperatura i humitat.
- Actualitzats els noms dels sensors binaris de condició i les traduccions per presentar-los com a estats afirmatius.

## [1.2.104] - 2026-11-25

### Canviat
- Els sensors de només lectura amb informació de configuració (ubicació, horaris i prediccions) apareixen al grup Diagnòstics, perquè Home Assistant no permet la categoria Configuració en entitats sensor.

## [1.2.103] - 2026-11-25

### Arreglat
- Actualitzada la cerca del dispositiu perquè eviti l'API obsoleta de Home Assistant i continuï sent compatible amb versions anteriors.

### Canviat
- Els sensors de municipi, comarca, latitud i longitud del mode local ara apareixen al grup Configuració.
- Simplificats els noms dels sensors de predicció a «Predicció diària» i «Predicció horària».

## [1.2.102] - 2026-11-25

### Afegit
- Sensors binaris calculats per a glaçada (temperatura ≤ 0 °C), pluja local (intensitat > 0), vent (velocitat > 0) i xafogor (UTCI > 25 °C), condicionats a la disponibilitat de les dades necessàries.
- Grup de configuració del dispositiu per a dades d'ubicació, horaris d'actualització i estat de les prediccions diària i horària.

### Canviat
- Actualitzada la documentació en català, anglès i castellà per descriure les entitats i els seus criteris.

## [1.2.101] - 2026-11-06

### Canviat
- Actualitzada la documentació d'instal·lació per al Mercat de Home Assistant i alineades les versions en català, anglès i castellà.

## [1.2.100] - 2026-11-03

### Canviat
- La informació dels dispositius mostra `@pacmanforever` com a fabricant i la versió de la integració com a microprogramari.

## [1.2.99] - 2026-11-02

### Arreglat
- Es respecta l'estat desactivat dels sensors triat per l'usuari en reiniciar o recarregar la integració.
- Eliminats els fitxers de bytecode de Python del paquet de la integració.

## [1.2.98] - 2026-10-24

### Arreglat
- Afegida la traducció anglesa a `translations/en.json` perquè Home Assistant mostri els textos del config flow quan no hi ha una traducció específica per a l'idioma de l'usuari.

## [1.2.97] - 2026-10-18

### Afegit
- Afegida la icona de marca local de la integració per a la publicació a HACS.

### Canviat
- Eliminada la dependència `aiohttp` del manifest perquè Home Assistant ja la proporciona.

## [1.2.96] - 2026-09-22

### Arreglat
- **Llicència del repositori**: Substituït el resum curt de la GPL pel text estàndard complet de GPL-3.0 perquè GitHub i HACS la puguin identificar correctament.

### Canviat
- **Compatibilitat diària**: El workflow de comprovació diària i la documentació associada passen a referir-se només al canal estable de Home Assistant.

### Tests
- Afegit un test de regressió perquè una condició local mapejada a `sunny` es normalitzi a `clear-night` quan és de nit.

## [1.2.94] - 2026-05-29

## [1.2.95] - 2026-05-29

### Afegit
- **Nit serena calculada**: Ara la condició `clear-night` (nit serena) es deriva automàticament quan la condició resolta és `sunny` i el sol està sota l'horitzó, sense necessitat de mapping explícit. Documentat i testejat explícitament.

### Canviat
- **Documentació**: Afegida la condició `clear-night` com a condició calculada als tres idiomes.

### Tests
- Afegit test explícit per a la normalització de `sunny` a `clear-night` en mode local.

### Afegit
- **Condicions calculades en mode local**: Afegit el sensor local d'**intensitat de pluja (mm/h)** i el càlcul automàtic de les condicions `rainy`, `pouring`, `lightning-rainy`, `windy` i `fog` quan els sensors necessaris estan configurats.

### Canviat
- **Estació local**: La condició climàtica del `weather` local ara prioritza els overrides calculats, després el mapping base local i finalment el fallback a la predicció del Meteocat.
- **Config flow**: La pantalla de sensors locals i les seves traduccions mostren les unitats a totes les etiquetes i inclouen el camp d'**intensitat de pluja (mm/h)**.
- **Documentació**: Els README en català, anglès i castellà expliquen clarament les regles, prioritats i limitacions de les condicions calculades en mode local.

### Tests
- Afegits tests específics per a totes les condicions forçades implementades i cobertura addicional als camins crítics de `button.py` i `coordinator.py`.
- Suite completa validada: `565 passed`, cobertura total `96.23%`.

## [1.2.93] - 2026-05-02

### Arreglat
- **CI tests**: Corregit el test `test_local_weather_tracks_local_condition_entity` perquè no deixi timers solars penjats al teardown en entorns Python 3.11.

### Tests
- Suite completa validada: `548 passed`.

## [1.2.92] - 2026-05-02

### Arreglat
- **Condició climàtica local**: La `weather` local ara s'actualitza quan canvia el sensor de condició local i fa fallback a la predicció si el valor local és invàlid o no està mapejat.
- **Mapeig personalitzat**: A l'edició del mapping personalitzat ja no es mostren per defecte els valors de Meteocat quan no hi ha cap mapping guardat.

### Canviat
- **Traduccions**: Afegits avisos de consum de quota a la pantalla de predicció i exemples més clars al formulari de mapping personalitzat.
- **Català UI**: Polides diverses cadenes del flux de configuració perquè sonin més naturals.

### Tests
- Afegits tests per cobrir el fallback de la condició local, la subscripció al sensor de condició i el preomplert del mapping personalitzat.
- Suite completa validada: `548 passed`.

## [1.2.91] - 2026-05-02

### Afegit
- **Instruccions del repositori**: Afegit [`.github/copilot-instructions.md`] amb context específic del projecte Meteocat per a assistents i automatitzacions.
- **Manteniment de workflows**: Afegit el workflow [`.github/workflows/keepalive.yml`] per evitar que GitHub desactivi automatismes per inactivitat.

### Canviat
- **Script de cobertura**: Actualitzats els permisos de `scripts/update_coverage.py` perquè no requereixi bit executable.

## [1.2.90] - 2026-05-02

### Arreglat
- **Condició climàtica de l’Estació Meteocat**: L'entitat `weather` de l’Estació Meteocat ara prioritza correctament la predicció horària per determinar la condició actual i només fa fallback a la predicció diària si està activada a la configuració.
- **Consum de quota**: La predicció diària ja no s'utilitza com a fallback quan està desactivada explícitament per estalviar consultes.
- **Seguretat de logs**: Eliminada l'exposició de dades sensibles de configuració i fragments de la clau API als logs del coordinator.
- **Reautenticació**: Eliminat codi mort al flux de reautenticació.
- **Coordinator**: Evitada la mutació directa de `entry.options` quan és `None`, utilitzant valors per defecte sense modificar el `ConfigEntry`.
- **Traduccions**: Corregides cadenes en castellà amb cometes sobreres.

### Canviat
- **Documentació**: Actualitzada la descripció del comportament de la condició climàtica al README i als docstrings per reflectir el funcionament real de les estacions Meteocat i locals.

### Tests
- Afegits tests de regressió per validar la prioritat de la predicció horària, el fallback a la diària i el respecte a la configuració de consum.
- Suite completa validada: `545 passed`.

## [1.2.89] - 2026-01-16

### Arreglat
- Millora en la gestió d'errors (fallback) quan falla el càlcul de dia/nit a l'entitat `weather`.
- Correcció en els tests unitaris per validar correctament els fallades de les llibreries solars.

## [1.2.88] - 2026-01-13

### Arreglat
- Correcció en els tests per evitar "Lingering timers" en el càlcul solar.
- Correcció en descripció README: "Dades en temps real" -> "Dades actualitzades".

## [1.2.87] - 2026-01-13

### Afegit
- **Icona de nit precisa**: El càlcul de dia/nit ara utilitza les coordenades exactes de l'estació (o municipi local) en lloc de la posició de Home Assistant.
- **Actualització solar**: La icona del temps ara s'actualitza automàticament a la sortida i posta de sol (localitzada a l'estació).

### Canviat
- **Atribució**: Clarificada la font de les dades en l'entity weather ("Estació X (Meteocat/local)").
- **Requirements**: Actualitzada la documentació sobre gestió d'errors.

## [1.2.86] - 2026-01-10

### Arreglat
- **Inicialització**: Forçada l'actualització inicial dels sensors UTCI i Beaufort per a l’Estació Meteocat si el coordinador ja té dades. Evita l'estat "Desconegut" a l'inici.
- **Mode Local**: Assegurat que el sensor Beaufort funcioni encara que faltin sensors de temperatura/humitat (necessaris per UTCI però no per Beaufort).

## [1.2.85] - 2026-01-10

### Arreglat
- **Càlcul Beaufort**: Ajustats els rangs de velocitat (km/h) per coincidir exactament amb la taula oficial. Corregeix la classificació de vents en els límits dels rangs (ex: 6.44 km/h ara és grau 2).

## [1.2.84] - 2026-01-10

### Arreglat
- **Literals**: Eliminats parèntesis redundants a les descripcions Beaufort.

## [1.2.83] - 2026-01-10

### Canviat
- **Traduccions**: Revisions de les descripcions Beaufort en Català per fer-les coincidir amb les oficials (Pla Alfa).
- **Documentació**: Actualització de la taula Beaufort al README.

## [1.2.82] - 2026-01-10

### Afegit
- **Escala Beaufort**: Nous sensors d'índex (0-17) i descripció per a estacions i municipis locals.
- **Documentació**: Taules descriptives per a UTCI i Beaufort al README.
- **Traduccions**: Textos complets per a tots els estats Beaufort.

### Canviat
- **UTCI**: Refinament noms sensors i documentació.

## [1.2.81] - 2026-01-10

### Arreglat
- **Condició Climàtica**: Eliminat l'ús incorrecte de la variable de precipitació (35) com a estat del cel. Això permet que el sistema utilitzi correctament la previsió municipal per determinar la icona del temps quan l'estació no reporta l'estat del cel.

## [1.2.80] - 2026-01-10

### Canviat
- **Mapeig Condicions**: Canviat el comportament quan no es troba un codi de condició climàtica.
  - Abans: `exceptional` (Excepcional)
  - Ara: `Unknown` (Desconegut)
  - Això evita que condicions com boira o altres fenòmens no mapejats apareguin com a excepcionals (icona d'alerta) quan simplement no tenim una icona específica assignada o el codi és nou. Ara es mostrarà com a desconegut, que és el comportament estàndard de Home Assistant.

## [1.2.79] - 2026-01-10

### Canviat
- **Mapeig Condicions**: Canviat el valor per defecte quan no es troba un codi de condició climàtica.
  - Abans: `cloudy` (Ennuvolat)
  - Ara: `exceptional` (Excepcional)
  - Això permet identificar més fàcilment quan l'API retorna un codi nou o desconegut que no està contemplat en el mapeig actual.

## [1.2.78] - 2026-01-10

### Corregit
- **UTCI de l’Estació Meteocat**: Corregit error on el sensor UTCI de l’Estació Meteocat mostrava "Desconegut".
  - El sensor intentava llegir les dades de l'API en un format incorrecte ("mesures").
  - S'ha actualitzat per llegir l'estructura correcta ("measurements" -> llista d'estacions -> variables).

## [1.2.77] - 2026-01-09

### Canviat
- **Eliminades dependències externes**: S'ha eliminat la dependència de `pythermalcomfort` per evitar errors d'instal·lació.
- **Càlcul Tèrmic (AAT)**: S'utilitza l'índex "Australian Apparent Temperature" (AAT) com a mètode robust per calcular la sensació tèrmica (Vent/Humitat) sense dependències pesades.
  - Això corregeix l'error d'instal·lació "Requirements not found".
  - Manté l'efecte de refredament del vent (Wind Chill) correcte.

## [1.2.76] - 2026-01-09

### Corregit
- **Càlcul UTCI**: Corregida la fórmula de càlcul de l'índex UTCI.
  - S'ha implementat l'ús de la llibreria `pythermalcomfort` per a una major precisió.
  - S'ha afegit un mètode de fallada (Australian Apparent Temperature) robust per quan la llibreria no està disponible.
  - Solucionat l'error on el vent augmentava la temperatura en lloc de reduir-la.

## [1.2.75] - 2026-01-09

### Corregit
- **Manifest**: Corregit error de sintaxi (coma final) en `manifest.json` que provocava error en la validació.

## [1.2.74] - 2026-01-09

### Afegit
- **Sensors UTCI**: Nous sensors per a l'Índex Climàtic Tèrmic Universal (UTCI).
  - Sensor numèric (ºC) calculat en base a temperatura, humitat i vent.
  - Sensor literal (Estat de Confort Tèrmic) amb text descriptiu i icona dinàmica.
  - Disponibles tant per a les estacions Meteocat (XEMA) com per a les locals (si tenen sensors).
- **Tests**: Incrementada la cobertura de tests al 96% amb nous tests per a UTCI.

### Corregit
- **Config Flow**: Corregit error de validació en `MeteocatOptionsFlow` que impedia visualitzar correctament les opcions editables.
- **Traduccions**: (ca) Canviat el text "Sensor que indica la condició" per "Sensor que indica la condició climàtica" per major claredat.

### Afegit
- **Tests**: Incrementada la cobertura de tests al 95.3% amb nous tests per a l'API i gestió de codificació.

## [1.2.72] - 2026-01-08

### Corregit
- **CI**: Correcció del workflow de tests component per incloure una cobertura completa.

## [1.2.71] - 2026-01-08

### Afegit
- **Coverage**: Actualització de l'script de càlcul de cobertura.

## [1.2.70] - 2026-01-08

### Afegit
- **Documentació**: Nova documentació sobre variables XEMA.
- **Sensor**: Càlcul d'acumulació diària per a precipitació (variable 35).
- **Traduccions**: Correcció de termes per condicions climàtiques (ca).
- **Config Flow**: Recuperació automàtica del mapeig per defecte.

## [1.2.67] - 2026-01-08

### Afegit
- **Config Flow V2**: Nova estructura de configuració.
- **Tests**: Reestructuració completa dels tests.

### Corregit
- **Manifest**: Correcció de sintaxi JSON (coma final).
- **Traduccions**: Adaptació al Config Flow V2.
- **Opcions**: Correccions en la gestió de condicions personalitzades.

## [1.2.66] - 2026-01-08

### Millorat
- **Codi**: Refactorització important per eliminar codi duplicat i optimitzar la lògica a `weather.py`, `sensor.py` i `coordinator.py`.
- **Docs**: Implementat badge de cobertura dinàmic al README que s'actualitza automàticament.

### Corregit
- **Tests**: Solucionats tests intermitents mitjançant la millora del patching de `_is_night`.
- **Robustesa**: Millorada la gestió d'errors en el càlcul de `_is_night`.

## [1.2.63] - 2026-01-07

### Corregit
- **Sensors**: Corregit el mateix error del tractament del valor '0' en les entitats sensor de predicció (`_forecast_daily` i `_forecast_hourly`), que provocava el mateix problema visual que a l'entitat weather principal.

## [1.2.62] - 2026-01-07

### Corregit
- JSON Invàlid: Eliminada la coma final al `manifest.json` que provocava fallades en la validació CI.

## [1.2.61] - 2026-01-07

### Afegit
- Logging de depuració addicional per al diagnòstic de valors de temperatura zero.

## [1.2.60] - 2026-01-07

### Corregit
- **Weather**: Corregit error on valors de '0' (ex. temperatura mínima 0ºC) s'interpretaven com a dades faltants i s'ignoraven.

## [1.2.59] - 2026-01-07

### Corregit
- **Weather** (Mode Local): Corregit comportament on la configuració de predicció horària/diària a les Opcions (`entry.options`) s'ignorava si no estava present a la configuració inicial (`entry.data`).
- **Weather**: Corregit error de parseig de precipitació en la predicció horària quan l'API retorna un objecte singular ("valor") en lloc de llista ("valors").

## [1.2.58] - 2026-01-07

### Corregit
- **Weather**: Solucionat error "TypeError: get_astral_event_date()" eliminant arguments obsolets (lat/lon) en la crida a l'helper de Sun. Ara utilitza la configuració global de Home Assistant.
- **Forecast**: Corregit problema amb la predicció horària que no es mostrava a causa de canvis en els noms de les claus de l'API (suport per a claus alternatives: 'temperatura', 'estat', 'precipitatció').

## [1.2.57] - 2026-01-07

### Qualitat
- **Tests**: Afegits nous tests per garantir la cobertura del codi dels sensors per sobre del 95% (fixat al 97%).

## [1.2.56] - 2026-01-07

### Millores
- **Optimització**: Eliminat l'atribut `forecast` (raw) dels sensors de predicció diària i horària per reduir la mida de l'objecte d'estat a la base de dades i evitar limitacions de Home Assistant (>16KB). Es manté `forecast_ha`.
- **Qualitat**: Incrementada la cobertura de tests al 95%.

### Corregit
- **Config Flow**: Corregida la validació de banderes booleanes en el flux d'opcions per a entrades antigues.
- **Config Flow**: Millora en la gestió de tipus de mapeig invàlids.

## [1.2.55] - 2026-01-07

### Canvis
- **Tipus d'Integració**: Canviat el tipus d'integració de `hub` a `service`. Això canviarà la classificació a la interfície de Home Assistant, mostrant les entrades com a serveis ("Services") o entrades genèriques, evitant la confusió de "Hub" (Concentrador) que no s'adiu amb un servei al núvol.
- **Interfície**: Actualitzat el literal del formulari de mapeig personalitzat per avisar sobre la modificació de valors.

### Corregit
- **Gestió de Quota**: Corregit un error on el consum de quota no s'actualitzava si es realitzava una actualització que incloïa predicció o mesures forçades. Ara sempre que es faci una crida API que consumeixi quota, es refrescarà el comptador de peticions restants.

## [1.2.54] - 2026-01-07

### Corregit
- **Last Measurements Update**: El sensor "Última actualització mesures" de les estacions Meteocat ara només s'actualitza quan realment es descarreguen mesures, no quan s'actualitza només la predicció.
- **Configuració**: Corregit l'ordre del llistat de mapeig de condicions personalitzat a les opcions. Ara es mostra ordenat numèricament (ex: 0, 1, 2, 10...) en lloc d'alfabèticament.

## [1.2.53] - 2026-01-07

### Corregit
- **Arquitectura de Sensors**: Desacoblats completament els sensors de configuració (Municipi, Comarca, Província, Temps d'Actualització) de la classe `CoordinatorEntity`. Ara hereten directament de `SensorEntity` per garantir que el seu estat mai estigui lligat a l'èxit o fracàs de les crides API. Això elimina definitivament el problema de "No disponible" en aquestes entitats estàtiques.
- **Categoria d'Entitat**: Eliminada la categoria `CONFIG` per a aquests sensors. Ara es tracten com a sensors estàndard per evitar problemes de visibilitat o càrrega associats a categories restringides.

## [1.2.52] - 2026-01-07

### Corregit
- **Sensors de Configuració**: Afegida la propietat `available` explícita als sensors de Província per evitar que apareguin com a "No disponibles".
- **Estabilitat**: Reforçada la logica de disponibilitat en tots els sensors que depenen de dades estàtiques (Configuració).

## [1.2.51] - 2026-01-07

### Corregit
- **Error Crític**: Corregit un error `NameError: name 'entity_registry' is not defined` que impedia la càrrega de la integració.

## [1.2.46] - 2026-01-07

### Corregit
- **Entitats de Configuració**: Mogudes les entitats de Latitud, Longitud i Altitud al grup de sensors per evitar que apareguin deshabilitades per defecte.
- **Disponibilitat**: Eliminada la categoria `CONFIG` i els listeners de registre en sensors geogràfics i de temps d'actualització per millorar la compatibilitat i assegurar que les entitats estiguin sempre habilitades.

- **Sensors Geològics**: Revertit el canvi de categoria dels sensors d'altitud, latitud i longitud. Mantenen `EntityCategory.CONFIG` però amb el listener del registre d'entitats que evita que es deshabilten quan es mouen entre grups.

## [1.2.44] - 2025-01-02

### Corregit
- **Disponibilitat dels Sensors de Configuració**: Millorat el mètode `async_added_to_hass` per escoltar esdeveniments del registre d'entitats i re-habilitar automàticament els sensors de configuració quan es deshabilten en moure's entre grups a la interfície d'usuari de Home Assistant.

## [1.2.43] - 2025-01-02

### Corregit
- **Sintaxi JSON**: Eliminada coma final no permesa al manifest.json que impedia la càrrega de la integració a HACS.

## [1.2.42] - 2025-01-02

### Corregit
- **Disponibilitat dels Sensors de Configuració**: Millorat el mètode `async_added_to_hass` per cridar primer al mètode pare i esperar les actualitzacions del registre d'entitats, assegurant una gestió més robusta de l'estat d'habilitació dels sensors de configuració quan es mouen entre grups.

## [1.2.41] - 2025-01-02

### Corregit
- **Disponibilitat dels Sensors de Configuració**: Implementat `async_added_to_hass` en tots els sensors de configuració per gestionar correctament els canvis de categoria d'entitat al registre d'Home Assistant, assegurant que els sensors es mantinguin sempre disponibles i habilitats després de ser moguts entre grups.

## [1.2.40] - 2025-01-02

### Corregit
- **Disponibilitat dels Sensors de Configuració**: Arreglada definitivament la disponibilitat dels sensors de categoria "configuració" configurant `_attr_available = True` abans de la inicialització del coordinador, assegurant que es mostrin sempre com a disponibles a la interfície d'usuari.

## [1.2.39] - 2025-01-02

### Corregit
- **Disponibilitat dels Sensors de Configuració**: Reforçada la disponibilitat dels sensors de categoria "configuració" mitjançant múltiples mecanismes per assegurar que sempre retornin `True` i es mostrin correctament disponibles a la interfície d'usuari.

## [1.2.38] - 2025-01-02

### Millorat
- **Cobertura de Tests**: Afegida cobertura de tests completa per als sensors de configuració, assegurant que la disponibilitat i l'activació per defecte funcionin correctament.

## [1.2.37] - 2025-12-21

### Corregit
- **Disponibilitat dels Sensors de Configuració**: Corregida la disponibilitat dels sensors de categoria "configuració" (Comarca, Municipi, Província, Latitud, Longitud, Altitud) perquè sempre retornin `True`, assegurant que es mostrin correctament a la interfície d'usuari. A més, aquests sensors ara s'activen per defecte per mostrar els seus valors immediatament.

## [1.2.36] - 2025-12-21

### Millorat
- **Organització de Sensors per Categories**: Reorganitzats els sensors d'entitats per millorar la interfície d'usuari. Els sensors geogràfics (Comarca, Municipi, Província, Latitud, Longitud) i de temps d'actualització (Hora d'actualització 1, 2, 3) ara apareixen a la categoria "configuració" en lloc de barrejar-se amb sensors de mesura o diagnòstic, tant per a les estacions Meteocat com per a les locals.

### Corregit
- **Interfície de Configuració de Prediccions**: Corregida la visualització dels controls de predicció horària i diària per mostrar checkboxes en lloc de selectors True/False, millorant la usabilitat en la creació i edició d'estacions.

## [1.2.35] - 2025-12-15

### Corregit
- **Traduccions del Flux de Configuració**: Afegides traduccions completes per als errors de validació en el context de configuració, assegurant que tots els missatges d'error es mostrin correctament traduïts en la creació d'estacions.

## [1.2.34] - 2025-12-15

### Corregit
- **Traduccions Completes del Flux d'Opcions**: Afegides traduccions completes per als errors de validació en el context d'opcions, assegurant que tots els missatges d'error es mostrin correctament traduïts tant en la creació com en l'edició d'estacions.

### Millorat
- **Tests de Regressió**: Afegits tests integrals per validar el comportament de validació de prediccions en tots els modes d'estacions.
- **Neteja de Codi**: Eliminat fitxer obsolet del sistema d'agents.

## [1.2.33] - 2025-12-15

### Corregit
- **Errors de Validació No Traduïts**: Solucionats els missatges d'error no traduïts ("value must be one of ['custom', 'meteocat']" i "must_select_one_forecast") que apareixien en els fluxos de configuració durant la creació i edició d'estacions.
- **Validació de Tipus Booleans**: Afegida validació defensiva per assegurar que els valors de forecast (enable_daily, enable_hourly) siguin sempre booleans vàlids, prevenint errors de validació.
- **Controls de Validació Explícits**: Canviats els controls de validació de condicions ambigus (`not enable_daily`) a controls explícits (`enable_daily is False`) per evitar problemes amb valors `None`.

### Millorat
- **Robustesa del Flux d'Opcions**: Millorada l'estabilitat dels fluxos de configuració amb validacions més robustes i correcció automàtica de dades corruptes.

## [1.2.31] - 2025-12-14

### Corregit
- **Separació Data/Options**: Corregida la separació entre `data` i `options` en el options flow. Ara les opcions editables es llegeixen i es guarden correctament, solucionant problemes de corrupció en edicions múltiples.
- **Edició Múltiple d'Estacions Locals**: Solucionat el problema de corrupció de dades quan s'edita la mateixa estació local múltiples vegades consecutives.
- **Canvi de Mapping Type**: Corregida la gestió de canvis de mapping type entre edicions, assegurant que les dades custom es preserven/netegen correctament.
- **Validació de Mapping Type**: Millorada la validació i correcció automàtica de valors invàlids de mapping_type en entrades existents.

### Millorat
- **Tests de Seqüències**: Afegits tests integrals per a seqüències d'edició múltiple, incloent canvis de mapping type i edicions consecutives, cobrint escenaris que abans fallaven.
- **Robustesa del Options Flow**: Millorada l'estabilitat general del flux d'opcions amb millor gestió d'estat entre edicions.

## [1.2.30] - 2025-12-14

### Corregit
- **API Key Preservation per Estacions Meteocat**: Solucionat el problema de pèrdua d'API key durant l'edició d'opcions d'estacions Meteocat. Ara l'API key es valida i migra automàticament des d'opcions a dades durant l'inici del flux d'opcions, independentment dels canvis d'usuari.
- **Robustesa del Flux d'Opcions**: Millorada la lògica de migració d'API key per assegurar que sempre estigui disponible, amb logging detallat per depuració.
- **Tests de Migració**: Afegits tests integrals per verificar la preservació i migració d'API key en estacions Meteocat, amb verificacions intermèdies per assegurar la integritat en cada pas.

### Millorat
- **Separació de Lògica**: Refactoritzada la lògica d'opcions per separar la migració d'API key dels canvis de configuració d'usuari, fent el codi més mantenible i robust.

## [1.2.29] - 2025-12-14

### Corregit
- **Validació de Mapping Type**: Millorada la validació del tipus de mapping amb fallback segur per evitar errors "value must be one of ['custom', 'meteocat']" durant l'edició d'estacions.
- **API Key Preservation**: Reforçada la preservació de l'API key durant tot el flux d'opcions editant, assegurant que es manté en tots els passos del procés.
- **Logging de Debug**: Afegit logging detallat per diagnosticar problemes de validació de mapping_type.
- **Tests Integrals**: Afegits tests integrals que verifiquen la seqüència completa d'edició d'estacions locals, incloent preservació d'API key i validació de mapping types.

### Millorat
- **Robustesa del Flux d'Opcions**: Millorada l'estabilitat del flux d'edició d'opcions amb validacions més robustes i preservació de dades crítica.

## [1.2.28] - 2025-12-14

### Corregit
- **API Key Preservation**: S'ha corregit definitivament el problema de corrupció d'estacions durant l'edició fent l'API key immutable. Ara l'API key només s'emmagatzema a `entry.data` (immutable) i no a `entry.options` (mutable). S'ha afegit lògica de migració automàtica per entrades existents.
- **Tests**: Afegits tests de migració per verificar que l'API key es mou correctament de `options` a `data` quan cal.

## [1.2.27] - 2025-12-14

### Corregit
- **Traduccions**: Afegit el step "condition_mapping_type_local" a strings.json per evitar que es mostri "Opcions" com a títol genèric.
- **Labels**: Corregit el label del camp mapping_type per mostrar el text traduit correctament.
- **API Key Preservation**: S'ha corregit un problema on l'API key es perdia quan s'editaven les opcions d'estacions locals i s'utilitzava mapping personalitzat de condició climàtica.

## [1.2.26] - 2025-12-14

### Corregit
- **Corrupció d'estacions Meteocat**: S'ha corregit un error crític on editar una estació Meteocat o reiniciar Home Assistant provocava que l'estació quedés corrupta amb error d'autenticació 403. Ara es valida que la clau API existeixi abans de guardar els canvis.

## [1.2.25] - 2025-12-14

### Corregit
- **Traduccions d'opcions**: S'han afegit les traduccions faltants per al step `condition_mapping_type_local` a `strings.json`, corregint el títol que apareixia com "Opcions" en comptes de "Condició climàtica" i el label del camp mapping_type.
## [1.2.25] - 2025-12-13

### Corregit
- **Corrupció d'estacions Meteocat**: S'ha corregit un error crític on editar una estació Meteocat o reiniciar Home Assistant provocava que l'estació quedés corrupta amb error d'autenticació 403. Ara es valida que la clau API existeixi abans de guardar els canvis.

## [1.2.24] - 2025-12-13

### Millorat
- **Manteniment**: Versió de manteniment per resoldre problemes de caché de traduccions.

## [1.2.23] - 2025-12-13

### Millorat
- **Manteniment**: Versió de manteniment amb millores internes.
- **Documentació**: S'ha documentat que els títols de les pantalles d'opcions mostren "Configura la predicció de Meteocat" per a les estacions Meteocat i "Configura l'estació local" per a les estacions locals, tal com està implementat al codi.

## [1.2.22] - 2025-12-13

### Corregit
- **Flux d'opcions**: S'ha corregit la selecció del tipus de mapping a l'editar estacions locals, eliminant un paràmetre que interferia amb la visualització del valor per defecte.
- **Tests**: S'han actualitzat els tests de traduccions per coincidir amb els fitxers de traduccions actuals.

## [1.2.21] - 2025-12-13

### Millorat
- **Gestió de dades i opcions**: Separades correctament les dades immutables (API key en `data`) de les configuracions editables (temps d'actualització i opcions de forecast en `options`) per prevenir corrupció d'entrades quan s'editen múltiples vegades.

### Corregit
- **Error "already_in_progress"**: Solucionat l'error que apareixia quan es creaven estacions locals, eliminant l'actualització innecessària del context del flow.
- **Flux d'opcions**: Millorada l'estabilitat del flux d'opcions amb logging detallat per diagnosticar problemes.
- **Tests**: Arreglat el test d'opcions flow per verificar correctament la preservació de l'API key.

## [1.2.20] - 2025-12-12

### Notes de la versió
- Versió de manteniment amb millores de validació UI i estabilitat.

## [1.2.19] - 2025-12-12

### Corregit
- **Validació UI**: Els camps de temperatura i humitat requerits en les pantalles de sensors locals ara mostren correctament l'estil d'error (vora vermella) quan es deixen en blanc, tant en creació com en edició d'estacions.
- **Preservació de la clau API**: Millorada la preservació de la clau API en editar configuracions, emmagatzemant-la tant a `data` com a `options` per major seguretat. Afegit logging detallat al coordinador per diagnosticar problemes amb la clau API.

## [1.2.18] - 2025-12-12

### Corregit
- **Preservació de la clau API**: Corregit el problema on la clau API es perdia quan s'editava una estació o configuració local. Ara es garanteix que la clau API es manté en les dades de l'entrada durant tot el flux d'opcions.

## [1.2.17] - 2025-12-12

### Corregit
- **Preservació de la clau API**: Corregit el problema on la clau API es perdia quan s'editava una estació o configuració local. Ara es garanteix que la clau API es manté en les dades de l'entrada durant tot el flux d'opcions.

## [1.2.16] - 2025-12-12

### Millorat
- **Flux de reconfiguració**: Simplificat el flux de reconfiguració per saltar l'entrada de clau API i anar directament a la selecció de mode
- **Camp URL de l'API**: Sempre visible en el pas inicial per a major consistència
- **Traduccions**: Afegit missatge d'advertència a la pantalla de sensors locals sobre les limitacions de les targetes meteorològiques

### Corregit
- **Flux d'opcions locals**: Afegit title_placeholders faltants al pas init_local per evitar errors de traducció

## [1.2.15] - 2025-12-12

### Millorat
- **Flux d'edició d'estacions locals**: Reordenat el flux d'opcions per coincidir amb el de creació (sensors → tipus de mapping)
- **Interfície de reconfiguració**: Ocultat el camp URL de l'API quan es reconfiguren entrades existents
- **Títols de pantalles**: Millorat el títol de l'edició d'estacions locals
- **Traduccions**: Actualitzada la descripció dels sensors locals en tots els idiomes

### Corregit
- **Ordre del flux d'opcions**: Les proves ara reflecteixen correctament l'ordre sensors → mapping type

## [1.2.14] - 2025-12-12

### Millorat
- **Validació de camps obligatoris**: Millorada la validació dels sensors de temperatura i humitat en les pantalles de creació i edició
- **Missatges d'error**: Els camps buits ara es posen vermells i mostren l'etiqueta "obligatori" correctament
- **Experiència d'usuari**: Interfície més robusta amb feedback visual adequat per camps requerits

### Afegit
- **Test de validació**: Afegit test exhaustiu per verificar la validació dels camps de sensors requerits

## [1.2.12] - 2025-12-11

### Millorat
- **Interfície d'usuari simplificada**: Eliminat el text redundant "(obligatori)", "(obligatorio)" i "(required)" dels labels dels camps requerits
- **Validació millorada**: Els camps requerits ara mostren missatges d'error de validació en comptes de text redundant als labels
- **Experiència d'usuari millorada**: Interfície més neta i professional sense text innecessari

### Afegit
- **Test de traduccions d'errors**: Afegit test per verificar que els missatges d'error de camps requerits existeixen en tots els idiomes

## [1.2.11] - 2025-12-11

### Millorat
- **Textos de la interfície d'usuari millorats**: Canviats els títols i etiquetes de les pantalles de configuració per ser més clars i consistents
- **Pantalla d'edició del mapping**: Títol canviat a "Configuració del mapeig de la condició climàtica" i etiquetes dels camps millorades
- **Pantalla de creació d'estacions**: Títol "Actualització de prediccions" canviat a "Configuració de prediccions" i eliminada la descripció redundant

### Afegit
- **Tests de traduccions**: Afegits tests exhaustius per verificar que totes les traduccions estiguin correctes en català, castellà i anglès

## [1.2.10] - 2025-12-11

### Millorat
- **Títols de pantalles d'opcions millorats**: Les pantalles d'edició d'estacions Meteocat mostren "Configuració Estació Meteocat [nom estació]" i les locals mostren "Configuració estació local [nom municipi]"
- **Text del camp mapping_type corregit**: Canviat a "Tipus de mapeig per la condició climàtica" per ser més descriptiu
- **Traduccions actualitzades**: Millores en els fitxers de traducció per a millor usabilitat

### Corregit
- **Model del binary sensor corregit**: Canviat "Predicció Municipal" a "Estació Local" per consistència
- **Flux d'opcions locals**: Afegit el mètode `async_step_init_local` per gestionar correctament les opcions d'estacions locals

## [1.2.9] - 2025-12-11

### Afegit
- **Documentació completa del mapping de condicions**: S'afegeix secció detallada al README sobre com configurar i editar el mapping personalitzat de condicions climàtiques
- **Guia d'edició de mapping existent**: Instruccions pas a pas per modificar el mapping d'estacions ja configurades
- **Documentació del comportament "unknown"**: Explicació de quan i per què es mostra "unknown" amb icona genèrica

### Millorat
- **Interfície d'opcions simplificada**: S'elimina text descriptiu redundant de la pantalla d'opcions per a millor usabilitat
- **Títol de pantalla d'opcions**: Canviat a "Configuració" per ser més genèric i clar
- **Flux d'edició optimitzat**: Quan s'edita un mapping personalitzat existent, el flux acaba directament sense tornar als sensors

### Corregit
- **Millores en les traduccions**: Actualitzacions i correccions en els fitxers de traduccions

## [1.2.8] - 2025-12-11

### Afegit
- **Edició de mapping de condicions**: Les estacions locals existents ara poden canviar entre mapping Meteocat i personalitzat directament des de les opcions, sense necessitat de recrear l'entitat
- **Millora de l'experiència d'usuari**: S'elimina el checkbox i s'afegeix un selector directe de tipus de mapping al formulari d'opcions
- **Tests complets**: S'afegeixen tests per verificar el canvi entre tipus de mapping

### Corregit
- **Correcció ortogràfica**: "targes" → "targetes" en les traduccions al català

## [1.2.7] - 2025-12-11

### Corregit
- **Millora del fallback de condició**: Quan no es pot mapar un valor de sensor local a una condició meteorològica vàlida, ara retorna `None` en lloc de "cloudy" per ser més precís

## [1.2.6] - 2025-12-11

### Corregit
- **Correcció d'icones monocromes**: S'arregla que les icones dels estats del temps locals amb mapatge personalitzat apareixien en blanc i negre en lloc de colors
- **Millora de l'atribució**: L'atribució de l'entitat weather local ara inclou el nom del municipi en lloc de text genèric
- **Correcció de sensors locals de condició**: Els sensors locals de condició ara apliquen correctament el mapping configurat (personalitzat o per defecte) als valors numèrics
- S'afegeix gestió correcta dels tipus de claus (integer vs string) per als mapatges de condicions personalitzats
- **Correcció del flow d'opcions**: Les estacions locals existents sense mapping configurat ara passen pels steps de configuració de mapping quan es reconfiguren

### Millorat
- Experiència visual millorada amb icones de colors correctes en mapatges personalitzats
- Informació d'atribució més específica i útil per als usuaris
- Suport complet per sensors locals de condició amb mapping automàtic

## [1.2.5] - 2025-12-11

### Corregit
- **Correcció crítica**: S'arregla error `KeyError: 'municipality_name'` a l'entitat weather local
- L'entitat weather local ara utilitza un nom per defecte quan no hi ha informació de municipi
- S'assegura que la informació de municipi i comarca es guarda sempre als entries del mode local
- S'afegeixen millores de robustesa al config flow per gestionar casos on les dades d'API són incompletes
- **Millora del mode local**: Ara té paritat completa amb el mode Estació Meteocat (sensors disponibles, entitat weather, etc.)
- S'afegeixen logs de debug per ajudar en el diagnòstic de problemes futurs

### Millorat
- Millora de l'experiència d'usuari en mode local amb totes les funcionalitats disponibles
- Config flow més robust per gestionar dades d'API variables

## [1.2.4] - 2025-12-11

### Corregit
- **Correcció crítica**: Millor gestió d'entrades existents sense clau API
- S'afegeixen missatges d'error clars per a entrades antigues que falten la clau API
- S'afegeixen tests de regressió per prevenir que el problema torni a ocórrer
- **Correcció crítica**: S'arregla que les estacions locals es creaven incorrectament com a mode Estació Meteocat
- S'assegura que el camp CONF_MODE s'inclou correctament a totes les entrades de configuració
- S'afegeixen tests de regressió per verificar que el mode es configura correctament

## [1.2.3] - 2025-12-11

### Corregit
- **Correcció crítica**: S'arregla error `KeyError: 'api_key'` que impedia completar la configuració
- S'assegura que l'api_key i api_base_url s'inclouen correctament a les dades d'entrada
- S'afegeixen tests regressius per prevenir que aquest error torni a ocórrer

## [1.2.2] - 2025-12-11

### Millorat
- Millora de l'exemple de mapping personalitzat amb totes les condicions climàtiques de Home Assistant
- Etiquetes de camps obligatoris més clares amb "(obligatori)" als formularis de configuració
- Unificació de la terminologia: canvi d'"Entitat" a "Sensor" per millor consistència
- Experiència d'usuari millorada amb exemples més complets i textos més clars

## [1.2.1] - 2025-12-11

### Millorat
- Millores en les traduccions i textos de la interfície de configuració
- Actualització dels textos de mapeig de condicions climàtiques per millor usabilitat
- Correcció d'icones de botons per utilitzar icones vàlides de Material Design

### Corregit
- Correcció d'errors en la configuració d'estacions Meteocat amb mapeig personalitzat
- Assegurar que les dades d'API es propaguen correctament en totes les configuracions
- Validació de traduccions corregida per complir amb els requisits de Home Assistant

## [1.2.0] - 2025-12-11

### Millorat
- Cobertura de tests significativament millorada (>90%) apropant-se al nivell Silver de Home Assistant
- Tests comprehensius afegits per weather.py, coordinator.py i config_flow.py
- Millores en el tractament d'errors i casos límit en les propietats del temps
- Tests de gestió d'errors d'API i casos de dades faltants

### Corregit
- Correcció de constructors de tests per utilitzar mocks adequats de Home Assistant
- Millores en la gestió de zones horàries en tests de planificació

---

### Afegit
- Millora de la gestió de l'URL de l'API: ara es garanteix que la URL de proves s'utilitza sempre si està configurada.
- Debug logging millorat per traçar totes les crides a l'API i la URL utilitzada.

### Millorat
- Camps requerits (condició, temperatura, humitat) marcats visualment a la UI de configuració.
- Traduccions revisades i errors de JSON corregits.

### Corregit
- Correcció de l'icona del botó "refresh measurements".
- Ordre correcte dels passos del config flow en mode local (mapping després de sensors).
- Cobertura de tests ampliada (302/302 passats).

---
## [1.1.9] - 2025-12-10

### Afegit
- Pantalla de mapping en el config flow per mode local: permet personalitzar la correspondència de condicions meteorològiques.
- Test que verifica que la pantalla de mapping es mostra i que la lògica backend la crida.

### Millorat
- Camps requerits (condició, temperatura, humitat) marcats visualment a la UI de configuració.
- Traduccions revisades i errors de JSON corregits.
- Versió sincronitzada entre manifest i git tag.

### Corregit
- Ordre correcte dels passos del config flow en mode local (mapping després de sensors).
- Cobertura de tests ampliada (302/302 passats).

---
## [1.1.6] - 2025-12-10

### Afegit
- Marcat visual dels camps requerits (condició, temperatura, humitat) a la UI de configuració del temps per plantilla.
- Afegit test de regressió per garantir la correcta serialització de l'ozó.

### Millorat
- Millora de la gestió de l'ozó: ara es mostra com a extra_state_attribute i es serialitza correctament.
- Traduccions i esquema de configuració revisats per compatibilitat amb Home Assistant.

---
## [1.1.5] - 2025-12-10

### Afegit
- Nova pantalla de configuració per a la personalització de la correspondència de condicions meteorològiques (condition mapping) durant el config flow.

### Canviat
- Conversió automàtica de la velocitat del vent a km/h a l'entitat Weather (abans en m/s).

### Corregit
- Millores de robustesa i cobertura de tests per a la lògica de sensors de les estacions locals i Meteocat, especialment per a la velocitat del vent i la configuració avançada.

---
## [1.0.8] - 2025-12-09

### Corregit
- Afegides claus de traducció faltants per als sensors d'actualització de predicció (`strings.json`).

### Millorat
- Millora significativa de la cobertura de tests (90%).
- Afegits tests per a `api.py`, `button.py`, `coordinator.py` i `sensor.py`.

## [1.0.7] - 2025-12-09

### Afegit
- Sensors separats per al seguiment d'actualitzacions de mesures i prediccions en mode estació
  - 3 sensors per a mesures (horàries): última actualització, pròxima actualització, hora configurada
  - 3 sensors per a predicció (programades): última actualització predicció, pròxima actualització predicció
- Millor visibilitat sobre quan s'actualitzen les dades de l'estació vs les prediccions

### Millorat
- Millora en l'estabilitat dels tests unitaris i de components.
- Correcció de rutes en els fitxers de traducció durant els tests.

## [1.0.6] - 2025-12-09

### Afegit
- Actualitzacions horàries per a les dades de les estacions (temperatura, humitat, etc.).
- Model d'actualització híbrid: prediccions segons horari programat, dades d'estació cada hora.

### Canviat
- En mode estació, les mesures s'actualitzen cada hora mentre que les prediccions segueixen l'horari configurat

## [1.0.5] - 2025-12-09

### Canviat
- Reestructuració del conjunt de tests en carpetes `unit` i `component` per millorar l'organització i l'execució en CI.
- Separació dels workflows de GitHub Actions per a tests unitaris i de components.

## [1.0.4] - 2025-12-08

### Corregit
- Corregit error de traducció en el flux d'opcions on la variable `{measurements_info}` no es proporcionava correctament en mode municipi.
- Corregit problema de visibilitat del camp "Tercera actualització" en el flux de configuració i opcions.

## [1.0.0] - 2025-11-29

Primera versió estable de la integració Meteocat Community Edition per a Home Assistant.

### Afegit

- **Mode Estació Meteocat**: Integració completa amb estacions meteorològiques Meteocat
  - Dades meteorològiques en temps real
  - Entitat Weather amb condicions actuals i prediccions
  - Suport per a múltiples estacions

- **Mode Municipi**: Mode de només prediccions sense estació
  - Sensor de predicció horària (72 hores)
  - Sensor de predicció diària (8 dies)

- **Gestió d'actualitzacions**:
  - Hores d'actualització configurables (per defecte: 06:00 i 14:00)
  - Botó d'actualització manual
  - Sensors de timestamp (última actualització, pròxima actualització)

- **Sistema d'esdeveniments**: Event `meteocat_community_edition_data_updated` en cada actualització
  - Conté mode, codis estació/municipi i timestamp

- **Sensors de quotes API**: Monitoratge en temps real de peticions disponibles
  - Plans suportats: Predicció, Referència, XDDE, XEMA
  - Mostra límit total, peticions utilitzades i data de reset

- **Retry logic amb exponential backoff**:
  - Automàtic en errors de xarxa
  - Màxim 3 retries amb delays creixents (1s, 2s, 4s)
  - Suport per a rate limiting (HTTP 429 amb Retry-After header)

- **Flux de re-autenticació**: Gestió automàtica de claus API expirades
  - ConfigEntryAuthFailed per a casos de credencials invàlides
  - Flux UI per a introduir nova clau sense eliminar la integració

- **Internacionalització**: Traduccions completes en:
  - Català (ca)
  - Castellà (es)
  - Anglès (en)

- **Suite de tests complet**: 200+ tests amb alta cobertura
  - Proves d'API, sensors, configuració, coordinació i retry logic
  - Proves de grupament de dispositius i triggers

- **CI/CD**:
  - GitHub Actions per a Python 3.11 i 3.12
  - pytest, flake8, HACS i Hassfest checks

- **Documentació complet**:
  - READMEs en 3 idiomes
  - Exemple d'automacions i Lovelace dashboard
  - Guies de qualitat i contribució

### Canviat

- Sensor binari d'estat: nom canviat a "Última actualització correcte" per a major claredat
- Entitat del sensor binari: ja no inclou el nom del dispositiu en el seu nom visual
- Sensor de Província: millora per a no crear-se si la dada no està disponible

### Seguretat

- Claus API emmascarades als logs
- Emmagatzematge segur de credencials via config entries de Home Assistant

---

## Plantilla per a futures versions

```
## [X.Y.Z] - YYYY-MM-DD

### Afegit
- Noves funcionalitats

### Canviat
- Canvis en funcionalitats existents

### Deprecat
- Funcionalitats que s'eliminaran aviat

### Eliminat
- Funcionalitats eliminades

### Corregit
- Correccions de bugs

### Seguretat
- Correccions de seguretat
```

