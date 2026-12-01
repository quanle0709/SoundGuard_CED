# Dependency groups

Run these commands from the repository root:

| Environment | Dependency file | Installation |
| --- | --- | --- |
| Core application | [`../requirements.txt`](../requirements.txt) | `python -m pip install -r requirements.txt` |
| Development and tests | [`dev.txt`](dev.txt) | `python -m pip install -r requirements/dev.txt` |
| Optional familiar sound/voice models | [`personalized-recognition.txt`](personalized-recognition.txt) | `python tools/prepare_personalized_recognition.py` |

The development file includes the core dependencies. The personalized recognition preparation script installs its pinned dependencies into a separate environment; it does not replace the core environment.

Previously, the two supplemental files were named `requirements-dev.txt` and `requirements-personalized-recognition.txt` in the repository root.
