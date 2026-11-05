import base64
import uuid
import pytest
from mobile.server.contract import *
from mobile.server.profiles import Profiles, MobilePriority, migrate, validate


def test_reframe_non_aligned_messages_and_gap():
    s = str(uuid.uuid4()); r = Reframer(s)
    assert r.feed(audio_packet(s, 0, 0, b"\0" * 600)) == []
    assert r.feed(audio_packet(s, 1, 300, b"\0" * 1448)) == [b"\0" * 1024] * 2
    with pytest.raises(ContractError, match="discontinuity"):
        r.feed(audio_packet(s, 3, 1024, b"\0\0"))


def test_old_session_odd_sample_invalid_packet():
    s = str(uuid.uuid4()); r = Reframer(s)
    for packet in [b"bad", audio_packet(str(uuid.uuid4()), 0, 0, b"\0\0"), audio_packet(s,0,0,b"x")]:
        with pytest.raises(ContractError): r.feed(packet)


def test_sg_unicode_crc_and_partial_final_order():
    sink = EventSink(str(uuid.uuid4()), clock=lambda: 10)
    sink.set_partial_subtitle("xin"); sink.set_partial_subtitle("xin chào")
    sink.set_subtitle("Xin chào tiếng Việt"); sink.set_alert_state("SIREN")
    assert [x["kind"] for x in sink.pending] == ["partial_subtitle","subtitle","alert_state"]
    for event in sink.pending:
        raw = base64.b64decode(event["hud"]); validate_sg(raw)
        with pytest.raises(ContractError): validate_sg(raw[:-1] + bytes([raw[-1] ^ 1]))


def test_alert_lease_and_backpressure():
    sink = EventSink(str(uuid.uuid4()), clock=lambda: 10, limit=2)
    sink.set_alert_state("SIREN"); sink.set_alert_state()
    assert sink.pending[-1]["text"] == ""
    with pytest.raises(ContractError): sink.set_subtitle("new")


def test_profile_roundtrip_cas_context_and_floor(tmp_path):
    store = Profiles(tmp_path); p = store.get("demo","default")
    assert migrate(p["legacy"])["legacy"] == p["legacy"]
    p["context_priorities"] = {"indoor":{"dog_barking":4}, "outdoor":{"dog_barking":1}}
    applied = store.apply("demo","default",p,0)
    adapter = MobilePriority(applied)
    assert adapter.get_priority("dog barking","indoor") == 4
    assert adapter.get_priority("dog barking","outdoor") == 1
    with pytest.raises(ValueError, match="conflict"): store.apply("demo","default",p,0)
    applied["context_priorities"]["indoor"]["fire"] = 1
    with pytest.raises(ValueError, match="critical"): validate(applied,"demo")


def test_priority_does_not_bypass_evidence(tmp_path):
    from soundguard.emergency.emergency_system import EmergencySystem
    p = Profiles(tmp_path).get("demo","default")
    p["context_priorities"] = {"indoor":{"dog_barking":4},"outdoor":{"dog_barking":1}}
    adapter = MobilePriority(p)
    outcomes = []
    for context in ("indoor","outdoor"):
        e = EmergencySystem(context=context, priority_provider=adapter.get_priority)
        assert e.process_sound_event("Bark",0.1)["event_state"] == "NO_EVENT"
        e.process_sound_event("Bark",0.9)
        outcomes.append(e.process_sound_event("Bark",0.9)["event_state"])
    assert outcomes == ["EVENT_STARTED", "NO_EVENT"]
