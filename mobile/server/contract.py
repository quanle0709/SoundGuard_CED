"""Wire v1. Only the existing desktop codec produces SG product frames."""
from __future__ import annotations

import base64
import struct
import time
import uuid
from collections import deque

from soundguard.display.display_transport import encode_hud_frame, crc16_ccitt

VERSION = 1
RATE = 16000
FRAME_SAMPLES = 512
MAX_PCM_BYTES = 8192
# Audio: HV, version, session UUID, packet seq, first PCM sample index, PCM16LE.
AUDIO_HEADER = struct.Struct("<2sB16sIQ")


class ContractError(ValueError):
    pass


def audio_packet(session: str, seq: int, sample: int, pcm: bytes) -> bytes:
    return AUDIO_HEADER.pack(b"HV", VERSION, uuid.UUID(session).bytes, seq, sample) + pcm


class Reframer:
    def __init__(self, session: str):
        self.session = uuid.UUID(session).bytes
        self.seq = 0
        self.sample = 0
        self.pending = bytearray()

    def feed(self, packet: bytes) -> list[bytes]:
        if not AUDIO_HEADER.size < len(packet) <= AUDIO_HEADER.size + MAX_PCM_BYTES:
            raise ContractError("audio_size")
        magic, version, session, seq, sample = AUDIO_HEADER.unpack_from(packet)
        pcm = packet[AUDIO_HEADER.size:]
        if magic != b"HV" or version != VERSION or session != self.session:
            raise ContractError("audio_session_or_version")
        if len(pcm) % 2:
            raise ContractError("partial_pcm_sample")
        if seq != self.seq or sample != self.sample:
            # Discontinuity is fail-closed: caller ends this epoch and resets ALL
            # model/utterance/decision state, never concatenating across the gap.
            raise ContractError("audio_discontinuity")
        self.seq += 1
        self.sample += len(pcm) // 2
        self.pending.extend(pcm)
        result = []
        while len(self.pending) >= 1024:
            result.append(bytes(self.pending[:1024]))
            del self.pending[:1024]
        return result


def validate_sg(frame: bytes) -> None:
    if len(frame) < 8 or frame[:3] != b"SG\x01":
        raise ContractError("sg_header")
    size = int.from_bytes(frame[4:6], "big")
    if size > 1024 or len(frame) != size + 8 or chr(frame[3]) not in "SPCEAKT":
        raise ContractError("sg_size_type")
    if crc16_ccitt(frame[2:-2]) != int.from_bytes(frame[-2:], "big"):
        raise ContractError("sg_crc")
    frame[6:-2].decode("utf-8", errors="strict")


class EventSink:
    """HUDTransport-shaped sink with bounded, expiring, ordered events.

    A full queue is a session fault, never a silent loss of an ALERT clear.
    PARTIAL is coalesced only until the next FINAL/control boundary.
    """
    def __init__(self, session: str, clock=time.monotonic, limit=64):
        self.session, self.clock, self.limit = session, clock, limit
        self.pending = deque()
        self.serial = 0
        self.values = {}
        self.alert = ("", False)
        self.alert_renew_at = 0.0
        self.alert_id = 0
        self.counters = {"C_frames_sent": 0}
        self.revision = 0
        self.utterance = 0
        self.explicit_utterance = False

    def bind_utterance(self, utterance_id):
        if self.utterance != utterance_id:self.revision=0
        self.utterance=utterance_id;self.explicit_utterance=True

    def emit(self, kind: str, payload: str, ttl_ms: int, *, force=False):
        if not force and self.values.get(kind) == payload:
            return
        self.values[kind] = payload
        frame = encode_hud_frame(kind, payload)
        validate_sg(frame)
        if kind == "partial_subtitle" and self.pending and self.pending[-1]["kind"] == kind:
            self.pending.pop()
        if len(self.pending) >= self.limit:
            raise ContractError("downlink_backpressure")
        self.serial += 1
        self.pending.append({
            "type": "hud", "version": VERSION, "session_id": self.session,
            "id": self.serial, "kind": kind, "text": payload,
            "alert_id": self.alert_id,
            "utterance": self.utterance, "revision": self.revision,
            "expires_ms": int(self.clock() * 1000) + ttl_ms,
            "hud": base64.b64encode(frame).decode("ascii"),
        })
        if kind == "environmental_sound":
            self.counters["C_frames_sent"] += 1

    def set_subtitle(self, value):
        if not self.explicit_utterance:self.utterance += bool(value)
        self.revision += 1
        self.emit("subtitle", value, 12000, force=True)

    def set_partial_subtitle(self, value):
        self.revision += 1
        self.emit("partial_subtitle", value, 4000)

    def set_environmental_sound(self, value):
        self.emit("environmental_sound", value, 5500, force=bool(value))

    def set_alert_state(self, event_label="", help_active=False):
        from soundguard.display.display_transport import encode_alert_state_payload
        if self.alert != (event_label, help_active): self.alert_id += 1
        self.alert = (event_label, help_active)
        self.emit("alert_state", encode_alert_state_payload(*self.alert), 2500)

    def set_status(self, value):
        self.emit("status", value, 2500)

    def update(self):
        from soundguard.display.display_transport import encode_alert_state_payload
        if any(self.alert) and self.clock() >= self.alert_renew_at:
            self.emit("alert_state", encode_alert_state_payload(*self.alert), 2500, force=True)
            self.alert_renew_at = self.clock() + 0.8

    def clear(self):
        self.set_alert_state()
        self.set_subtitle("")
        self.set_environmental_sound("")

    def close(self):
        self.clear()
