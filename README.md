# HearVis

HearVis is a student research prototype for deaf and hard-of-hearing people who want Vietnamese captions in their line of sight. Speech appears as short lines on a small display attached to glasses. Selected sounds can appear as labels, and higher-priority alerts can temporarily interrupt captions.

In the mobile version, an Android phone listens and sends audio to a processing server. The server identifies sounds and uses Google's online speech recognition for Vietnamese captions. The phone then sends the chosen text to the glasses over Bluetooth. **The glasses still need a phone and a server; captions also need Internet access.** The available local acceptance record used a laptop as the server. A complete deployment with the laptop switched off still needs documented verification.

![Earlier HearVis prototype assembly](docs/images/hearvis-prototype-overview.jpg)

This photograph shows an earlier physical prototype. It does not establish the configuration or performance of the latest mobile version.

## What the prototype can do

- Show Vietnamese captions and selected environmental sound labels on the glasses.
- Give configured alerts priority over captions, then return to valid content after an alert ends.
- Let a user choose sound priorities and optionally register familiar sounds or voices.
- Capture audio on Android and send display messages over Bluetooth, with checks for damaged or expired messages.

These functions are implemented in code, with different levels of testing. Familiar-voice matching compares a voice with registered examples; it does not solve arbitrary speaker diarization or two people speaking at once. The prototype does not estimate sound direction or provide vibration feedback.

## How it works

1. The phone microphone captures sound. The app currently stops capture when it goes into the background.
2. The server processes speech and environmental sound in parallel, applies user priorities, and returns display messages. Speech audio is sent to Google when online transcription is enabled.
3. The phone forwards messages to the glasses. A small controller drives the display; it does not run the recognition models.

For builders: Android/Kotlin captures 16 kHz mono audio; a Python server runs Silero VAD, CED-Tiny and the priority rules; Google SpeechRecognition supplies `vi-VN` transcripts. BLE connects Android to the ESP32-C3 and its 64 × 32 OLED. Optional DTLN, EfficientAT and WeSpeaker paths have separate model and configuration requirements.

## What the evidence shows

The school competition report describes a paired task with 30 participants, each completing 20 words and 10 sentences with and without the glasses. Mean sentence recall was 3.33/10 without glasses and 7.50/10 with glasses. The equally weighted word-and-sentence score increased by 39.58 percentage points (paired 95% t interval: 35.77–43.40). These figures were recalculated from the supplied workbook and match the report. That verifies the arithmetic, not the provenance of the original observations or effectiveness in everyday conversations.

The two groups used opposite condition orders, but test-set order was fixed. Test-set difficulty and order effects were not independently separated. The 15 survey responses are a different sample count from the 30 paired scores. Technical summary figures are not raw per-trial logs, and processing/ACK timings are not full sound-to-eye latency.

The mobile local acceptance note records a displayed real caption and 609 seconds of continuous BLE and microphone operation. It also records an imperfect initial transcription and an unsuccessful controlled horn trial. This was a local laptop-backed session, not a VPS/4G acceptance test. See the [version and evidence review](docs/MENTOR_REVIEW.md).

## Read the project materials

- [Read the unchanged school competition research report](docs/reports/KT23_HearVis_FINAL.pdf).
- [Read the three-page mentor discussion brief (Vietnamese)](docs/reports/HearVis_Huong_Phat_Trien_Trao_Doi_Mentor.pdf).
- [Read the dataset audit and public aggregate tables](docs/research_records/README.md). Participant rows, survey comments and the original workbook are not published.
- [Set up the mobile app, server and glasses](mobile/README.md).
- [Explore the architecture](docs/ARCHITECTURE.md) and [earlier desktop technical guide](docs/DESKTOP_GUIDE.md).
- [Read the optional personalized recognition evaluation](docs/PERSONALIZED_RECOGNITION.md).
- [Compare the five development references and their limits](docs/MENTOR_REVIEW.md#development-references).

## Next research steps

First document a complete phone–server–glasses session with the laptop off, including end-to-end delay, connection recovery and battery use. In parallel, test a better-balanced frame and display optics before committing to a smaller circuit board. For speaker labels, evaluate alternating speakers first; investigate overlapping speech separately with Vietnamese recordings and appropriate consent. These are research goals, not completed features.

## Repository map

`mobile/` contains Android and server integration; `firmware/` contains the glasses controller; `soundguard/` and `personalization/` contain the recognition and priority software; `tests/` contains software checks; `docs/` contains explanations, reports and public aggregates. Existing benchmark folders retain configuration-specific evidence. Model weights, recordings, credentials and build outputs are excluded from source control.
