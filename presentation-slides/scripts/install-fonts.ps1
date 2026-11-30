# Install Montserrat and Caveat Brush for the current user. No administrator account.
# Quit and reopen FreeShow, then import the show again.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$FontDir = Join-Path $Root "fonts"
$Dry = $args -contains "--dry-run"
if (-not (Test-Path $FontDir)) {
    Write-Error "No fonts directory at $FontDir"
}
$Dest = Join-Path $env:LOCALAPPDATA "Microsoft\Windows\Fonts"
if ($Dry) {
    Write-Output "Would copy $FontDir\*.ttf to $Dest"
    exit 0
}
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
$RegPath = "HKCU:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"
if (-not (Test-Path $RegPath)) {
    New-Item -Path $RegPath -Force | Out-Null
}
$Names = @{
    "Montserrat-Thin.ttf" = "Montserrat Thin (TrueType)"
    "Montserrat-Light.ttf" = "Montserrat Light (TrueType)"
    "Montserrat-Regular.ttf" = "Montserrat Regular (TrueType)"
    "Montserrat-SemiBold.ttf" = "Montserrat SemiBold (TrueType)"
    "Montserrat-Bold.ttf" = "Montserrat Bold (TrueType)"
    "Montserrat-ExtraBold.ttf" = "Montserrat ExtraBold (TrueType)"
    "Montserrat-Black.ttf" = "Montserrat Black (TrueType)"
    "CaveatBrush-Regular.ttf" = "Caveat Brush (TrueType)"
}
Get-ChildItem -Path $FontDir -Filter *.ttf | ForEach-Object {
    $target = Join-Path $Dest $_.Name
    Copy-Item -Force $_.FullName $target
    $label = $Names[$_.Name]
    if (-not $label) { $label = "$($_.BaseName) (TrueType)" }
    New-ItemProperty -Path $RegPath -Name $label -Value $target -PropertyType String -Force | Out-Null
}
Write-Output "Installed fonts in $Dest"
Write-Output "Quit and reopen FreeShow, then import the show again."
