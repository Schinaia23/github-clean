# Compilazione macOS senza un Mac locale

Predisposti un workflow manuale `.github/workflows/macos-pkg.yml` e il launcher
`scripts/build_macos_pkg.py`. Non è stata avviata una compilazione nel cloud e
non è stato caricato alcun profilo o progetto su GitHub.

Il workflow richiede un repository privato. Usa un Mac GitHub per Apple Silicon
oppure Intel, compila il client con DVForge e crea un vero `.pkg` che installa
il bundle in `/Applications`. La configurazione proviene dal secret Actions
`DVFORGE_MACOS_CONFIG_JSON`. Il launcher elimina le opzioni di firma Windows e
macOS dal profilo prima di usarlo; non stampa i valori di configurazione.

La configurazione e l'installer contengono i dati necessari al client
personalizzato, inclusa l'eventuale password permanente. La loro elaborazione
nel cloud richiede la scelta esplicita dell'utente. Non caricare il workspace,
le cache, i certificati Windows o i backup nel repository.

Prima di impostare il secret, eseguire localmente:
`python scripts/build_macos_pkg.py --export-profile`.
Usare il solo `workspace/macos-private-profile.json` generato, che esclude
le opzioni e il materiale di firma. Non usare il profilo Windows originale.

Il pacchetto sarà privo di firma Developer ID Installer e non notarizzato.
Il workflow non acquista servizi Apple e non aggira Gatekeeper. I permessi
macOS per registrazione schermo e accessibilità richiedono configurazione sul
Mac destinatario: il PKG non li concede automaticamente.

I runner standard macOS sono disponibili in GitHub Actions. Le quote e gli
eventuali costi del repository privato vanno verificati prima dell'avvio:
[runner GitHub](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).

Il codice è stato verificato localmente con test della preparazione del profilo.
La compilazione macOS e l'installazione del PKG non sono ancora verificate.
