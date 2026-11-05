# Commands and interpretation

Update 2026-11-05: real Docker/Linux build, offline model classification and
30-second WebSocket replay now pass. See [LINUX-ACCEPTANCE.md](LINUX-ACCEPTANCE.md)
for the exact image, measurements, reproduced failures/fixes and remaining scope.
Earlier "pending Linux" and "no phone" entries below are historical checkpoints.

Working directory for new code: `D:/AI_Projects/SoundGuard_CED/tmp/hearvis-mobile`.
Python shorthand below is original `D:/AI_Projects/SoundGuard_CED/.venv/Scripts/python.exe`.
No shared packages upgraded; websockets15.0.1 and build/lock tools live under ignored
`mobile/toolchain`. No private audio copied to worktree or sent to a cloud service.

1. Original baseline: `python -B -m pytest -q -p no:cacheprovider` at original root,
   HF_HUB_OFFLINE=1, TRANSFORMERS_OFFLINE=1. 287+7 subtests,4 warnings,113.20s.
2. Clean worktree first run: 286 passed/3 failed,7 subtests. All3 failures were missing
   ignored dataset fixtures (ESC50/metadata/golden); no runtime regression established.
3. Read-only fixture adapter:
   `python -B -m mobile.verify_desktop --fixture-root D:/AI_Projects/SoundGuard_CED -q -p no:cacheprovider --junitxml=mobile/evidence/desktop-after.xml`.
   Final recorded run302 passed/7 subtests/4 warnings/67.07s. Includes281 tracked
   baseline tests and21 new mobile tests; the6 untracked aggregate tests remain only
   in the original checkout. Source/expected outputs stay in the new worktree.
4. `python -B -m pytest tests/mobile -q -p no:cacheprovider` covers auth, format,
   reframe/gaps/epoch, SG CRC, ordering/TTL, context/CAS/floors, enrollment quality,
   atomic snapshot, stale/unknown/slow results, HELP dismiss, control overflow and
   worker error/restart. Doubles are explicit test fixtures, absent from live server.
5. `python -B -m mobile.smoke <public ESC50 dog WAV> --seconds 600 --warm-repeat --output mobile/evidence/realtime-10min.json`.
   PYTHONPATH=mobile/toolchain/python, HF offline, temporary random token/data.
   Real TCP WebSocket, Silero and CED. Google forced0. 600s audio + tail/close,
   then warm10s audio + tail. JSON metrics contain no transcript or recording.
6. `python -B -m mobile.optional_smoke --esc50 <original ESC50 directory> --output mobile/evidence/optional-public-smoke.json`.
   Explicit original optional Python/EfficientAT/HF paths, offline. First25s
   embedding timeout exposed incomplete preprocessing warm-up. Mobile preload now
   warms preprocessing using anonymous silence before ready, bounded90s; rerun
   succeeded. Real sound prototype and held-out/unknown probes, voice warm-up only.
7. `powershell -NoProfile -ExecutionPolicy Bypass -File mobile/build-android.ps1`: wrapper8.10.2, assembleDebug,
   testDebugUnitTest and lintDebug. 5 tests,0 failures; lint0 errors. Earlier errors
   fixed: test classloader, paired location permission, Kotlin daemon C: cache
   avoided using in-process compiler. Remaining warnings recorded in lint report.
8. `pio run -d <absolute firmware directory> -c <absolute firmware/platformio-mobile.ini> -e usb_restore -e esp32c3_ble`,
   PLATFORMIO_CORE_DIR=D:/PlatformIO. Both compile; no upload target was executed.
9. `uv pip compile mobile/deploy/requirements.in --python-version 3.12 --python-platform x86_64-unknown-linux-gnu --generate-hashes --index-strategy unsafe-best-match -o mobile/deploy/requirements.lock`.
   Reads official PyPI/PyTorch metadata. No Docker/WSL installed; no Linux runtime
   result is inferred from the resolver.
10. `python -B -m mobile.package_server`: explicit source allowlist tar, verify each
    archive entry, write hashes. Linux image-content inspection is still pending.
11. SDK34 `apksigner.bat verify --verbose mobile/artifacts/HearVis-debug.apk`:
    verifies successfully with APK Signature Scheme v2, one debug signer.
12. `powershell -NoProfile -ExecutionPolicy Bypass -File mobile/flash-c3.ps1 -Port COM12 -Image usb-existing`:
    dry-run only, four SHA-256 checks pass; COM12 is a placeholder, not an observed
    connected device. No `-Flash` invocation was executed. The process-scoped
    ExecutionPolicy argument is needed for the downloaded scripts on this machine.
13. Final handoff verification: 43 artifact/source SHA-256 checks match; BLE and
    USB-existing dry-runs pass. `pytest tests/mobile/test_faults.py -q -p no:cacheprovider`
    passes 8 tests in 0.89s after final public error-code changes. Original HEAD is
    still 8f0646d7e487abe89087be4b347f29233c72aa55 with no tracked modifications.

Code milestone commits on `feature/hearvis-mobile-vps`: `4332619` (server and
regression coverage), `f67f268` (Android and BLE/USB firmware builds). These record
local implementation milestones, not physical or Linux acceptance.

Hardware inquiry was answered by the user: neither Android nor ESP32-C3 is attached;
no VPS/domain yet. Original `app.py --list-devices` returned no inputs. Original
`human_study/run_study.py --preflight-only` created an ignored preflight log and
stopped at socket probe (WinError10013), before the following automatic microphone
recording/Google step. No participant data collected. It was not rerun with external
audio permissions; physical checklist in README supplies the next authorized steps.

Before first flash, `flash-c3.ps1` dry-run checks artifact hashes. USB-existing is
copied from the original on-disk Aug23 build, not a flash readback. All .bin/APK/tar
files are ignored Git artifacts with a tracked SHA-256 manifest. Original HEAD and
tracked worktree remain unchanged; original untracked research documents preserved.
