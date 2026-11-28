# Baseline before mobile implementation

Base: 8f0646d7e487abe89087be4b347f29233c72aa55, original branch
feature/hearvis-personalized-recognition. Separate worktree branch:
feature/hearvis-mobile-vps, D:/AI_Projects/SoundGuard_CED/tmp/hearvis-mobile.
No uncommitted runtime source copied. Original untracked research/audit files preserved.

Original interpreter: D:/AI_Projects/SoundGuard_CED/.venv/Scripts/python.exe.
Command: `python -B -m pytest -q -p no:cacheprovider`, with
PYTHONDONTWRITEBYTECODE=1, HF_HUB_OFFLINE=1, TRANSFORMERS_OFFLINE=1.
Result: 287 passed, 7 subtests passed, 4 warnings, 113.20 seconds.
Six extra aggregate-report tests are local/untracked in original and are not
part of the clean source worktree. No private study artifacts are copied.

Initial USB source build passed with existing D:/PlatformIO toolchain:
espressif32 7.0.1, Arduino 2.0.17, RISC-V GCC 8.4, esptool 4.11.
Caret dependencies resolved GFX 1.13.0 (historical/current source workspace used
1.12.6); SSD1306 2.5.17, U8g2 1.8.0, BusIO 1.17.4. This initial binary is a
rebuild, not a readback of the connected board. See artifact manifest; a pinned
historical-GFX rebuild follows. No upload or flash performed.

DTLN weights exist in original external/DTLN-master/pretrained_model.
CED frozen snapshot is cached; baseline tests exercised real CED and DTLN.
Optional worker environments exist. No production enrollment prototype exists.
No environment directory or personal audio copied into the mobile tree.

Device visibility from prior/current audit: no sounddevice input enumerated;
only Windows Bluetooth COM ports, not the historical ESP32-C3 COM9.
Physical preflight remains pending. References: c2c0a4f / b597b7d; do not reset
the original checkout to these references.
