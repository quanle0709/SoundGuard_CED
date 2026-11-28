# Mobile transport v1

Single authenticated demo owner; owner comes from server configuration, not client
JSON. `Authorization: Bearer <token>` on every HTTP request and WS upgrade; token
minimum24 characters. One stream; a concurrent admission gets4429, bad auth4401.
Token is encrypted with Android Keystore AES-GCM, absent from APK and logs.

Client connects `/live`, sends JSON:

```json
{"type":"hello","version":1,"profile_id":"default","format":{"encoding":"pcm_s16le","rate":16000,"channels":1}}
```

Server replies ready(version, session_id UUID, server_ms monotonic, full profile,
max_pcm_bytes8192), then active(profile_revision). Models warm before ready.
Control messages stop/ping/dismiss must carry this session_id. Dismiss carries
alert_id, a generation distinct from renewed event id. Pong provides server_ms.

Binary audio header, little endian except UUID standard network byte order:

| Offset | Bytes | Meaning |
|---|---:|---|
|0|2|ASCII HV|
|2|1|version1|
|3|16|UUID bytes|
|19|4|uint32 sequence, starts0|
|23|8|uint64 first sample index, starts0|
|31|2..8192|PCM signed16LE, mono16k; even byte count|

Server reframes across arbitrary message boundaries to512 samples (32ms). Any
gap, duplicate, wrong epoch, odd PCM sample or malformed format ends the epoch.
No concatenation over loss. VAD state, CED/voting/history and all old results are
discarded before a new epoch. WAV clients pace by sample index, never burst a file.

HUD event JSON: type=hud, version1, session_id, increasing id, kind, text,
utterance, revision, alert_id, expires_ms, hud(base64 existing SG codec output).
SG bytes are `SG`, v1, type, payload length uint16BE, UTF8, CRC16-CCITT over
version through payload, CRC16BE. Only backend encodes SG. Kotlin only validates
and encapsulates. SPCEAKT are product types; B remains USB benchmark-only.

PARTIAL coalesces only while consecutive before FINAL/control. Event id order and
session dedup are mandatory; FINAL and clear are never silently coalesced away.
Subtitle utterance ids bind to the original recognition job. No transcript/WAV
logging by default. Fixed phrase exists only at explicit authenticated `/hud-test`.

TTL policy mobile-lease-v1: FINAL12s, PARTIAL4s, CED5.5s, alert2.5s renewed every0.8s,
status2.5s. Empty payload clears. This is transport freshness; it does not alter
CED5s windows, thresholds, voting2/3, HELP/cooldown or alert priority.
The app pings immediately after ready. Mapping local_deadline = expires_ms +
(local_ping_send_ms - server_pong_ms) is conservative by response travel time.
The first mapping uses hello-send and may discard initial stale state while warming.
No subtraction of unrelated monotonic clocks without mapping. Phone UI and BLE
queue expire independently; old events are never replayed on reconnection.

Limits: WebSocket max16KiB/queue4/compression off; PCM max8KiB; audio inbox32×512;
control inbox8; raw speech/CED queues31 frames; speech jobs2; CED inference queue1;
event output64. Audio lag>1s or queue overflow ends/resets the epoch. Android
OkHttp send queue limit32KB plus one frame; audio never waits for BLE. Android BLE
queue16 records/8KiB; firmware callback queue16×244 bytes. Overload is explicit
failure/resync, not tens of seconds of stale audio. Optional recognition queues2,
results4, age gate2s; readiness includes preprocessing warm-up, bounded90s.

BLE service `8f730001-9d3a-4d79-8bc4-6f1d4556a001`;
write characteristic same UUID with `0002`, read/notify status with `0003`.
Bond + MITM passkey displayed on OLED. First enrollment60s after boot, later only
the bonded device. BOOT(GPIO9) held3s while running clears bonds for60s enrollment.

BLE record: `HB`, version1, uint32LE phone-local record id, uint16LE TTLms,
uint16LE SG length, original SG bytes. Header11 bytes, max1043 bytes. Record ids
reset only on BLE reconnect; server event id remains separate. Standard ATT WRITE
with response, **one outstanding GATT request**, chunks min(MTU−3,244); works at
MTU23 (20 bytes). Notifications enabled before MTU negotiation/writes. Partial
frame idle>1s is discarded; complete SG/length/CRC validated before product parser.
Disconnect resets parser, buffers and HUD leases. Callbacks enqueue only; loop renders.
Firmware lease starts at arrival of first fragment (own millis clock), includes
assembly time, and never extends during assembly. It does not claim exact clock
sync with Android; the final BLE propagation interval is a physical-test uncertainty.

After parser returns: `R:<record id>` only when OLED display commit counter advanced;
`A:<record id>` if accepted without new display commit, e.g. FINAL behind an alert.
R is a software display completion proxy, not proof of visible pixels. Android
send-to-R uses one elapsedRealtime clock. Alert expires/clears before subtitle/CED
lease checks, so old expired subtitles are cleared too. Original HUD retains page,
clock and valid FINAL resume behavior. USB parser receives bytes only when BLE
does not own the display; switches discard old partial records.

Profiles `/profiles/{id}` GET/PUT: schema1, owner, profile_id, revision CAS, context,
legacy JSON (preserved roundtrip), context_priorities, familiar_sounds/voices flags.
Atomic replace+fsync; queue refusal rolls persisted revision back. HTTP acknowledges
saved revision; only WS profile_active confirms the running revision. Apply clears
old sound voting/active state, preserves HELP, and cannot manufacture new evidence.

Enrollment `/enrollment/{profile}/{sound|voice}` GET and POST `?op=`
create/sample/build/test/update/delete; UUID id for mutations. Sample/test body is
WAV PCM16 mono16k, max900000 bytes, validated duration/RMS/clipping by the existing
store. Create needs explicit consent true. No caller-supplied file path. Test rejects
an exact enrolled take. Build atomically publishes a snapshot only on success;
draft changes do not replace a good active prototype. Atomic snapshot revision
is polled once per second, clears caches/gates; stale worker results are rejected.
No threshold editing endpoint in mobile. Delete removes raw/prototype and active
snapshot entry. Active sound policy1/2 muted,3/4/5 CED notification only.

`contracts/golden.properties` is a shared Python/Kotlin byte fixture. Test doubles
are in tests only; there is no public echo/mock STT mode. Metrics exclude content:
branch event timing, queue/drop counters, model CPU and RSS. VAD/CED operate on real
replay data; Google calls require explicit HEARVIS_ALLOW_GOOGLE=1.
