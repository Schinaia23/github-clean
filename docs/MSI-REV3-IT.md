# SpedDesk MSI revisione 3: interfaccia italiana e verifica del servizio

File: `workspace/output/windows/1.4.9/x86_64/SpedDesk-1.4.9-rev3-IT.msi`.
SHA256: `ab487b403116410592075453e1dab38643023ee1b5b90c9470bda3e7b12b02de`.

La revisione 2 confermata funzionante dall'utente rimane disponibile con il
nome precedente ed è stata copiata anche in `backups/msi-working-rev2-*`.

## Modifiche

- Interfaccia MSI italiana (lingua 1040), inclusi testi personalizzati,
  pulsanti standard WiX e collegamenti. Il testo originale della licenza
  resta invariato.
- L'azione di creazione/avvio servizio restituisce un errore se, dopo i
  tentativi previsti e un controllo finale fino a 30 secondi, il servizio non
  risulta in esecuzione. MSI ora controlla l'esito dell'azione (`Return=check`).
  Una richiesta intenzionale di mantenere il servizio fermo continua a seguire
  le condizioni già previste dal pacchetto.
- Mantenuti nome interno SpedDesk, nome servizio, percorso di configurazione,
  UpgradeCode e contenuto del payload. Nessuna modifica a ID, password o
  configurazione del client è prevista da questa revisione.
- `IgnoreLanguage=yes` nel criterio MajorUpgrade consente di rilevare anche
  il precedente MSI inglese. Riferimento: [schema WiX MajorUpgrade](https://docs.firegiant.com/wix/schema/wxs/majorupgrade/).
- Conservata la pulizia limitata al broker generato nell'installazione; non
  aggiunte operazioni di cancellazione dei profili utente.

## Verifiche eseguite

Superati 87 test Python. Compilati realmente DLL delle azioni MSI e pacchetto
italiano con WiX 4.0.5. Ispezionati il database MSI e i file estratti dal
cabinet incorporato: client, DLL e payload corrispondono alla Release funzionante.
Verificati lingua 1040, pulsante Avanti, collegamenti, azione servizio senza
il flag che ignora i fallimenti e regola di aggiornamento senza filtro lingua.

Il pacchetto è ancora privo di firma digitale. La verifica ICE richiede un
servizio Windows Installer accessibile, non disponibile nel contesto di build;
rimane esclusa soltanto nel launcher locale di verifica. Non sono stati
eseguiti installazione, aggiornamento, rollback o prova visuale dell'interfaccia.
La conservazione dell'ID dopo un aggiornamento reale richiede la prova seguente.

## Prova su un PC di test

1. Annotare ID e stato in CortenDesk della revisione 2 funzionante.
2. Chiudere l'interfaccia SpedDesk e installare la revisione 3 sopra quella
   esistente, senza disinstallare preventivamente né eliminare cartelle dati.
3. Controllare `Get-Service SpedDesk`, riaprire il client, confrontare l'ID e
   verificare presenza e connessione in CortenDesk.
4. Verificare una connessione con password monouso e una con quella permanente.

L'arresto del servizio è necessario durante la sostituzione dei file e può
interrompere una sessione remota sul PC aggiornato. Non effettuare la prima
prova tramite l'unica connessione remota disponibile a quel PC.
