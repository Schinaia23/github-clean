# SpedDesk EGO Android — preparazione del 16 novembre 2026

Ultimo avanzamento, 16 novembre ore 12:55: la patch Flutter è superata e tutte
le 18 dipendenze vcpkg Linux/ARM64 sono compilate. Cargo ha scaricato le
dipendenze e iniziato la compilazione Rust, fermandosi perché il build-host
Linux non aveva `libssl-dev` (`openssl-sys`, target x86_64-unknown-linux-gnu).
Il runner ora controlla gli header OpenSSL e installa il pacchetto mancante
soltanto se eseguito come root nel container. Il Dockerfile è aggiornato per
le future immagini; l'immagine esistente non deve essere ricostruita.
Il launcher ora riutilizza l'immagine salvo richiesta `-RebuildImage`.

Dal prossimo avvio il runner, in caso di errore, può rimanere nel container
per 30 minuti attendendo una correzione del runner o una variazione di
`retry-build.txt`, quindi riprende conservando le cache. Il meccanismo non
esegue comandi arbitrari: riavvia soltanto il runner EGO già autorizzato.
L'attuale processo era già in esecuzione prima di questa modifica: occorre
un ulteriore avvio del launcher una volta tornato il prompt PowerShell.
APK e collegamenti reali non ancora verificati.

Aggiornamento compilazione: l'utente ha avviato il launcher da PowerShell;
l'immagine `speddesk-ego-builder:rev1` è stata costruita e il container EGO ha
superato i controlli dei tool. Il primo tentativo si è fermato su `git apply`:
la patch Flutter esportata da Windows aveva CRLF. Il runner è stato corretto
per normalizzare patch/script a LF e ripristinare i bit eseguibili Linux.
Verificato che la patch normalizzata si applica alla sorgente ufficiale
Flutter 3.24.5 e supera il controllo inverso; suite Python ancora 104/104.
Il runner aggiornato è nella cartella montata del container. Occorre rilanciare
`scripts/Build-SpedDeskEGO.ps1` da PowerShell per riprendere il container fermo.
La sessione dell'agente non dispone dell'accesso diretto al motore Docker.
APK non ancora generato; i riferimenti sotto al blocco iniziale dei tool
descrivono la sessione Windows dell'agente, non il container ora preparato.

Obiettivo: assistenza presidiata del registratore Buffetti/Olivetti EGO dal PC
con SpedDesk Operatore e, se compatibile, dal browser CortenDesk esistente.

## Stato effettivo

Sorgenti Android separati, basati su RustDesk 1.5.1, e procedura di compilazione
preparati. Non è ancora disponibile un APK compilato o collaudato. Nessuna
installazione sulla cassa e nessuna modifica al server o alle versioni Windows.

Verifiche locali concluse: 104 test Python superati (inclusi due sul profilo
Android), payload incorporato coerente nei due ingressi nativi/Dart, manifest
Android leggibile e avvio al boot disabilitato, archivio sorgenti verificato,
626 file preesistenti con hash invariati. Rapporto locale:
`workspace/android-ego-build/source-verification.json`.

Blocco della compilazione in questa sessione: SDK/JDK/NDK Android non disponibili;
WSL restituisce Accesso negato e il motore Docker non è attivo. Immagine Docker,
compilazione APK e prove sul dispositivo non ancora eseguite.

Identità Android: `com.spedicati.speddesk.ego`; nome visibile SpedDesk EGO.
Connessioni in ingresso, consenso locale per ogni sessione, lingua italiana,
nessuna password permanente incorporata e nessun avvio al riavvio della cassa.
Controllo schermo/touch previsto; appunti, file, audio, terminale, tunnel e riavvio
remoto disabilitati nella prima versione. Il controllo usa i permessi Android
di cattura schermo e Accessibilità, da concedere localmente. Non usa root.
La patch presidiata Windows non viene riutilizzata su Android.

Il client contiene gli indirizzi server e la chiave pubblica configurati nel
progetto, senza account/token o materiale di firma desktop. Il pacchetto sorgenti
contiene questa configurazione: non pubblicarlo automaticamente.

## EGO da verificare

La brochure Buffetti febbraio 2026 indica RK3568 Cortex-A55, display operatore
8 pollici e display cliente 4,3 pollici. La tabella riporta Android 14 ma il testo
della stessa brochure Android 13: la versione reale e l'ABI del firmware vanno
verificate sul dispositivo. ARM64 è il primo target sulla base del processore;
un firmware Android a 32 bit richiederebbe una build diversa.

Fonte: https://soluzioniretail.buffetti.it/wp-content/uploads/2026/03/EGO-x-WENDY-Lite-Folder-A3-0226.pdf

Restano da verificare installazione APK esterni, accesso ad Accessibilità,
consenso alla cattura e comportamento del display operatore e della sua rotazione.
Il controllo del secondo display non è implementato né promesso. L'app Wendy e
il firmware fiscale non vengono modificati.

## Compilazione

Preparazione locale già eseguita con `python workspace/prepare_android_ego.py`.
Non rilanciarla sulla stessa cartella: rifiuta sovrascritture.
Conservazione verificabile con:

```powershell
python workspace/prepare_android_ego.py --verify-preserved
python scripts/build_android_ego.py --preflight
```

Il bundle `workspace/android-ego-build/SpedDesk-EGO-rev1-SORGENTI.zip` contiene
il solo albero sorgenti necessario, bridge già verificati, profilo Android,
questa guida e runner. Non contiene le cache e i profili Windows.

La pipeline Android upstream usa Ubuntu 24.04 x86_64, JDK 17, Flutter 3.24.5,
Rust 1.75.0, cargo-ndk 3.1.2, NDK r28c, SDK platform 36 e build-tools con apksigner.
Vcpkg deve essere un checkout dedicato al commit
`9e593bb18ea69cc5095e012465dcd675a822ed0d`, inizializzato con bootstrap.
Sono necessari clang/libclang, cmake, nasm, ninja, pkg-config, autotools e le
librerie host indicate nella sezione Android della pipeline upstream inclusa.
SDK e NDK possono usare rispettivamente `ANDROID_SDK_ROOT` e `ANDROID_NDK_HOME`;
vcpkg usa `VCPKG_ROOT`. Le licenze SDK devono essere accettate dal responsabile
dell'ambiente. Usare SDK Flutter e cache dedicati al progetto.

Estrarre il bundle in un percorso Linux scrivibile, impostare queste variabili
e inserire i tool in PATH. Dalla cartella estratta:

```sh
python3 build_android_ego.py --preflight
python3 build_android_ego.py
```

Il runner esegue la compilazione nativa e Flutter, controlla l'architettura e
il payload, verifica la firma Android con apksigner e salva l'APK in `output/`.
La prima build usa firma debug per test, non una chiave di distribuzione stabile.
Non distribuire a clienti prima del collaudo e della definizione di una chiave
Android conservata per gli aggiornamenti. La procedura di build non è stata
ancora eseguita completamente in un ambiente Linux funzionante.

## Alternativa Docker su Windows

Verifica del 16 novembre, dopo l'avvio di Docker Desktop da parte dell'utente:
la sessione dell'agente riceve `permission denied` sia da `docker_engine` sia da
`dockerDesktopLinuxEngine`; non è quindi possibile avviare qui la compilazione.
Il controllo UI ha restituito un timeout dell'autorizzazione, senza confermare
lo stato del motore. Non sono stati modificati permessi o impostazioni Docker.

È disponibile il launcher `scripts/Build-SpedDeskEGO.ps1`, da eseguire nel
PowerShell normale dell'utente. Controlla il motore Linux, costruisce l'immagine,
avvia/riprende il solo container EGO e salva `docker-image.log` e
`docker-container.log` in `workspace/android-ego-build/`. Conserva la chiave
Android di test nella sottocartella riservata `android-test-home/`, senza leggerla
nei log. Il launcher non è stato eseguito fino al termine dall'agente.

È preparato `scripts/android-ego/Dockerfile`, con dipendenze in un'immagine
dedicata. Non è stato costruito: il motore Docker locale non era attivo.
La costruzione richiede rete, diversi GB di spazio e accetta le licenze Android
SDK all'interno del container. Non monta profili Windows o il socket Docker.

Dalla radice del progetto, quando Docker Desktop usa container Linux:

```powershell
docker build --platform linux/amd64 -t speddesk-ego-builder:rev1 scripts/android-ego
$egoBuildPath = (Resolve-Path workspace/android-ego-build).Path
docker run --rm --platform linux/amd64 --mount "type=bind,source=$egoBuildPath,target=/work" speddesk-ego-builder:rev1
```

Viene montata soltanto la cartella EGO. Il runner rifiuta di sovrascrivere output
già esistenti. Conservare anche l'eventuale chiave debug generata se occorre
aggiornare un APK di test già installato; per distribuzione serve una chiave
Android stabile. Non considerare questa procedura collaudata prima della build.

Nel bundle è incluso anche `Dockerfile`: su una VM Linux, dalla cartella
estratta, usare `docker build --platform linux/amd64 -t speddesk-ego-builder:rev1 .`
e poi `docker run --rm --mount "type=bind,source=$PWD,target=/work" speddesk-ego-builder:rev1`.

## Collaudo sul dispositivo

1. Fuori dall'attività di vendita, verificare modello, Android, ABI e permessi
   disponibili senza modificare il firmware o le impostazioni fiscali.
2. Installare l'APK solo quando compilato/verificato; autorizzare Accessibilità,
   notifiche e cattura dello schermo operatore. Verificare arresto locale.
3. Da SpedDesk Operatore collegarsi all'ID e verificare richiesta di consenso,
   rifiuto locale e accettazione, video, touch, tastiera e rotazione.
4. Controllare la registrazione del dispositivo nel portale e assegnarlo alla
   rubrica aziendale prevista senza cambiare policy globali.
5. Provare separatamente il browser CortenDesk: consenso, codec, input e
   trasporto effettivo. Abilitare WebRTC nel build non dimostra una sessione reale.
6. Verificare che non siano accessibili file, terminale o accesso automatico e
   che riavvio/chiusura non permettano nuove sessioni senza consenso.

Riferimenti: https://rustdesk.com/docs/en/client/android/
e https://github.com/marcpope/cortendesk/wiki/Web-Client
