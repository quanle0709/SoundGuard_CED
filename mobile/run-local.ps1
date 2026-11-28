param([string]$Python = 'D:\AI_Projects\SoundGuard_CED\.venv\Scripts\python.exe')
$ErrorActionPreference = 'Stop'
if ($env:HEARVIS_TOKEN.Length -lt 24) { throw 'Set HEARVIS_TOKEN to a private random token of at least 24 characters first.' }
$env:PYTHONPATH = Join-Path $PSScriptRoot 'toolchain/python'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:HEARVIS_DATA = Join-Path $PSScriptRoot 'local-data'
$env:TEMP = Join-Path $PSScriptRoot 'toolchain'
Push-Location (Split-Path -Parent $PSScriptRoot)
try { & $Python -B -m mobile.server }
finally { Pop-Location }
