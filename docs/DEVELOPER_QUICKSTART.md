# Developer quick start

[Back to HearVis](../README.md)

These setup and test instructions are retained from the previous README, with paths updated for the repository cleanup. They were not revalidated against the current code during the report-based README rewrite. They describe the laptop workflow; the mobile architecture in the project overview is not an Android/server deployment guide.

## Preserved wiring note

The previous README records this operator-confirmed wiring update, which is newer than the English report's GPIO5 description:

| Item | Existing repository note |
| --- | --- |
| Display bus | I2C address `0x3C`, SDA GPIO4, SCL GPIO3 in the current ESP32-C3 build; wiring confirmed by the operator on 2026-11-09 (previous build used SCL GPIO5) |

## Installation

For test dependencies, run `python -m pip install -r requirements/dev.txt` from the repository root. See [dependency groups](../requirements/README.md).

Windows PowerShell is the documented host environment. Python package and model compatibility can vary; use an isolated environment.

```powershell
git clone https://github.com/quanle0709/SoundGuard_CED.git
cd SoundGuard_CED
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

CED-Tiny and Silero VAD may download on first use. DTLN weights are intentionally not distributed in this repository; place authorized upstream `model_1.tflite` and `model_2.tflite` files under `external/DTLN-master/pretrained_model/` before enabling DTLN. Do not commit model weights.

For the wearable firmware, install PlatformIO and build the evaluated ESP32-C3 configuration:

```powershell
pio run -d firmware -e esp32c3
```

Confirm the actual wiring and serial port before upload. The `esp32c3` build target is a toolchain target, not proof of the exact physical board SKU.

## Running HearVis / HearSafe

List audio devices and inspect all options:

```powershell
python app.py --list-devices
python app.py --help
```

Run a local WAV without DTLN, or use the microphone paths:

```powershell
python app.py .\path\to\audio.wav --no-dtln
python app.py --mic --duration 8 --no-dtln
python app.py --continuous --duration 5 --no-dtln
python app.py --live-stt --end-silence-ms 700 --post-roll-ms 500 --no-dtln
```

These examples use `--no-dtln` so they do not require the separately obtained weights. When both authorized DTLN model files are installed, omit that flag to use the configured speech-enhancement stage. Change the emergency context explicitly with `--context indoor`, `--context outdoor`, or the default `--context neutral`.

Send deterministic HUD test frames, then run live captions with the display:

```powershell
python app.py --hud-port COM5 --hud-test
python app.py --live-stt --hud-port COM5 --no-dtln
```

Create and apply an optional personalization profile through the local interface:

```powershell
python -m personalization.web_server
# Open http://127.0.0.1:8765 for context, sound, and voice enrollment.
python app.py --live-stt --hud-port COM5 --no-dtln --personalized-alerts
```

Prepare the optional pinned model environment, then enable either recognizer independently:

```powershell
python tools/prepare_personalized_recognition.py
python app.py --live-stt --no-dtln --familiar-sounds --familiar-voices
```

Use a specific validated profile instead of the default user-profile location:

```powershell
python app.py --live-stt --no-dtln --personalized-alerts --profile-path .\path\to\profile.json
```

Without `--personalized-alerts`, profile files do not affect runtime priority.

Only enable optional V3 when its isolated dependencies and audited checkpoint are available:

```powershell
$env:SOUNDGUARD_ENABLE_SEMANTIC_CED_MAPPING = '1'
python app.py --mic --duration 5 --no-dtln --emergency-v3
```

This example explicitly enables both the named semantic-mapping evaluation setting and V3; neither is part of an ordinary default V2 run.

Environment-variable and protocol names containing `SOUNDGUARD` are preserved for compatibility and provenance.

## Testing and Benchmarks

Run the lightweight offline software checks:

```powershell
.\tools\run_software_tests.ps1
```

Run the broader local suite without deliberately invoking microphone capture or Google STT:

```powershell
python -m pytest -q
```

Build both maintained firmware environments:

```powershell
pio run -d firmware -e esp32c3
pio run -d firmware -e esp32dev
```

Network STT, private/local audio, external dataset downloads, hardware upload, and live microphone tests require explicit operator consent and suitable hardware/data. Benchmark commands and evidence boundaries are documented in [EVALUATION.md](EVALUATION.md).

## Third-Party Components and Attribution

- CED-Tiny model ID: `mispeech/ced-tiny`; model terms apply separately.
- Silero VAD: loaded through the `silero-vad` package under its upstream terms.
- DTLN: third-party work by Nils L. Westhausen; the retained upstream license is at `external/DTLN-master/LICENSE`.
- EfficientSED: optional/default-off experimental specialist; see `docs/THIRD_PARTY_EFFICIENTSED.md` and its upstream license/terms.
- Google Speech Recognition: external, network-dependent service accessed through the Python SpeechRecognition package; provider terms and privacy requirements apply.
- Adafruit GFX, Adafruit SSD1306, and U8g2 for Adafruit GFX: firmware libraries installed by PlatformIO under their respective licenses.

No repository-wide license is currently granted for the original HearVis/HearSafe/SoundGuard code. Contact the project team before reuse.
