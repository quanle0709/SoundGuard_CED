# Technical sources, versions and redistribution boundary

Checked 2026-11-05. No upstream repository was copied wholesale into this patch.
Implementation uses the existing HearVis pipeline and SG codec; the following
sources informed the adapters and are linked for reproducibility.

| Source | Version / application |
|---|---|
| [Android AudioRecord](https://developer.android.com/reference/android/media/AudioRecord) | PCM16 mono16k, state/sampleRate checks, partial reads, explicit stop/release |
| [Android Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions) | API31+ SCAN/CONNECT; legacy location capped at30; foreground-only microphone |
| [OkHttp WebSocket source](https://raw.githubusercontent.com/square/okhttp/parent-4.12.0/okhttp/src/main/kotlin/okhttp3/WebSocket.kt) | parent-4.12.0, queueSize/send/cancel; MockWebServer4.12.0 used in unit test; Apache2.0 |
| [Nordic BLE library](https://github.com/NordicSemiconductor/Android-BLE-Library) | Reviewed request serialization/splitting pattern. Not a bundled dependency; local GATT queue is implemented and tested at the byte-contract boundary |
| [NimBLE-Arduino1.4.3](https://github.com/h2zero/NimBLE-Arduino/tree/1.4.3) | Installed pinned headers checked for callbacks/NimBLEAttValue/bond API; built with Arduino ESP32 core2.0.17 |
| [ESP32-C3 BLE overview](https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/api-guides/ble/overview.html) | BLE peripheral/central roles; no Classic Bluetooth dependency |
| [FastAPI WebSockets](https://fastapi.tiangolo.com/advanced/websockets/) | ASGI lifetime/disconnect reference; implementation directly uses existing Starlette0.52.1/Uvicorn0.40.0 |
| [websockets15 buffers](https://websockets.readthedocs.io/en/15.0/topics/memory.html) | websockets15.0.1, explicit max_size/max_queue, compression disabled; application audio queue independently bounded |
| [Caddy reverse_proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy) | Caddy2.10.2 image config, upgrade forwarding and stream lifetime; Linux execution still pending |
| [SpeechRecognition](https://github.com/Uberi/speech_recognition) | Reuses recognize_google vi-VN; Windows reference3.17.0, Linux candidate3.14.3; operation_timeout8s and backoff3s, explicit cloud opt-in |

## Model code and weights are separate

* [CED-Tiny model card](https://huggingface.co/mispeech/ced-tiny): Apache2.0 declared
  by the publisher; freeze revision `ace276d29dd0bb3f3517b0fa8cf300738c409019`.
  Provision script downloads that revision, inventories SHA-256 for files, and
  verifies before read-only mount. `trust_remote_code` is inherited from baseline,
  restricted to the pinned snapshot and offline live startup.
* [Silero v6.2.1 license](https://raw.githubusercontent.com/snakers4/silero-vad/v6.2.1/LICENSE):
  MIT; weights are shipped with pinned silero-vad wheel. Provision manifest records
  wheel asset checksums. Live uses the same Silero512 samples/16k API.
* [DTLN license](https://raw.githubusercontent.com/breizhn/DTLN/master/LICENSE): MIT
  repository license. The two local pretrained TFLite asset SHA-256 values are
  recorded in `provision.py`; no weights are included in source/context/APK. Keep
  upstream license/attribution with an optional deployment. Code-license inspection
  is not a separate assertion about every possible training-data right.
* [EfficientAT pinned source](https://github.com/fschmid56/EfficientAT/tree/a425fdce92572e602a1d5634799bd9f1f2efa806):
  MIT code license, source commit `a425fdce92572e602a1d5634799bd9f1f2efa806`.
  Weight mn10_as_mAP_471.pt from release v0.0.1, local SHA-256
  `0bd7dc2443af498c289a2e739f02ebb515d6aa3fd3ab9db539c86123ae368a4e`.
  Release weights are a distinct artifact: not redistributed in this package;
  verify the weight release's applicable terms before shipping an optional image.
* [WeSpeaker model card](https://huggingface.co/Wespeaker/wespeaker-ecapa-tdnn512-LM):
  **CC-BY4.0 weights**, distinct from the [WeSpeaker code repository](https://github.com/wenet-e2e/wespeaker).
  Frozen revision `a2f3dcb1c8702caccc7a55ceb57f5e8d1842112b`, ONNX SHA-256
  `d71b85d9b48058ef68004f04f1b78acebefb9dfcf542e19b976a12a5ad1f10b0`.
  Preserve model attribution if deploying separately. No voice data was copied
  or enrolled during this implementation; warm-up used anonymous silence.
* EfficientSED V3 is not enabled or redistributed by the mobile image. Its existing
  desktop adapter needs bounded pipe waits and a separate CPU/weights deployment
  acceptance test before enabling it on this route.

The local Python interpreter is the untouched reference environment (torch2.13.0+cpu,
transformers5.14.1, silero-vad6.2.1). Linux requirements use matched CPU
torch/torchaudio2.5.1 and transformers4.48.3, resolved by uv0.6.17 for CPython3.12
Linux x86_64 with hashes. Resolution proves dependency consistency, **not** model
numerical equivalence or successful Linux image execution. Run golden/replay on
Linux before describing it as validated. Optional TensorFlow image target is not
part of the base hashed lock and remains unverified.

## Scope of evidence

Public ESC-50 dog examples used by local smoke are from the project's existing
dataset cache. No dataset audio is bundled in the Docker context or Git patch.
Optional smoke enrolled2 takes, tested1 other dog take and1 vacuum take; this is
not an accuracy estimate and does not replace the earlier UrbanSound8K result
(29/30 top1,0/30 over gate). No threshold was tuned on these probes.

The original laptop hardware observations, human study evidence and historical
freezes remain in the original repo. New mobile software ACKs are not optical
measurements. All 4G, pairing, MTU negotiation and ten-minute physical acceptance
rows remain pending devices and a real endpoint.
