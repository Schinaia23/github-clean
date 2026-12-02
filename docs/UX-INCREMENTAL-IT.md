# Fluidità, lingua e ricompilazione

## Modifiche

- Configurazione: selettore della lingua del client generato, con modalità
  predefinita o bloccata. Il riepilogo prima della build riporta la lingua
  effettiva del payload. La lingua del pannello DVForge resta indipendente.
- I profili senza il nuovo campo mantengono le impostazioni avanzate esistenti.
  Una scelta esplicita prevale sulle righe `lang=` manuali. La modalità
  predefinita lascia precedenza alle preferenze già salvate sul dispositivo.
- Anteprima: attesa di 250 ms dopo l'ultima modifica, annullamento delle richieste
  precedenti e protezione contro risposte arrivate fuori ordine.
- Log: aggiunta delle sole righe nuove al DOM; massimo 2.000 righe visibili per
  filtro. Lo storico completo della sessione resta disponibile per la copia.
  La vista non scorre automaticamente quando si stanno leggendo righe precedenti.
- Build: le cache erano già conservate. Ora, prima del reset, si acquisiscono
  hash e date dei file tracciati; dopo la prima personalizzazione si ripristinano
  le date solo per contenuti e modalità identici. Questo evita invalidazioni
  dovute soltanto alla riscrittura dei sorgenti. Le modifiche reali continuano
  a essere rilevate dagli strumenti di compilazione. Non si saltano le build.

## Verifica

`python -m unittest discover -s tests`

`node tests/test_build_view.cjs`

`node --check web/app.js` (anche `web/build-view.js` e `web/wizard.js`)

I test coprono la precedenza della lingua, i file identici/modificati/rimossi,
10.000 righe di log, il riuso dei nodi, i filtri e il reset della sessione.
Non è stata eseguita una compilazione completa RustDesk né misurato il tempo
risparmiato. Il test browser esistente `tests/test_wizard.cjs` richiede
`playwright-core`, non disponibile nell'ambiente usato per queste verifiche.

## Validazione operativa successiva

Riavviare DVForge e ricaricare il browser. Scegliere Italiano, controllare il
riepilogo, compilare e provare il client su un profilo nuovo e uno già esistente.
Confrontare due compilazioni consecutive identiche e una con una modifica reale
al branding. I tempi dipendono anche da toolchain, collegamento e packaging.

## Correzioni per le build Windows successive (3 novembre 2026)

- `src/version.rs` viene conservato insieme alle cache. Se manca, è incompleto
  o contiene una versione diversa da quella del pacchetto in `Cargo.toml`,
  viene invalidata la sola esecuzione dello script `build.rs`: Cargo rigenera
  `VERSION` e `BUILD_DATE` con il generatore originale RustDesk.
- La patch del menu Flutter viene controllata prima dell'applicazione. Se è
  già presente, la build prosegue senza ristamparla come errore. Se è
  incompatibile con l'SDK, la compilazione si ferma con un messaggio esplicito.
- `tests/test_rebuild_recovery.py` verifica file generato mancante, cambio
  versione, conservazione durante `git clean`, prima applicazione della patch,
  seconda applicazione e SDK incompatibile.

### Esito della verifica reale successiva

Il 3 novembre 2026 una build Windows x86_64 completa di RustDesk 1.4.9 è
terminata con successo in 814 secondi. Questa prova aggiorna il precedente
limite di verifica riportato sopra. Prodotti l'EXE installabile personalizzato
e la cartella Release in `workspace/output/windows/1.4.9/x86_64/`.

Controllati il payload `custom_.txt` nella cartella Release e nel `data.bin`
usato per confezionare l'EXE: entrambi corrispondono alla configurazione salvata.
Controllata l'architettura PE x86_64 del file finale. La firma Authenticode
non è riuscita: il file finale risulta `NotSigned`. L'installer non è stato
eseguito o installato. Superati 81 test Python e il test JavaScript del log.

SHA256 dell'EXE prodotto:
`3df7dba1ce2f0f74550898c56fc8f161676cb0fc745cdbd398658fbdffd721d0`.
