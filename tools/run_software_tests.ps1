[CmdletBinding()]
param(
    [string]$PythonExecutable
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
if (-not $PythonExecutable) {
    $localPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
    $PythonExecutable = if (Test-Path -LiteralPath $localPython) {
        $localPython
    } else {
        "python"
    }
}
$tests = @(
    "tests.test_emergency_system",
    "tests.test_audio_pipeline",
    "tests.test_benchmark_runner",
    "tests.test_benchmark_metrics",
    "tests.test_speech_recognizer"
)
Push-Location -LiteralPath $projectRoot
try {
    foreach ($test in $tests) {
        Write-Host "Running $test"
        & $PythonExecutable -m $test
        if ($LASTEXITCODE -ne 0) { throw "$test failed with exit code $LASTEXITCODE" }
    }
    Write-Host "All software tests passed. External model/network tests were not run."
} finally {
    Pop-Location
}
