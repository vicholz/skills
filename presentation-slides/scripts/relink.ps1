# Point a FreeShow show at background files on this computer.
$ErrorActionPreference = "Stop"
$Render = Join-Path $PSScriptRoot "render.ps1"
& $Render relink @args
exit $LASTEXITCODE
