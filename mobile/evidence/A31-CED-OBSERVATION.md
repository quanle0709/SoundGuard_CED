# Samsung A31 CED observation — 2026-11-05

Times below are Asia/Saigon (UTC+07). Real Samsung SM-A315G microphone through
ADB reverse to Windows localhost, CED/VAD models real, Google STT disabled during
these observations. User operated dog/horn playback and confirmed stopping each
and leaving the room quiet. Physical playback onset/offset was not independently
recorded; do not treat these as exact acoustic latency measurements.

Temporary diagnostic launcher recorded the existing `CED window audit` and the
completion of WebSocket environmental-event sends. No threshold, model, pipeline,
APK or TTL was changed. No microphone recording or transcript retained. Screens
were sampled over ADB roughly every 1.1–1.3 seconds and checked with Windows OCR
and visual inspection. Each screenshot has capture-start/end timestamps; app
clear times below are observation bounds, not millisecond render measurements.

| Case | Model/policy and server timeline | Observed phone behavior |
|---|---|---|
| New quiet session | Ready 19:32:50.857. First 20 seconds produced Vehicle 0.6655, Tick-tock 0.5716/0.5820, Vehicle 0.6031; none selected for HUD | No ANIMAL in the 25-second capture; “Chờ âm thanh…” |
| Dog playback | Dog 0.701181 → DOG sent 19:34:35.056. Next window Animal 0.677397 (Dog also 0.675416) → new ANIMAL sent 19:34:40.070 | DOG followed by ANIMAL, matching separate new server events |
| Tail after dog | Vehicle 0.621140 at 19:34:45.020 selects no new HUD label. Existing ANIMAL lease expires; clear sent 19:34:45.555 | Last positive capture starts 19:34:45.343; first negative capture ends 19:34:47.140 |
| Quiet false positive | Window approximately 19:34:54.983–19:34:59.983: Animal 0.532427 exceeds locked HUD threshold 0.52. Fresh ANIMAL sent 19:35:00.093, deadline approximately 19:35:05.562. Vehicle 0.541686 in following window does not renew it. Clear sent 19:35:05.576 | ANIMAL reappears after a blank interval. Last positive capture starts 19:35:04.778; first negative ends 19:35:06.673 |
| Horn regression | Vehicle top-1 0.633616; horn candidate 0.579269 recovered from top-k → HORN sent 19:36:40.130. Toot 0.660000 confirms next window → HORN sent 19:36:45.059. Vehicle next window does not renew; clear sent 19:36:50.561 | HORN observed, then cleared between last positive capture starting 19:36:49.756 and first negative ending 19:36:51.588; no retained HORN over following 20 seconds |

Conclusion: both mechanisms occur. A prior environmental label can remain until
its 5.5-second lease expires, and the model/presentation policy also produces a
fresh false-positive ANIMAL in reported quiet. The observed recurrence is not an
Android stale-event resurrection. The 3–4-second duration originally reported by
the user was not reproduced as an exact duration; observed server leases were
approximately 5.5 seconds.

The false-positive model/policy behavior remains a known limitation. No runtime
fix or threshold adjustment was made: evidence does not establish a UI expiry
bug, and tuning the locked threshold on one room-noise observation could degrade
the existing dog/horn behavior. A future suppression policy needs separate
calibration and held-out quiet/dog/horn evaluation, not a claim of accuracy from
these few trials.

Regression score snapshots are in `tests/mobile/fixtures/a31_ced_observed.json`;
`tests/mobile/test_observed_ced.py` checks DOG, top-k HORN, and ANIMAL expiry without
refresh by background evidence. All three pass. These replay scores through real
policy and EventSink; they do not rerun model inference or measure Android render.

Raw technical diagnostics/screens remain ignored under `mobile/local-data/`:
`ced-observation.jsonl`, `quiet-new`, `dog-then-quiet`, `dog-quiet-confirmed`,
`horn-regression`, `horn-followup`. Credential state is separate and not included.

After testing, the diagnostic backend was stopped and the normal backend restarted
with `HEARVIS_ALLOW_GOOGLE=1`, retaining the same token and localhost:8766. ADB
reverse was restored. Phone mic was stopped; the user must press BẮT ĐẦU to send
their deliberate Vietnamese test utterance. No Google STT success is claimed yet.
