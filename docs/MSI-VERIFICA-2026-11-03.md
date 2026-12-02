# MSI personalizzato: verifica del 3 novembre 2026

Prodotto `workspace/output/windows/1.4.9/x86_64/SpedDesk-1.4.9.msi`,
24.960.479 byte. Compilazione WiX/MSBuild x64 terminata senza errori.
Riutilizzato il client Windows già compilato e verificato che la configurazione
salvata corrispondesse al payload nella cartella Release.

Ispezionato il database MSI in sola lettura: prodotto SpedDesk,
versione 1.4.9.29894898, installazione per macchina (`ALLUSERS=1`), 102 file.
Estratti dal cabinet incorporato soltanto i file da verificare: `SpedDesk.exe`,
`librustdesk.dll` e `custom_.txt`. Gli hash corrispondono ai file della Release.
Questa operazione non esegue l'installazione né le azioni personalizzate MSI.

SHA256: `d21aab9483b1385322c33edc983bd2cdb4bb2ab6781f2f8ef91df59b2ae45a1b`.

## Limiti

Il pacchetto risulta `NotSigned`: SignTool non ha completato la firma nel
contesto di esecuzione utilizzato. Il servizio Windows Installer non è
accessibile da questo account per la verifica ICE di WiX. Soltanto il launcher
locale `workspace/build_msi.py` passa `SuppressValidation=true`; il percorso
normale dell'applicazione mantiene la validazione abilitata.
L'installazione, l'avvio del servizio, l'aggiornamento e la disinstallazione
devono essere provati su un PC di test.

## Correzione del confezionamento ripetuto

Il preparatore upstream inseriva nuovi contenuti fra i marcatori senza eliminare
quelli generati in precedenza. `builder/msi.py` svuota ora soltanto queste
sezioni prima della preparazione: evita duplicati di componenti, file e
variabili. Conserva il contenuto esterno ai marcatori. Superati 83 test Python,
compresi il caso ripetuto e i marcatori incompleti.

Per il ripristino dei pacchetti è stato usato un feed locale con otto pacchetti
ufficiali WiX 4.0.5 scaricati da api.nuget.org; la configurazione del feed è nel
workspace di build, senza modifiche alla configurazione NuGet del profilo utente.

## Revisione 2: identità dell'installazione e password monouso

Prodotto `SpedDesk-1.4.9-rev2.msi`, SHA256
`ff6ce1c9ddc300797dd34a5987f7acc9d3524ad13116e35def6ad36540dcd6eb`.

L'installazione precedente aveva eseguibile, registro e servizio SpedDesk,
ma il payload impostava l'identità interna SpedicatiRMM. RustDesk usa questa
identità per cercare installazione, servizio e file di configurazione.
Il nuovo campo `clientIdentity` permette di mantenere il marchio visualizzato
separato dall'identità interna, ora SpedDesk. Il percorso MSI rifiuta in futuro
identità diverse dal nome dell'eseguibile/servizio.

La nuova scelta esplicita `verificationMethod=use-both-passwords` prevale
sull'effetto precedente di `hidecm` e sulle righe manuali della stessa opzione.
Per questo profilo viene applicata anche come override, così le preferenze
esistenti non mantengono la modalità di sola password permanente. La password
permanente esistente viene mantenuta. La modalità di approvazione resta quella
del profilo. Non vengono riportati segreti in questo documento.

Le modifiche sono nel payload letto all'avvio: riutilizzati i binari già
compilati. Verificati database MSI, nome del servizio, chiave InstallLocation
e payload estratto dal cabinet: identità SpedDesk, entrambe le modalità di
password, presenza della password permanente. UpgradeCode invariato rispetto
al precedente MSI. Superati 86 test Python e il test JavaScript del log.

L'aggiornamento sul PC non è stato eseguito. Correggere l'identità cambia anche
il namespace delle preferenze RustDesk: l'ID può cambiare al primo avvio.
La validazione ICE e la firma hanno gli stessi limiti descritti sopra.
Riavviare DVForge per caricare il generatore aggiornato nelle build successive.
