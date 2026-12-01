<p align="center">
  <img src="docs/images/readme/hero.png" alt="HearVis: Sound, within sight. Vietnamese captions, everyday sound cues, and personal priorities." width="100%">
</p>

<h1 align="center">HearVis</h1>
<p align="center"><strong>Follow the conversation. Notice the world. Choose what matters.</strong></p>
<p align="center">Vietnamese captions · Environmental sound awareness · Personal priorities · Wearable display</p>
<p align="center">
  <a href="#what-the-glasses-do">Experience</a> ·
  <a href="#two-ways-to-power-the-experience">Architecture</a> ·
  <a href="#engineering-around-the-person">Human factors</a> ·
  <a href="#what-the-reports-show">Results</a> ·
  <a href="#build-and-explore">Build</a>
</p>

**HearVis turns Vietnamese speech and selected everyday sounds into information you can read on glasses.** Short captions help the wearer follow spoken conversation; sound labels add context; priority alerts make room for events that need attention. The mobile design uses an Android phone and a server, so the wearer does not need to carry a laptop.

The project is built for deaf and hard-of-hearing people who choose to use Vietnamese captions. Its goal is simple: help someone understand what was said while there is still time to respond.

![HearVis physical glasses prototype with the display and electronics mounted on the frame](docs/images/hearvis-prototype-overview.jpg)

*The physical prototype documented in the reports. The photograph shows the assembly; the two processing configurations are explained below.*

> **Two reports, two configurations.** The Vietnamese report describes mobile **HearVis**: Android → server → phone → BLE glasses. The English draft documents laptop-assisted **HearSafe**: laptop → USB → glasses. This overview follows those reports, rather than certifying the current repository implementation. “No laptop” still requires a phone, server and Internet; neither report places AI inference inside the glasses. [Source notes](docs/README_SOURCES.md)

## A missed sentence can mean a missed turn

HearVis began with two familiar moments at home: a team member's grandfather sometimes missed part of a conversation, and sometimes missed the phone ringing. Repeating the sentence helped, but the conversation could already have moved on.

That experience shaped the design. Put captions near the wearer's line of sight. Make room for sounds outside the conversation. Let the wearer influence which events deserve an interruption.

The engineering question is practical: **what information helps this person participate, right now?**

## What the glasses do

![Six HearVis capabilities: Vietnamese captions, sound awareness, priority alerts, personal priorities, familiar sounds and familiar voices](docs/images/readme/capabilities.png)

| Capability | What it means for the wearer |
| --- | --- |
| **Read Vietnamese speech** | Spoken words become short subtitle pages, with up to two lines at a time on the small display. Vietnamese recognition requires Internet. |
| **Notice surrounding sounds** | Selected sounds become compact labels, such as a vehicle horn. The wearer gains a cue even when the source is outside their view. |
| **Recognize familiar sounds** | Optionally register a sound, give it a useful name such as “my doorbell,” and show that name when a new sound matches closely enough. |
| **Recognize familiar voices** | With the speaker's consent, enroll a voice and add their name before a caption when the match is sufficiently clear. Captions continue when identity is uncertain. |
| **Set personal priorities** | Review suggested priorities from everyday routines and responsibilities, then adjust levels from 1 to 5. A caregiver might give a baby's cry more attention. |
| **See priority alerts** | An accepted high-priority event can temporarily take over the display. When it clears, the interface returns to content that is still valid. |

*These six functions follow the Vietnamese report, pp. 7–10. Familiar sound and voice enrollment are optional modules. The English laptop draft describes a narrower configuration with rule-based priority personalization.*

### A conversation, a doorbell, a choice

Imagine talking with a friend while waiting for someone at the door. The conversation appears as captions. A recognized doorbell can appear as a sound label. If it meets the configured alert conditions, it can take priority; afterward, the glasses return to the remaining valid content.

The same sound can matter differently at another time. HearVis gives the wearer a way to influence that decision through personal priorities.

![Illustrative read, notice and continue sequence showing how an alert can temporarily interrupt captions](docs/images/readme/attention-flow.png)

### What appears on the display

![Four reconstructed 64 by 32 display states: HOME, Vietnamese subtitle, environmental label and ALERT](docs/images/readme/hud-states.png)

*Software framebuffer reconstructions from the English report, Figure 3. These show the display's pixel constraints and content states; they are not photographs through the optics. HOME is a publication rendering.*

## Two ways to power the experience

The work develops from a laptop research setup toward a phone-connected wearable. Both configurations separate the small display from the heavier recognition work.

![Comparison of mobile HearVis using Android, server and BLE, and laptop HearSafe using host processing and USB](docs/images/readme/architectures.png)

| | Mobile HearVis · Vietnamese report | Laptop HearSafe · English draft |
| --- | --- | --- |
| **Audio comes from** | Android phone microphone | Laptop microphone array |
| **Recognition and priority run on** | DigitalOcean server; online Google Vietnamese STT | Laptop host; online Google Vietnamese STT |
| **Audio reaches processing through** | WebSocket over the Internet | Host microphone capture |
| **Selected content reaches the glasses through** | Server → phone → BLE → ESP32 | CRC-protected USB serial → ESP32-C3 |
| **The glasses handle** | Selected text, labels, alerts and OLED updates | Frame validation, display state and OLED updates |
| **Dependency to understand** | No laptop to carry; phone, server and connectivity are still needed | Laptop required; speech recognition also needs Internet |

### One audio stream, two kinds of information

Speech and environmental sounds are processed in parallel. A separate priority stage decides what should occupy the display.

```mermaid
flowchart TD
    A[Audio from phone or laptop] --> B[Speech branch]
    A --> C[Environmental branch]
    B --> D[Silero VAD: find speech segments]
    D --> E[Google vi-VN: online transcription]
    C --> F[CED-Tiny: sound labels and confidence]
    E --> G[Priority policy: captions, labels and alerts]
    F --> G
    H[Optional personal priority profile] -.-> G
    G --> I[Selected display content]
    I --> J[Mobile: return to phone, then BLE]
    I --> K[Laptop: CRC-protected USB serial]
    J --> L[ESP32 controller and OLED]
    K --> L
```

The laptop draft uses independent bounded queues so network-dependent speech work does not block local sound processing. It also describes optional DTLN speech preprocessing and an optional EfficientSED-assisted **combined V3** sound configuration. V3 is evaluated separately from default **V2 / CED-Tiny**.

The mobile report adds optional **EfficientAT** matching for enrolled sounds and **WeSpeaker** matching for enrolled voices. Priority profiles change how recognized information is presented; sound and voice enrollment add separate matching functions.

### The phone is also a control surface

![Android app control groups from the Vietnamese report: connection, session controls and personal settings](docs/images/readme/android-controls.jpg)

*Report screenshot crops, Figure 4. The shown screen is idle: microphone stopped, no server session and glasses disconnected.*

The Android interface separates microphone, server-session and glasses-connection status. A test sentence checks the phone-to-display link. Start and Stop control capture; a separate control acknowledges or dismisses the current alert. Context, priorities and personalization have their own settings.

That separation helps the person using the system answer a practical question: **if the glasses are quiet, which connection needs attention?**

## Engineering around the person

The display has **64 × 32 pixels**. Every line, label and interruption competes for limited space and attention. That constraint makes interface design part of the core system.

| Human need | Design response | What still needs work |
| --- | --- | --- |
| Keep facing the person speaking | Near-eye display and short subtitle pages | Adjustable positioning and longer-use readability |
| Understand a sound quickly | Short labels for recognized events | More specific, understandable Vietnamese labels |
| Finish reading without missing an important event | Explicit priority and a return path after an alert | Better control of disruptive interruptions |
| Make the device fit everyday life | Personal priorities and optional enrollment | Simpler setup and feedback-driven tuning |
| Know whether the system is connected | Separate phone, server and BLE indicators | Recovery under weak connections |
| Wear the device comfortably | Frame-mounted electronics and a compact OLED | More balanced weight and longer wear sessions |

### Clear pixels need clear meaning

In the Vietnamese report, **13 of 15 survey respondents** rated text clarity 4 or 5 out of 5, while **4 of 15** gave the same ratings to sound-label comprehensibility.

One wearer could read “Tiếng động” (“a noise”) but could not tell whether it meant footsteps or an object falling. Another asked for “SIREN” to be replaced with Vietnamese wording. These observations point to a concrete improvement: if the system recognizes a siren, say “Còi hú” rather than inferring an ambulance that it has not identified.

Readable text is the first step. The next step is information a person can act on.

### From frame to electronics

![SlimSight CAD reference, assembled HearVis prototype and controller close-up](docs/images/readme/cad-to-prototype.jpg)

*Vietnamese report, Figure 2. CAD reference: Vince's SlimSight, revision 5f06aad, MIT; prototype and component photographs: the project team. The CAD panel is a reference design, not a photograph of the finished glasses.*

The reports describe a **0.49-inch OLED**, an **ESP32-family controller** and a frame-mounted display enclosure. The English draft records a mean historical assembly mass of **40.7 g across three measurements**. Battery endurance and long-term comfort remain open engineering questions.

<p align="center">
  <img src="docs/images/readme/wearing-hearvis.jpg" alt="Rear view of a person wearing HearVis while using a laptop, as documented in the Vietnamese report" width="520">
</p>

*Wearer photograph from the Vietnamese report, p. 4, showing the laptop setup. This image illustrates placement; it does not demonstrate a mobile session or establish usability.*

## What the reports show

The reports answer different questions. Human task results, recognition scores and message-delivery timings each have their own scope.

### Speech access in a paired task · Vietnamese report

The report describes **30 deaf and hard-of-hearing participants in Đà Nẵng**, each completing a task with and without the glasses. Each condition contained 20 words and 10 sentences. Two groups used opposite condition orders and different item sets across rounds.

![Vietnamese report chart: participants repeated a mean 3.33 of 10 sentences correctly without glasses and 7.50 with HearVis](docs/images/readme/sentence-study.png)

| Reported outcome | Without glasses | With glasses |
| --- | ---: | ---: |
| Correctly repeated words | 240 / 600 · **40.00%** | 465 / 600 · **77.50%** |
| Fully correct sentences | 100 / 300 · **33.33%** | 225 / 300 · **75.00%** |
| Mean correct sentences per person, out of 10 | **3.33** | **7.50** |
| Equal-weight word/sentence score | **36.67%** | **76.25%** |

The reported paired mean gain is **39.58 percentage points**, with a 95% confidence interval of **35.77–43.40**. All 30 participants improved on the combined score. The report retains the two participants with noted disruptions in the main comparison.

These are results for the report's task, rather than a general recognition-accuracy score or proof of everyday benefit. Item-set difficulty was not independently equated, and item set remained linked to round order. The separate wearer survey has **15 respondents**, not 30. The underlying workbook was not independently reanalyzed for this README.

### Engineering measurements · keep the endpoints visible

| Report / configuration | Reported result | What was measured |
| --- | --- | --- |
| Vietnamese · target-sound task | **122 / 150 correct · 81.33%** | Four target sound types; also reports 18 misses and 10 false recognitions |
| Vietnamese · enrolled voices | **39 / 50 correct · 78%** | Name assignment in a separate test of three enrolled voices |
| Vietnamese · BLE at 1 m | **492 / 500 packets · 98.4%**; median **45.2 ms** | Packet delivery in the BLE test; eight packets unsuccessful |
| Vietnamese · single test sentence | **201 ms** | Time to acknowledgment for “XIN CHAO QUAN” |
| English · optional combined V3 | **0.5749 target macro-F1** | Offline derived holdout: 3,938 clips, including 281 positives and 3,657 hard negatives |
| English · physical V2 display path | P95 **15.139 ms** for FINAL; **8.824 ms** for CED; **9.366 ms** for HELP | Accepted decision/frame to firmware display-call completion; N=30 per path |
| English · finite soak test | **16,449 transitions**, zero monitored failures in **3,600.125 s** | A bounded system test, not field or battery endurance |

**These timings are different parts of the system, not a single sound-to-visible latency.** The English draft reports weak fire recall in optional V3 (**30/121 = 0.2479**); that configuration's aggregate score cannot establish reliable emergency detection.

The English draft excludes its own earlier human-study aggregate because participant-level provenance was unavailable. The 30-person findings above belong to the separate Vietnamese report; they are not retroactively assigned to the English draft's evaluation. [Detailed source and scope map](docs/README_SOURCES.md)

## What we are improving next

![Six-stage development montage from sketch and component checks through assembly, testing, software and the mobile interface](docs/images/readme/development-journey.jpg)

*Development sequence reproduced from the Vietnamese report, Figure 1.*

| Direction | Next engineering question |
| --- | --- |
| **Comfort** | Can weight be balanced across the temples, and can the display position adapt to different wearers? |
| **Understandable alerts** | Which Vietnamese labels help users distinguish events without guessing the source? |
| **Connection resilience** | Can selected sound processing move onto the phone, and can BLE recover smoothly after disconnection? |
| **Easier personalization** | Can people register their own sounds and familiar voices with fewer steps? |
| **Everyday evaluation** | Do captions remain useful in classrooms, family conversations and longer sessions? |
| **Alternative feedback** | Could gentle vibration signal an event while leaving a caption visible? This is future work. |

HearVis remains a **research prototype**. It can miss or mislabel sounds, connectivity can interrupt captions, and urgent alerts can obscure speech. It is not a certified safety or medical device. Voice enrollment requires the speaker's consent; the mobile design sends audio to a server and Vietnamese speech recognition uses an external online service.

## Build and explore

Start with the [developer quick start](docs/DEVELOPER_QUICKSTART.md) for the retained laptop installation, CLI, firmware and test instructions. Those commands were preserved from the previous README and were not revalidated during this report-based rewrite.

| Resource | What you will find |
| --- | --- |
| [Developer quick start](docs/DEVELOPER_QUICKSTART.md) | Installation, laptop commands, firmware builds, tests and third-party notes |
| [Report sources and figure credits](docs/README_SOURCES.md) | Where each claim and visual comes from, and how the report versions differ |
| [Architecture](docs/ARCHITECTURE.md) | Existing repository-level technical documentation |
| [Evaluation](docs/EVALUATION.md) | Existing benchmark methods and evidence records |
| [Personalized recognition](docs/PERSONALIZED_RECOGNITION.md) | Existing sound and voice enrollment documentation |
| [Privacy and limitations](docs/PRIVACY_AND_LIMITATIONS.md) | Existing audio, study and use boundaries |
| [Repository layout](docs/REPOSITORY_LAYOUT.md) | A guide to the source tree |

The linked implementation documents may describe different revisions from the reports. **HearVis** is the public project name; **HearSafe** identifies the laptop prototype in the English draft; **SoundGuard_CED** remains the repository name.

Original project code has no repository-wide license grant in the retained documentation. Third-party software and reference designs retain their own terms; see [component attribution](docs/DEVELOPER_QUICKSTART.md#third-party-components-and-attribution).
