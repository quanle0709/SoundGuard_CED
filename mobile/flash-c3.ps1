param(
    [Parameter(Mandatory=$true)][string]$Port,
    [ValidateSet('usb-existing','usb_restore','esp32c3_ble')][string]$Image='usb-existing',
    [switch]$Flash,
    [string]$Python='D:\AI_Projects\SoundGuard_CED\.venv\Scripts\python.exe',
    [string]$Esptool='D:\PlatformIO\packages\tool-esptoolpy\esptool.py'
)
$ErrorActionPreference='Stop'
if ($Port -notmatch '^COM[0-9]+$') { throw 'Use the verified ESP32-C3 COM port.' }
$folder=Join-Path $PSScriptRoot "artifacts/$Image"
$manifest=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'evidence/artifacts.json') -Raw | ConvertFrom-Json
foreach ($name in @('bootloader.bin','partitions.bin','boot_app0.bin','firmware.bin')) {
    $path=Join-Path $folder $name
    $entry=$manifest.files | Where-Object { $_.path -eq "mobile/artifacts/$Image/$name" }
    if (!$entry -or (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLower() -ne $entry.sha256) { throw "Missing or modified artifact: $name" }
}
$arguments=@('--chip','esp32c3','--port',$Port,'--baud','460800','--before','default_reset','--after','hard_reset','write_flash','--flash_mode','dio','--flash_freq','80m','--flash_size','4MB',
    '0x0',(Join-Path $folder 'bootloader.bin'),'0x8000',(Join-Path $folder 'partitions.bin'),'0xe000',(Join-Path $folder 'boot_app0.bin'),'0x10000',(Join-Path $folder 'firmware.bin'))
$mapping = if ($Image -eq 'esp32c3_ble') { 'SDA GPIO4 / SCL GPIO3 / 0x3C' } else { 'SDA GPIO4 / SCL GPIO5 / 0x3C (old USB wiring)' }
Write-Output "Image: $Image; OLED $mapping; all four SHA-256 checks passed."
if (!$Flash) { Write-Output 'DRY RUN: ESP32-C3 DevKitM, 4MB. Add -Flash only after confirming board and port.';Write-Output $arguments;return }
& $Python $Esptool @arguments
if ($LASTEXITCODE -ne 0) { throw 'Flash failed. Keep the USB fallback artifacts; retry ROM bootloader recovery.' }
