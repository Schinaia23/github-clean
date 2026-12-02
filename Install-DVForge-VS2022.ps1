#Requires -RunAsAdministrator
<#
Installs Visual Studio 2022 Build Tools for DVForge's pinned Windows build.
Run from an Administrator PowerShell:
  powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-DVForge-VS2022.ps1
Uses Microsoft's official VS 2022 bootstrapper. Adds C++ tools, CMake,
MSBuild and the Windows SDK in the separate VS 2022 installation directory.
The download and installed tools require several GB of disk space.
#>

$ErrorActionPreference = 'Stop'
$pythonCommand = Get-Command python -ErrorAction SilentlyContinue
$pythonPrefix = @()
if (-not $pythonCommand) {
    $pythonCommand = Get-Command py -ErrorAction SilentlyContinue
    $pythonPrefix = @('-3')
}
if (-not $pythonCommand) { throw 'Python 3 was not found. Open this script on the PC where DVForge runs.' }

Write-Host 'Installing VS 2022 C++ Build Tools for DVForge. This can take several minutes.'
$installCode = @'
import os, sys
root = os.path.abspath(sys.argv[1])
sys.path.insert(0, root)
from builder import toolchains, windows_toolchain
sys.stdout.reconfigure(errors='backslashreplace')
result = toolchains.install_many(['vs_buildtools'], root, print)
if result['errors']:
    raise SystemExit(1)
info = windows_toolchain.find_vs2022()
if not info:
    raise SystemExit('VS 2022 C++ tools were not detected after installation.')
print('Verified VS 2022:', info['root'])
print('Close and reopen run.bat, reload the DVForge page, and retry the Windows build.')
'@
& $pythonCommand.Source @pythonPrefix -X utf8 -u -c $installCode $PSScriptRoot
if ($LASTEXITCODE -ne 0) { throw "VS 2022 installation/verification failed (exit $LASTEXITCODE)." }
