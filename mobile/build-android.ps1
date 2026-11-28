$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
$env:JAVA_HOME = Join-Path $PSScriptRoot 'toolchain/jdk/jdk-17.0.18+8'
$env:GRADLE_USER_HOME = Join-Path $PSScriptRoot 'toolchain/gradle-cache'
$env:ANDROID_HOME = Join-Path $PSScriptRoot 'toolchain/sdk'
$env:ANDROID_USER_HOME = Join-Path $PSScriptRoot 'toolchain/android-user'
$env:TEMP = Join-Path $PSScriptRoot 'toolchain'
Push-Location (Join-Path $PSScriptRoot 'android')
try { & .\gradlew.bat --no-daemon :app:assembleDebug :app:testDebugUnitTest :app:lintDebug; if ($LASTEXITCODE -ne 0) { throw 'Android validation failed' } }
finally { Pop-Location }
New-Item -ItemType Directory -Force (Join-Path $PSScriptRoot 'artifacts') | Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'android/app/build/outputs/apk/debug/app-debug.apk') -Destination (Join-Path $PSScriptRoot 'artifacts/HearVis-debug.apk')
Get-FileHash -Algorithm SHA256 (Join-Path $PSScriptRoot 'artifacts/HearVis-debug.apk')
