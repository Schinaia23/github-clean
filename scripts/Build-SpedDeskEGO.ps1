[CmdletBinding()]
param([switch]$RebuildImage)

$ErrorActionPreference = 'Stop'
$egoProject = Split-Path -Parent $PSScriptRoot
$egoWork = Join-Path $egoProject 'workspace\android-ego-build'
$egoDockerfile = Join-Path $PSScriptRoot 'android-ego'
$egoContainerName = 'speddesk-ego-rev1-build'

if (-not (Test-Path -LiteralPath (Join-Path $egoWork 'prepared.json'))) {
    throw 'Sorgenti EGO non preparati.'
}
if (Test-Path -LiteralPath (Join-Path $egoWork 'output')) {
    throw 'Output EGO gia presente: conservarlo prima di una nuova compilazione.'
}
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw 'Docker non trovato nel PATH.'
}
$egoEngine = & docker info --format '{{.OSType}}'
if ($LASTEXITCODE -ne 0 -or ($egoEngine | Out-String).Trim() -ne 'linux') {
    throw 'Docker non accessibile o motore Linux non pronto in questa sessione PowerShell.'
}

function Invoke-EgoDocker {
    param([string[]]$DockerArguments, [string]$LogName)
    $egoLog = Join-Path $egoWork $LogName
    $egoPreviousPreference = $ErrorActionPreference
    try {
        # Docker writes normal build progress to stderr, including in Windows PS 5.
        $ErrorActionPreference = 'Continue'
        & docker @DockerArguments 2>&1 | ForEach-Object { $_.ToString() } |
            Tee-Object -FilePath $egoLog -Append
        $egoExitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $egoPreviousPreference
    }
    if ($egoExitCode -ne 0) {
        throw "Docker terminato con codice $egoExitCode. Log: $egoLog"
    }
}

Write-Host 'Preparazione ambiente Android dedicato. La prima build richiede diversi GB e accetta le licenze SDK Android nel container.'
$egoImage = & docker image ls --quiet 'speddesk-ego-builder:rev1'
if ($LASTEXITCODE -ne 0) { throw 'Impossibile verificare l immagine EGO.' }
if ($RebuildImage -or -not $egoImage) {
    Invoke-EgoDocker -DockerArguments @('build', '--platform', 'linux/amd64', '--progress', 'plain',
        '-t', 'speddesk-ego-builder:rev1', $egoDockerfile) -LogName 'docker-image.log'
}
else {
    Write-Host 'Riutilizzo immagine Android esistente.'
}

# Keep this test signing key across container recreation, within the EGO folder.
$egoAndroidHome = Join-Path $egoWork 'android-test-home'
New-Item -ItemType Directory -Force -Path $egoAndroidHome | Out-Null
$egoExisting = & docker ps --all --filter "name=^/$egoContainerName`$" --format '{{.Names}}'
if ($LASTEXITCODE -ne 0) { throw 'Impossibile verificare il container EGO.' }
if ($egoExisting -contains $egoContainerName) {
    $egoRunning = & docker inspect --format '{{.State.Running}}' $egoContainerName
    if ($LASTEXITCODE -ne 0) { throw 'Impossibile leggere lo stato del container EGO.' }
    if (($egoRunning | Out-String).Trim() -eq 'true') {
        throw 'La compilazione EGO e gia in corso. Attendere e consultare docker-container.log.'
    }
    Write-Host 'Ripresa container EGO esistente, con cache conservata.'
    Invoke-EgoDocker -DockerArguments @('start', '--attach', $egoContainerName) -LogName 'docker-container.log'
}
else {
    Invoke-EgoDocker -DockerArguments @('run', '--name', $egoContainerName, '--platform', 'linux/amd64',
        '--mount', "type=bind,source=$egoWork,target=/work",
        '--mount', "type=bind,source=$egoAndroidHome,target=/root/.android",
        'speddesk-ego-builder:rev1') -LogName 'docker-container.log'
}
$egoApk = Join-Path $egoWork 'output\SpedDeskEGO-1.5.1-rev1-arm64-TEST.apk'
if (-not (Test-Path -LiteralPath $egoApk)) {
    throw 'Container terminato senza APK verificato. Consultare docker-container.log.'
}
Write-Host "APK di test creato: $egoApk"
Write-Host 'Nessuna installazione sulla cassa eseguita. Restano da collaudare EGO, Operatore e browser.'
