#requires -RunAsAdministrator
[CmdletBinding()]
param([switch]$Attiva, [switch]$ApriClient)
$ErrorActionPreference = 'Stop'
$service = Get-ItemProperty -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Services\SpedDesk'
$image = [Environment]::ExpandEnvironmentVariables($service.ImagePath)
if ($image -match '^"([^"]+\.exe)"') { $clientExe = $Matches[1] }
elseif ($image -match '^(.+?\.exe)(?:\s|$)') { $clientExe = $Matches[1] }
else { throw 'Percorso del servizio SpedDesk non riconosciuto.' }
if ((Split-Path $clientExe -Leaf) -ne 'SpedDesk.exe' -or -not (Test-Path -LiteralPath $clientExe)) {
    throw 'Eseguibile SpedDesk installato non trovato.'
}
if ($ApriClient) {
    Start-Process -FilePath $clientExe
    Write-Host 'Nel client: Impostazioni > Sicurezza. Impostare una NUOVA password casuale di almeno 20 caratteri, salvarla nel password manager e attivare 2FA con Authenticator.'
    Write-Host 'Poi eseguire questo script con -Attiva. Non usare la vecchia password delle revisioni ritirate.'
    return
}
$start = New-Object System.Diagnostics.ProcessStartInfo
$start.FileName = $clientExe
$start.UseShellExecute = $false
$start.CreateNoWindow = $true
$start.RedirectStandardOutput = $true
$start.RedirectStandardError = $true
$start.RedirectStandardInput = [bool]$Attiva
$start.Arguments = if ($Attiva) { '--speddesk-server-enroll' } else { '--speddesk-server-status' }
$otp = $null
$bstr = [IntPtr]::Zero
try {
    if ($Attiva) {
        $confirmation = Read-Host 'Confermi una password unica per QUESTO server, salvata nel password manager, e 2FA configurata? Scrivi SI'
        if ($confirmation -cne 'SI') { throw 'Attivazione annullata.' }
        $otp = Read-Host 'Codice corrente Authenticator (input nascosto)' -AsSecureString
    }
    $process = New-Object System.Diagnostics.Process
    $process.StartInfo = $start
    [void]$process.Start()
    if ($Attiva) {
        $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($otp)
        $process.StandardInput.WriteLine([Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr))
        $process.StandardInput.Close()
    }
    $output = $process.StandardOutput.ReadToEnd()
    $errors = $process.StandardError.ReadToEnd()
    $process.WaitForExit()
    if ($process.ExitCode -ne 0) { throw 'Il servizio non ha confermato la configurazione. Controllare nuova password, MFA, codice corrente e servizio.' }
    $jsonLine = @($output -split "`r?`n" | Where-Object { $_.Trim().StartsWith('{') }) | Select-Object -Last 1
    if (-not $jsonLine) { throw 'Risposta di stato del servizio non valida.' }
    $status = $jsonLine | ConvertFrom-Json
    $status | Format-List
    if (-not $status.server_profile) { throw 'Il client installato non usa il profilo Server.' }
    if (-not $status.accepting_connections) {
        Write-Host 'Accesso remoto BLOCCATO: completare la configurazione locale e -Attiva.'
        exit 2
    }
    Write-Host 'Configurazione confermata dal servizio. Verificare una connessione reale con password e MFA, anche dopo riavvio.'
} finally {
    if ($bstr -ne [IntPtr]::Zero) { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
    if ($otp) { $otp.Dispose() }
}
