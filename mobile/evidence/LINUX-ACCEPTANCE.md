# Docker/Linux local acceptance — 2026-11-05

**Passed** on this laptop at approximately 20:28 UTC+7. This is a real Linux
container and TCP WebSocket replay, not an ASGI test double or a VPS benchmark.
Raw measurements: [linux-smoke.json](linux-smoke.json).

## Environment and result

- Microsoft WSL 3.0.3, Ubuntu 24.04.5 LTS, WSL2, Docker Engine 29.9.3, linux/amd64.
- Ubuntu VHD/Docker data: `mobile/toolchain/wsl-ubuntu` on D:. WSL runtime is on C:.
  `.wslconfig` limits WSL to 4 GB RAM, 2 CPUs, 1 GB swap on D:.
- Container: 2 CPU / 3 GB, user 10001, read-only root and model cache, temporary
  writable `/tmp`, dropped capabilities. Test endpoint localhost:18766; Windows
  Samsung backend remains listening at localhost:8766 (PID 23896 at final check).
- Cold model readiness: **11.25 s**; Docker health subsequently healthy, no OOM.
- Public ESC-50 dog fixture `1-30226-A-0.wav`, repeated for **30 s + 4 s tail**.
  Linux client normalizes to PCM16 mono 16 kHz before real-time WebSocket replay.
- **6 nonempty environmental_sound events**, **0 dropped audio frames**,
  **0 dropped CED windows**. SG framing/CRC is checked by the replay client.
- CED server-arrival-frame-end → event: N=6, P50 **64.74 ms**, P95 **956.15 ms**,
  max **1244.04 ms**. Includes startup effects; the 5-second inference window and
  voting remain additional latency. This is not acoustic → display latency.
- Model-process peak RSS **600,174,592 bytes (~572 MiB)**, CPU **12.41% of one core**;
  maximum queue lag **98.68 ms**. These are not whole-host or VPS sizing guarantees.

Image: `sha256:4760f5471fe78a5f2878f8de53d880ca566d6e92c36fca78ce0351e4081ac127`.
The smoke container was removed; image/model caches remain. Ubuntu was stopped
after testing to return RAM to Windows; starting WSL again preserves all data.

## Reproduced failures and fixes

1. First image built, but readiness timed out. CED's frozen configuration loads
   an AudioSet CSV from a second repository, absent from the offline cache.
   Provisioning now downloads only that CSV at revision
   `e3eaf4c49769f034942da9062d0fee436657560b`, verifies SHA-256, pins its offline
   `main` alias, and checks all 527 labels while cache is writable. It also
   initializes Transformers' cache version marker before mounting read-only.
2. Next run reached readiness but returned no CED labels. Direct classification
   reproduced `AttributeError: 'NoneType' object has no attribute 'sampling_rate'`.
   Transformers 4.48.3 did not infer CED's custom feature extractor. The loader
   now explicitly selects the extractor from the same frozen CED revision, and
   requests the five predictions already retained by the public result.
   No model weights, thresholds, voting, or audio preprocessing config changed.
3. Caddy 2.10.2 rejected inline directive blocks. Multiline blocks now pass actual
   `caddy validate`; `docker compose config --no-env-resolution --quiet` also passes.
   Domain certificates and external WSS routing have not been tested.

An additional container with **`--network none`** classified the original public
WAV successfully using the read-only model cache: Animal 0.6955667, Dog 0.6900399,
Domestic animals/pets 0.6624102, Bark 0.6295176, Bow-wow 0.6040892. These raw labels
are not the same measurement as HUD policy events from the streaming replay.

## Reproducibility and boundaries

- Run command: `python3 -B -m mobile.docker_smoke <public-WAV> --models <cache> --seconds 30`;
  add `--provision` on a fresh cache. Full command is in the mobile README.
- [linux-tested-context.json](linux-tested-context.json) records the exact archive
  used for the successful image; retained locally as
  `mobile/artifacts/server-context-linux-tested.tar.gz`.
- [linux-image-files.json](linux-image-files.json) contains SHA-256 for every file
  under `/app` extracted from that exact image, including its requirements lock.
  [linux-model-manifest.json](linux-model-manifest.json) records public model assets.
- The final source archive may have a different hash because README/package
  metadata changed after testing. Its runtime files are compared byte-for-byte
  against the successful image; see `linux-handoff-check.json`.
- Windows real-model before/after comparison is recorded in
  `windows-ced-compat.json`; full regression output in `desktop-linux-compat.xml`.
  All five raw labels/scores match exactly on the public dog WAV (maximum score
  difference 0). Regression: **307 tests + 7 subtests passed**, 4 existing
  deprecation warnings, 71.23 s; includes the observed dog/horn/quiet CED cases.
- Google STT was disabled during Linux tests. Vietnamese STT on Samsung A31 was
  previously confirmed by the user against the Windows backend. No personal
  recording, token, enrollment data, or Windows cache was copied into the image.
- VPS/domain/WSS/4G, Linux Google STT, optional DTLN/familiar workers, and physical
  BLE/OLED acceptance remain separate tests. The local backend milestone is now
  complete; the next deployment step can use a VPS/domain supplied by the user.
