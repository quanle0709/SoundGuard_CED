# Repository layout

SoundGuard_CED keeps one compatibility launcher at the root while the host implementation lives in the importable `soundguard/` package. A clone can still run `python app.py` without installing the repository itself.

## Start here

The root keeps five files: `README.md`, `app.py`, `requirements.txt`, `pytest.ini` and `.gitignore`. Supplemental dependencies, scripts and unrelated uploads live in named folders.

```text
SoundGuard_CED/
├── README.md                 Product overview
├── app.py                    Host launcher
├── requirements.txt          Core Python dependencies
├── pytest.ini                Test discovery
├── .gitignore                Local/generated file exclusions
├── soundguard/               Audio, recognition, policy and display runtime
├── personalization/          Optional user profiles and recognition
├── mobile/                   Android app, server and deployment
├── firmware/                 ESP32 display firmware
├── requirements/             Development and optional model dependencies
├── tools/                    Setup, diagnostics and software-test runner
├── tests/                    Automated software tests
├── benchmark/                Evaluation code
├── benchmark_v1/             Retained fixed-file evaluation workflow
├── benchmark_data/           Manifests and mappings; local dataset caches
├── benchmark_results/        Historical evaluation evidence
├── human_study/              Study protocol and tooling
├── docs/                     Guides, research records and public images
│   └── archive/sm27/         Unrelated XML uploads retained unchanged
└── external/                 Third-party components and attribution
```

For installation and usage, see the [developer quick start](DEVELOPER_QUICKSTART.md). For dependency choices, see [requirements](../requirements/README.md).

## Current code and entry points

| Path | Ownership |
| --- | --- |
| `app.py` | Thin compatibility launcher and supported runtime command. |
| `soundguard/app.py` | Host CLI implementation and application orchestration. |
| `soundguard/audio/` | Capture, bounded queues, streaming, and pipeline orchestration. |
| `soundguard/speech/` | VAD, optional DTLN enhancement, and online Vietnamese STT. |
| `soundguard/detection/` | CED-Tiny inference, taxonomy, and HUD-awareness policy. |
| `soundguard/emergency/` | Default rules, HELP, fusion, alert mapping, and optional specialist integration. |
| `soundguard/display/` | Host display policy and serial framing. |
| `personalization/` | Optional, post-recognition profile and priority logic. |
| `firmware/` | PlatformIO firmware for the ESP32/ESP32-C3 display controller. |
| `mobile/` | Android application, server integration and deployment tooling. |
| `requirements/` | Supplemental development and optional model dependency lists. |
| `tests/` | Host unit tests and firmware source-contract tests. |
| `tools/` | Environment setup, software-test runner, hardware and transport diagnostics. |

Run the offline software checks with `.\tools\run_software_tests.ps1`. The script resolves the repository root from its own location and restores the caller's working directory after execution. It uses the repository's `.venv` when available, otherwise `python`; `-PythonExecutable` accepts an explicit interpreter.

Configuration files stay next to the subsystem that owns them: firmware configuration under `firmware/`, study configuration under `human_study/`, benchmark configuration under `benchmark/`, and personalization defaults under `personalization/`.

## Paths moved during root cleanup

| Previous root file | New location |
| --- | --- |
| `requirements-dev.txt` | [`requirements/dev.txt`](../requirements/dev.txt) |
| `requirements-personalized-recognition.txt` | [`requirements/personalized-recognition.txt`](../requirements/personalized-recognition.txt) |
| `run_software_tests.ps1` | [`tools/run_software_tests.ps1`](../tools/run_software_tests.ps1) |
| `sm27_minh_quan_base.xml` | [`docs/archive/sm27/sm27_minh_quan_base.xml`](archive/sm27/sm27_minh_quan_base.xml) |
| `sm27_minh_quan_gk.xml` | [`docs/archive/sm27/sm27_minh_quan_gk.xml`](archive/sm27/sm27_minh_quan_gk.xml) |

Active commands and helpers use the new paths. Historical research records retain the paths recorded at the time of each experiment. The benchmark directories stay in place because dataset caches, evaluation tooling and preserved evidence refer to those locations.

## Evaluation and research material

| Path | Ownership and handling rule |
| --- | --- |
| `benchmark/` | Current benchmark and evaluation code. Safe smoke tests must use temporary output locations. |
| `benchmark_data/` | Versioned manifests and mappings; large/downloaded or generated data remains local. |
| `benchmark_results/` | Historical research evidence. Do not rewrite values or normalize old paths. |
| `benchmark_v1/` | Legacy fixed-file benchmark implementation and documentation retained for provenance. |
| `human_study/` | Study protocol and tooling. Participant-level data and local derived results are excluded from Git. |
| `docs/` | Durable architecture, evaluation, privacy, attribution, research-record, and public-image documentation. |
| `external/` | Third-party attribution and locally supplied dependencies; model weights are not distributed. |

The historical [`SOUNDGUARD_BENCHMARK_AUDIT_3_LAYER.md`](research_records/SOUNDGUARD_BENCHMARK_AUDIT_3_LAYER.md) and [`SOUNDGUARD_LAYER2_COMPUTER_ONLY_FINAL.md`](research_records/SOUNDGUARD_LAYER2_COMPUTER_ONLY_FINAL.md) reports now live under `docs/research_records/`. They were moved without content changes. Frozen manifests and reports continue to retain their original root paths because those records describe the repository state used for the experiments, not the current layout.

## Local-only material

The ignore rules retain virtual environments, caches, model weights, downloaded/generated benchmark data, private audio, participant records, scratch output, and local recovery snapshots outside the public tree. A file being ignored does not mean it is safe to delete; local research evidence and user work must be reviewed independently.

## Packaging decision

The repository remains dependency-file driven (`requirements.txt` and `requirements/dev.txt`) rather than an installable distribution. The top-level `soundguard/` package is importable directly from a clone, so `python app.py` preserves the existing workflow without `sys.path` manipulation or an editable install.
