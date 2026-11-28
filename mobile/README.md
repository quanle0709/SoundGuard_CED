# Mobile prototype: setup and verified limits

Android captures audio; the Python server runs recognition and priority rules; Google supplies online Vietnamese transcription; Android relays messages over BLE to the glasses. The original USB desktop path remains available.

The school report describes a DigitalOcean deployment. The reviewed local evidence establishes a laptop-backed session and a separate Docker/Linux smoke test; it does not establish a complete VPS/WSS/4G deployment with the laptop off. Read the [current evidence review](../docs/MENTOR_REVIEW.md) before quoting results. Older files in `evidence/` are snapshots of specific builds, not current binary manifests.

## Server

Install the Python runtime dependencies from the repository root. Model files are separate and must be obtained under their own terms. The [deployment dependency lock](deploy/requirements.lock), [container configuration](deploy/compose.yaml), [protocol contract](CONTRACT.md) and [model sources](SOURCES.md) provide technical details.

For a local Windows session, configure a private token without placing it in source files:

```powershell
$env:HEARVIS_TOKEN = Read-Host 'Private demo token (at least 24 characters)'
$env:HEARVIS_ALLOW_GOOGLE = '0'
powershell -NoProfile -ExecutionPolicy Bypass -File mobile/run-local.ps1
```

Google transcription is disabled unless `HEARVIS_ALLOW_GOOGLE=1`. Enabling it sends speech audio to an external service. `recognize_google` is not evidence of a purchased production SLA. DTLN is optional and requires its own local model configuration.

## Android

Use JDK 17, Android SDK 35 and the checked-in Gradle wrapper. Set `JAVA_HOME` and `ANDROID_HOME` for your installation, then run from `mobile/android`:

```powershell
.\gradlew.bat :app:assembleDebug :app:testDebugUnitTest :app:lintDebug
```

The APK is generated at `app/build/outputs/apk/debug/app-debug.apk`. The convenience `mobile/build-android.ps1` assumes the original developer's ignored `mobile/toolchain/` layout; it is not a universal installer.

Install the APK on an authorized Android device. For a USB-backed local test, use `adb reverse tcp:8766 tcp:8766` and enter `ws://127.0.0.1:8766` as the app endpoint (without `/live`). Use WSS for Internet deployment; cleartext is debug-only. Enter the same private token, check server readiness, connect the glasses and start capture after granting microphone permission. Backgrounding or locking the phone currently stops capture; reconnection requires user action.

## Glasses

The current BLE build uses ESP32-C3, a 64 × 32 OLED at I2C address `0x3C`, SDA GPIO4 and SCL GPIO3. The `usb_restore` configuration retains SCL GPIO5; check wiring before switching builds. Current pairing code displays four digits (Android may pad with leading zeros), replacing the earlier six-digit display. BLE owns the display while connected.

Build with PlatformIO from `firmware/`:

```powershell
pio run -c platformio-mobile.ini -e esp32c3_ble -e usb_restore
```

Build success is not physical verification. Inspect the board, wiring, port and generated hashes before using `mobile/flash-c3.ps1`; that script defaults to a dry run and needs matching local artifacts. No firmware was flashed during this repository update. The preserved `evidence/artifacts.json` describes an older build and must not be used as the hash manifest of a new build.

The protocol distinguishes `R:id` (display function completed) from `A:id` (accepted but deferred). Neither is an optical measurement of when pixels became readable. Debug transport logs can contain encoded caption bytes; keep logs private.

## Validation

```powershell
python -m pytest tests/mobile tests/test_hud_benchmark_transport_contract.py -q
```

These checks use fixtures and mocks for external services. They do not certify microphone quality, live Google accuracy, real BLE recovery, VPS availability, physical display, battery life or thermal comfort. The [mentor review](../docs/MENTOR_REVIEW.md) distinguishes newly run checks from historical observations.
