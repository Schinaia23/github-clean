# SpedDesk Client 1.5.1 WebRTC - revisione 10

10 novembre 2026. **MSI ed EXE creati e verificati staticamente. Collaudo su PC di test da eseguire.**

## Destinazione

Nuovo client Windows x86_64 basato sul tag stabile RustDesk `1.5.1`, commit
`23e5bb471a040d62f0a6ad52591fb30784265b73`, per l'ambiente SpedDesk aggiornato
a CortenDesk 1.23.0 e server hbbs/hbbr 1.5.1, documentato nel relativo handoff
del 10 novembre 2026.

La nuova build conserva il profilo presidiato della revisione 6: identità
interna SpedDesk, marchio SpedicatiRMM, italiano, server e chiave pubblica
del profilo corrente, API HTTPS sulla porta standard, consenso locale,
tray attiva e nessuna password permanente incorporata.

WebRTC è incluso nel codice 1.5.1. Il profilo aggiunge `enable-webrtc=Y`.
Il dispositivo controllato può rispondere alle richieste WebRTC del webclient.
Per le connessioni desktop anche il dispositivo dell'operatore deve avere un
client RustDesk 1.5+ con WebRTC abilitato. La variante Operatore 1.4.9 esistente
non viene aggiornata da questo lavoro. Quando il percorso diretto non riesce,
resta disponibile il normale relay; nessun nuovo TURN viene configurato.

## Isolamento e conservazione

- Sorgenti, dipendenze e cache nuovi: `workspace/webrtc-build/`.
- Profilo derivato: `workspace/webrtc-build/profile.json`; contiene materiale
  di configurazione privato e non è destinato alla distribuzione.
- Output verificato: `workspace/output/windows/1.5.1/x86_64/Client-WebRTC/`.
- Copia dei precedenti installer presidiati: percorso in
  `workspace/webrtc-build/backup-path.txt`.
- Manifesto SHA-256 dei 419 file preesistenti ricontrollati e invariati:
  `workspace/webrtc-build/preserved-sha256.json`.
- Profili principali, sorgenti 1.4.9 e varianti Server/Operatore conservati.

## Modifiche e superficie di regressione

- `src/common.rs`: caricamento della configurazione DVForge `custom_.txt` e
  API predefinita SpedDesk, come nel client precedente.
- `libs/hbb_common/src/config.rs`: server, chiave pubblica e identità SpedDesk.
- `src/platform/windows.rs`: visibilità interna della lettura della sessione.
- `src/server/connection.rs` e nuovo `attended_policy.rs`: guardia presidiata
  su ammissione, approvazione, sessioni attive e tunnel. Il percorso standard
  rimane disponibile quando l'opzione presidiata non è attiva.
- File Flutter, immagini, metadati e traduzioni: marchio, colori, collegamenti
  e preferenze già richiesti dal profilo. Le chiavi delle traduzioni e il
  template upstream sono conservati.
- Stampa: conservazione della personalizzazione della porta e dell'adattatore
  già presente nella revisione 6.
- MSI: lingua italiana, identità di aggiornamento SpedDesk e controllo
  dell'avvio del servizio già previsti dalla pipeline locale.
- Bridge: artefatto CI ufficiale `13677303973`, commit
  `5261f49f9f527a5f22e53e2715108fd0e6cdaad7`. Adattamento manuale del solo
  parametro aggiuntivo `login_method` di `session_add_sync` alla firma stabile
  1.5.1; nessuna rigenerazione tramite codegen.
- La vecchia patch `delayFix` è disattivata solo nel profilo nuovo: sulla
  1.5.1 modificherebbe anche la decisione del trasporto sicuro WebRTC.
  `src/client.rs` conserva quindi il contenuto originale del tag stabile.
- Le dipendenze native usano un checkout vcpkg isolato al commit richiesto
  dalla release, con build Release e runtime statico. Gli strumenti sono
  scaricati nell'area di lavoro e verificati con gli hash della pipeline.

## Pacchetti e verifiche concluse

- DLL RustDesk 1.5.1 compilata realmente, 41.948.672 byte, con WebRTC.
- Interfaccia Flutter e runner SpedDesk compilati e assemblati correttamente.
- 102 test Python del generatore e 3 test Rust della politica presidiata superati.
- Tutti i 102 file dell'MSI estratti e confrontati con la Release.
- Tutti i 102 file dell'EXE decompressi e confrontati con la stessa Release.
- Verificati italiano, identità SpedDesk, modalità presidiata, configurazione
  WebRTC, API HTTPS e assenza di password permanenti e materiale di firma nel payload.
- I 419 file preesistenti del manifesto, inclusi profili e pacchetti delle
  varianti precedenti, hanno conservato il loro SHA-256.
- I sei file del bridge originario coincidono con l'artefatto CI GitHub
  13768925907, verificato contro il digest SHA-256 pubblicato da GitHub;
  l'adattamento manuale mantiene 12 parametri nelle firme Rust, C e Dart.
- Entrambi gli installer risultano **NotSigned**, senza firma Authenticode.

| File | Byte | SHA-256 |
|---|---:|---|
| `SpedDesk-1.5.1-rev10-WebRTC-presidiato-IT.msi` | 26831688 | `2c5ae340af07672c6f0cb2adda46a13ba0ba6c16abac225b112f7c2083101960` |
| `SpedDesk-1.5.1-rev10-WebRTC-presidiato-IT-install.exe` | 26249216 | `134198004f7ccfb1cd040ec2222ee85c1d6a18f55b8824ebb1215c0d1f5dbe5f` |

Il rapporto completo è `VERIFICA-PACCHETTI-REV10.json` nella cartella dei
pacchetti. I controlli ICE di Windows Installer sono esclusi nel confezionamento
locale perché il contesto è limitato; database e cabinet sono stati ispezionati.
Questi controlli MSI sono distinti dalla negoziazione ICE di WebRTC.

## Collaudo operativo da eseguire

1. Su un PC/VM di test, annotare l'ID esistente e provare installazione o
   aggiornamento dalla rev6, controllando ID, servizio SpedDesk e tray.
2. Dal webclient CortenDesk collegarsi al PC assistito, verificare il consenso
   locale e controllare il trasporto nei dettagli della sessione. Il relay
   rimane un esito possibile quando la rete non consente WebRTC diretto.
3. Provare trasferimento file bidirezionale e chiusura della sessione al
   blocco o alla disconnessione Windows.

Installazione, aggiornamento, conservazione dell'ID, sessione WebRTC reale,
servizio e trasferimento file non sono stati collaudati dall'automazione.
Nessuna installazione sul PC dell'utente, distribuzione ai clienti o modifica
di server e firewall è stata eseguita.

## Fonti

- https://github.com/rustdesk/rustdesk/releases/tag/1.5.1
- https://github.com/marcpope/cortendesk/wiki/WebRTC-Connections
- Handoff locale `upgrade-1.23.0-20261110/HANDOFF.md` del progetto server.
