# HearVis version, evidence and development review

Reviewed 28 November 2026. The submitted school report is retained byte-for-byte in [reports/KT23_HearVis_FINAL.pdf](reports/KT23_HearVis_FINAL.pdf). It already describes the mobile architecture; it should not be described as an exclusively laptop-era report.

## Version boundaries

The public repository was fetched at `bc88a3c`. The mobile branch at `d6495be` contains Android capture, a network-fed Python backend and BLE firmware, built on desktop/personalization commit `8f0646d`. This update merges both histories into a separate review branch. It incorporates the identified local mobile changes to OLED initialization/wiring, pairing display, BLE ACK serialization and Android ACK parsing, optional voice notifications and corresponding tests. The two original working trees are unchanged. Unrelated untracked files and diagnostic captures were not imported.

| Function | Desktop path | Mobile path inspected |
|---|---|---|
| Capture | Host microphone | Android `LiveClient.kt`, AudioRecord, PCM16 mono 16 kHz |
| Audio processing / CED / priority | Python host | `mobile/server/runtime.py`, network-fed MicrophonePipeline on server |
| Vietnamese speech-to-text | Google online recognition | Same speech recognizer, guarded by `HEARVIS_ALLOW_GOOGLE=1` |
| Optional familiar voices/sounds | Host models and enrollment profiles | Server-side optional models, enrollment and version fencing |
| Display transport | USB serial | Android WebSocket result relay + BLE `BleHud.kt` |
| Physical display | ESP32-C3 / OLED | Same display role, BLE and USB ownership policy; no on-glasses recognition |

Moving the server from a laptop to a VPS can remove the laptop from use, but it does not make the glasses independent of a phone, server or online STT. CED can run without a Google call when the server and local weights are available; this does not make the entire mobile system offline.

## Evidence and unresolved differences

The source local note `GATE3-LOCAL-20261107.md` records a laptop-backed Android/BLE/OLED session: real caption observed, HELP priority and dismiss observed, and 609.01 seconds of BLE+mic continuity. It records 86 unique payloads/ACK IDs over the whole live session and no missing IDs, with both deferred and rendered acknowledgments. These are transport observations, not recognition accuracy or optical latency. The initial requested sentence was not transcribed verbatim; the controlled horn trial did not demonstrate recognition. Later horn events had unknown acoustic origin and cannot replace the failed controlled trial. No new hardware session was performed in this update.

That local note includes device identifiers and transcript/log details and is deliberately not republished. This summary retains its findings without those identifiers. The older [Linux acceptance record](../mobile/evidence/LINUX-ACCEPTANCE.md) is a separate Docker/local WebSocket replay with Google disabled. Existing evidence manifests and test XMLs identify historical runs, not newly built binaries.

The official report names DigitalOcean; the reviewed local files do not prove a live VPS/WSS/4G end-to-end session with the laptop off. A newer deployment may exist, but its evidence was not supplied. The workbook's technical sheet is an aggregate table, so its 500-packet percentage must not be substituted for the separate 86-message local session. See the [dataset audit](research_records/README.md).

## Development references

All five repositories below were accessible when reviewed. README and linked official documentation were read; SpeechBrain's `SepformerSeparation` inference implementation was also inspected. These are research candidates, not integrated dependencies. No models were downloaded or benchmarked for this review. “Not established” means the reviewed sources do not establish the claim, not that it is impossible.

| Repository | Actual role and fit | Execution / latency | Vietnamese and resource limits | Licenses |
|---|---|---|---|---|
| [Frame codebase](https://github.com/brilliantlabsAR/frame-codebase) | Reference for BLE control, power and display architecture. The [hardware manual](https://docs.brilliant.xyz/frame/hardware/) provides optical/electrical context and mechanical downloads. Significant redesign, not ESP32-compatible firmware. | Embedded nRF52840 control + FPGA graphics. This is not a speech-recognition pipeline. | Manual specifies 64 MHz Cortex-M4F, 256 KB RAM, 1 MB flash for MCU. No evidence of Vietnamese ASR on it. Measure font coverage and actual component availability. | [ISC with per-file exceptions](https://github.com/brilliantlabsAR/frame-codebase/blob/main/LICENSE.md); mechanical/document reuse terms need separate review. No model weights. |
| [Brilliant SDK](https://github.com/brilliantlabsAR/brilliant_sdk) | Candidate phone/host-to-Frame/Halo interface if changing glasses platform; supports text/images/audio and paired Lua handlers. Replace HearVis protocol/display adapter rather than assume compatibility. | Python, Flutter and WebBluetooth host layers; audio streaming and BLE framing, no latency guarantee for HearVis. | No verified Vietnamese font/rendering test. No specified universal host RAM minimum. Does not provide ASR. | BSD-3-Clause; no recognition weights supplied by the SDK. |
| [pyannote.audio](https://github.com/pyannote/pyannote-audio) | File-based diarization baseline using Community-1; produces speaker turns, not names or separate transcripts. | Local CPU default or CUDA GPU; downloaded pipeline can run offline. Whole-file example is not a low-latency streaming guarantee. | 16 kHz mono; published benchmark list does not establish Vietnamese HearVis performance. RAM depends on recording/model and must be measured. Server first, not ESP32. | Code MIT; [Community-1 weights](https://huggingface.co/pyannote/speaker-diarization-community-1) CC-BY-4.0, gated acceptance/access token for initial access. Premium cloud pipeline has different terms. |
| [diart](https://github.com/juanmc2005/diart) | Online diarization with overlap-aware segmentation, incremental clustering and WebSocket support. Add a separate server branch and timestamp alignment; not a complete caption/separation system. | Rolling stream; configurable algorithmic latency 0.5–5 s. CPU/GPU performance depends on selected models; source gives benchmark tooling. | No reviewed Vietnamese benchmark. RAM minimum unspecified. Pin dependencies: README cautions that reproducing paper results uses pyannote.audio below 3.1; do not assume Community-1 is a drop-in default model. | MIT code; separately accept selected pyannote segmentation/embedding model conditions and check each model card. |
| [SpeechBrain](https://github.com/speechbrain/speechbrain) | SepFormer WSJ0-2Mix is an offline two-source separation baseline. Feed each separated stream to STT and evaluate word/speaker errors, including source permutation across chunks. | `separate_file` / `separate_batch`; CPU or CUDA. Inspected recipe does not establish causal real-time streaming. Server experiment first. | [Model card](https://huggingface.co/speechbrain/sepformer-wsj02mix): English WSJ0-2Mix, mono 8 kHz. HearVis audio is 16 kHz: resample deliberately and measure effect on Vietnamese STT. No guaranteed RAM minimum or phone real-time speed. | Apache-2.0 code and this model card; training corpus rights remain separate. |

## Hardware experiment

Treat board, optics/display, microphone, battery, radio, enclosure and wires as one assembly. Record component mass and left/right balance; prototype adjustable eye position and optical path before selecting a smaller board. Compare phone microphone and glasses microphone positions using identical speech/noise material. Keeping capture on the phone reduces eyewear parts but keeps a phone dependency; moving capture onto glasses adds microphone placement, audio transport and power requirements. Remote compute can reduce eyewear heat and battery draw while adding network latency and connectivity dependence. These are engineering tradeoffs to measure, not measured HearVis gains.

Frame's micro-OLED/prism and MCU/FPGA arrangement is a mechanical/electrical reference, not proof a student team can reproduce its dimensions. A platform migration needs a new display renderer, Vietnamese font test, BLE adapter, power design and physical fitting. Avoid copying its camera or FPGA simply because the reference includes them. Compare usable reading area, eye position, brightness, obstruction, mass, temperature and runtime under the same caption/alert workload.

## Staged speaker experiment

1. Verify the complete deployed audio-to-eye path and freeze the configuration. Record P50/P95 end-to-end latency separately from processing and ACK timings, reconnect behavior, energy and temperature.
2. Record consented Vietnamese alternating-speaker material with known and unknown voices. Annotate speaker turns and verbatim reference text. Use file diarization as a baseline, then streaming diarization; measure DER, label switches, per-speaker word error and full latency. A single transcript crossing a speaker change needs alignment or resegmentation; do not assign it wholly to the loudest voice without evaluation.
3. Add overlapping speech as a separate test set with isolated/reference sources when possible. Compare mixture STT versus separation plus STT. Measure overlap detection errors, source swaps, per-speaker transcription and compute cost. Report ambiguous overlap rather than presenting an unsupported identity. Identification needs consented enrollment and an unknown rejection threshold.

Decide with mentors where processing must run, which dimensions/battery/latency limits matter first, and whether alternating-speaker labels are the next milestone before overlap transcription. Display capacity matters: two simultaneous transcripts and an alert may not be readable on 64 × 32 pixels even if recognition succeeds.

## Validation for this update

The mobile and HUD transport test selection passed: 33 tests, two dependency deprecation warnings. The full suite then passed 310 tests and seven subtests, with four dependency deprecation warnings, using the existing read-only fixture adapter (`python -B -m mobile.verify_desktop --fixture-root <private-fixture-root> -q -p no:cacheprovider`). It includes mocked external services and optional embedding fixtures, not a live accuracy study. Android `assembleDebug`, `testDebugUnitTest` and `lintDebug` completed successfully; the two unit-test classes ran nine tests with zero failures/errors. Deprecated Android API warnings remain.

PDF pages were rendered and visually inspected at A4 with embedded Arial (11–12 pt), legible Vietnamese and clickable link annotations. The official report copy matches its source SHA-256. Main paired and survey aggregates were recomputed from the privately retained workbook and matched the report. Local links in the changed documentation resolved; a high-confidence credential-pattern scan found no matches. The source workbook and participant CSV exports are excluded from publication at the owner's request.

PlatformIO 7.0.1 builds succeeded for both `usb_restore` and `esp32c3_ble`, without flashing hardware. Reported static usage was 14,952 bytes RAM / 290,888 bytes flash for USB and 25,892 bytes RAM / 567,716 bytes flash for BLE; these are build figures, not runtime memory or battery measurements. Android lint completed with zero errors and 46 warnings. APK and firmware build products remain ignored local files, not published binaries. The old artifact manifest is retained as historical evidence and does not describe these builds.
