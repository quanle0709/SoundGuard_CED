# README sources and figure credits

[Back to HearVis](../README.md)

The README was rewritten from two user-supplied reports. It is a product and research overview, not an audit of the current source code. Page numbers below count PDF pages, including the cover.

## Source documents

| ID | Supplied file | Report identity | Scope |
| --- | --- | --- | --- |
| VI | `KT23_HearVis_FINAL.pdf` | *HearVis – Hệ thống hiển thị lời nói tiếng Việt và âm thanh môi trường trên kính hỗ trợ người điếc và người nghe kém*, November 2026, 15 pages | Mobile Android/server/BLE architecture, six user functions, paired speech task and wearer feedback |
| EN | `1st draft.pdf` | *HearSafe Glasses: AI-Powered Real-Time Captioning and Environmental Sound Alerts for Deaf and Hard-of-Hearing Users*, October 2026, 14 pages | Laptop-assisted architecture, physical V2 delivery, optional V3 offline model evaluation and limitations |

The full PDFs remain user-supplied local documents and are not republished here. File names identify the sources without creating broken public download links. No publication, acceptance or peer-review status is implied.

## Claim map

| README subject | Source location | Interpretation |
| --- | --- | --- |
| Family motivation, conversation participation | VI pp. 4–5, 15 | Narrative paraphrase; no additional user story invented |
| Six functions, enrollment and priorities | VI p. 7; pp. 9–10 | Report-described functions; optional enrollment is identified |
| Android, DigitalOcean, WebSocket, BLE | VI pp. 8–10 | No laptop to carry, but phone/server/Internet still required |
| OLED, short captions, priority and return | VI p. 8; EN pp. 7–8 | Rendering design; no optical readability guarantee inferred |
| Laptop compute and USB boundary | EN pp. 5–8 | ESP32-C3 handles frames/rendering; AI runs on host |
| CED-Tiny, VAD, online STT, optional DTLN and V3 | EN pp. 5–8 | Default V2 and optional V3 remain distinct |
| EfficientAT and WeSpeaker | VI p. 9 | Optional enrolled sound and voice matching |
| Historical mass | EN p. 6, Table 2 | 40.0, 41.5 and 40.5 g; mean rounded to 40.7 g; not a mobile assembly measurement |
| Paired study design and score | VI pp. 11–12 | 30 DHH participants; 20 words and 10 sentences per condition |
| Word/sentence results | VI p. 12, Table 1 and Figure 6 | 240/600 to 465/600 words; 100/300 to 225/300 sentences |
| Paired gain and confidence interval | VI p. 12 | Reported 39.58 percentage points; 95% CI 35.77–43.40; no raw-data reanalysis |
| Survey and label feedback | VI p. 13, Table 2 | 15 respondents; 13/15 text clarity and 4/15 label meaning ratings at 4–5 |
| Sound, BLE, ACK and voice tests | VI p. 13, Table 3 and following text | Separate tasks and endpoints; not full end-to-end latency |
| Optional V3 scores and fire limitation | EN pp. 9–10, Table 4 | Not a default V2 or mobile performance claim |
| Physical display timing and soak | EN pp. 10–11, Table 5 | Post-decision/display-call endpoints; finite test duration |
| Human evidence limitation in English draft | EN pp. 8–9, 11 | Earlier aggregate excluded in that report; not merged with VI study |
| Comfort, weak connections and future work | VI p. 14; EN p. 12 | Phone-local sound processing, haptics and longer studies remain development directions |

The combined word/sentence score gives each category equal weight: `0.5 × (correct words / 20 + correct sentences / 10) × 100`. It is not a pooled 30-item accuracy. A percentage-point gain is not a relative percentage improvement.

VI also reports 82% familiar-sound recognition without a denominator. The README describes that function but does not promote the number as a headline result. VI references an underlying workbook that was not supplied as part of this rewrite; no participant records or calculations were reconstructed.

## Visual provenance

All new README media are in [images/readme](images/readme/). Images extracted from the PDFs retain the source pixels. New diagrams are explanatory graphics drawn from the reports, not product photographs or screenshots of a live session.

| File | Source and treatment |
| --- | --- |
| `hero.png` | Original typographic banner with a schematic eyewear symbol; explicitly marked as a concept illustration |
| `capabilities.png` | Original six-function diagram based on VI pp. 7–10 |
| `architectures.png` | Original configuration comparison based on VI pp. 8–10 and EN pp. 5–8 |
| `attention-flow.png` | Original conceptual storyboard based on VI p. 8 and EN pp. 7–8; not a literal framebuffer |
| `wearing-hearvis.jpg` | Embedded photograph extracted from VI p. 4; rear view of wearer at laptop; project-team source attribution in report |
| `development-journey.jpg` | Embedded montage extracted from VI p. 7, Figure 1; report credits team sketches/photos and historical prototype material |
| `cad-to-prototype.jpg` | Embedded image extracted from VI p. 8, Figure 2; panel (a) Vince/SlimSight revision 5f06aad, MIT; panels (b,c) project photographs |
| `android-controls.jpg` | Embedded control-group image extracted from VI p. 9, Figure 4; idle/disconnected state; source crops from one app screen |
| `hud-states.png` | Embedded image extracted from EN p. 7, Figure 3; software reconstructions; HOME is a publication rendering |
| `sentence-study.png` | Embedded chart extracted from VI p. 12, Figure 6; mean correct sentences out of 10, same 30 participants |
| `../hearvis-prototype-overview.jpg` | Existing repository photograph matching the assembly shown in VI Figure 2 / EN Figure 2; historical physical assembly |

The historical photographs do not prove current operation. The English report records a later wiring failure. No current hardware check was performed for this rewrite.

Regenerate the four original diagrams with Pillow:

```powershell
python docs/images/readme/generate_visuals.py
```

The embedded PDF images are source assets, not outputs of that generator. A copy of the prior README's installation, execution, testing, attribution and operator-confirmed wiring note is retained in [DEVELOPER_QUICKSTART.md](DEVELOPER_QUICKSTART.md). The later repository cleanup updates the test-runner path to `tools/run_software_tests.ps1`. This preserves the existing GPIO3 update without replacing it with the older English report's GPIO5 wiring description.
