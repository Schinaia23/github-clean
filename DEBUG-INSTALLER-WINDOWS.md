# Verifica del percorso installer Windows - 2 novembre 2026

Obiettivo: creare il client RustDesk personalizzato con la configurazione gia salvata in DVForge e produrre il pacchetto MSI.

## Verificato sul PC

| Controllo | Risultato |
| --- | --- |
| Visual Studio 2022 | Installato e completo, versione 17.14.37827.9 |
| Compilatore effettivo vcpkg | VS 2022, MSVC 19.44.35229.0, toolset v143; confermato dai log di detect_compiler e dal CMakeCache di aom |
| C++, linker e Windows SDK | Compilato ed eseguito un programma di prova che include windows.h e iostream |
| Link simbolici | Creazione riuscita nel workspace |
| .NET SDK | 8.0.427 locale in .toolchains/dotnet, rilevato |
| NuGet CLI | Installato, origine nuget.org registrata |
| WiX SDK 4.0.5 | Ripristino reale riuscito in un progetto isolato, usando un feed locale con il pacchetto scaricato da NuGet via HTTPS |
| Flutter 3.24.5 | Selezione VS 2022 presente nel sorgente locale dello strumento, con backup del sorgente originale |
| Test automatici | 71 test Python superati; sintassi JavaScript controllata per app, wizard e build-view |
| Dipendenze native | La build attiva ha superato la selezione Visual Studio; aom e mfx-dispatch risultano installati nella cache del triplet |

## Esito del debug

L'errore che elenca soltanto Visual Studio 18/2026 appartiene a un tentativo precedente. Durante questa verifica il server ha restituito running=true e vcpkg stava proseguendo nella compilazione delle dipendenze native con VS 2022.

Il codice seleziona VS 2022 per l'ambiente C++, vcpkg, Flutter e MSBuild. Il progetto CustomActions dell'MSI richiede v143, coerente con questa selezione. I controlli preliminari includono SDK .NET, link simbolici e VS 2022.

La prova diretta di restore WiX tramite .NET non ha raggiunto nuget.org dalla sessione di diagnostica. L'indice e il pacchetto erano invece raggiungibili via Python/HTTPS. Il restore da feed locale e riuscito. Questo conferma la compatibilita dell'SDK WiX con .NET locale; non prova la connettivita NuGet del processo di build dell'utente. Non sono state modificate impostazioni di rete o certificati.

## Percorso operativo

1. Lasciare terminare la build attualmente attiva. La prima compilazione produce anche cache native riutilizzabili.
2. Usare Windows x86_64 MSI come output per l'installer richiesto. La configurazione del client resta quella salvata nell'interfaccia.
3. Verificare il risultato in workspace/output/windows/<versione>/x86_64/.
4. Se la build si arresta, partire dall'errore della sessione corrente e conservare le cache per il nuovo tentativo.

## Ancora da dimostrare

- Completamento della compilazione Rust/Flutter e del packaging MSI.
- Presenza e validita del pacchetto MSI finale.
- Installazione, connessione al server dell'utente e comportamento del client su una macchina di prova.

La verifica non e un'accettazione completa del prodotto. Nessun MSI finale e stato certificato da questa diagnostica. Configurazioni, chiavi e password non sono riportate in questo documento. I file di prova sono sotto workspace/diagnostics/windows/ e non modificano il progetto RustDesk in compilazione.
