"""Characterize audit findings and mobile-only fixes; no cloud/model doubles in app."""
import io
import queue
import time
import threading
import numpy as np
from personalization.runtime import PersonalizedRecognitionRuntime
from personalization.profile_manager import ProfileManager
from personalization.priority_adapter import PriorityAdapter
from mobile.server.profiles import Profiles
from mobile.server.personalized import MobileRecognition
from mobile.server.contract import EventSink
from soundguard.audio.audio_pipeline import MicrophonePipeline
from soundguard.emergency.emergency_system import EmergencySystem
from soundguard.speech.live_speech_to_text import TranscriptDisplay,RecognitionResult


def test_apply_file_alone_does_not_activate_cli_priority(tmp_path,monkeypatch):
    import soundguard.app as app
    monkeypatch.setattr("sys.argv",["app.py","--live-stt"])
    assert not app.parse_args().personalized_alerts
    path=tmp_path/"selected.json";manager=ProfileManager(path)
    legacy=Profiles(tmp_path/"mobile").get("demo","default")["legacy"]
    legacy["priority_profile"]["vehicle_horn"]=5
    manager.save(legacy)
    assert EmergencySystem(decision_mode="single_shot").process_sound_event("Car horn",.99)["alert_level"]=="MEDIUM"
    assert EmergencySystem(decision_mode="single_shot",priority_provider=PriorityAdapter(manager).get_priority).process_sound_event("Car horn",.99)["alert_level"]=="CRITICAL"
    assert PriorityAdapter(ProfileManager(tmp_path/"other.json")).get_priority("vehicle_horn")==3


def test_legacy_prototypes_are_snapshotted_and_preload_is_async():
    class Store:
        rows=[]
        def matcher_profiles(self,kind):return list(self.rows)
    class Client:
        calls=[]
        def preload_async(self,kind):self.calls.append(kind)
        def close(self):pass
    store=Store();client=Client()
    runtime=PersonalizedRecognitionRuntime(familiar_sounds=True,store=store,client=client)
    store.rows=[{"id":"later"}]
    assert not runtime.sound_enabled
    runtime.close()
    runtime=PersonalizedRecognitionRuntime(familiar_sounds=True,store=store,client=client)
    assert runtime.sound_enabled
    runtime.start();assert client.calls==["sound"];runtime.close()


def test_legacy_familiar_priority_is_not_checked_by_hud_pump():
    class Runtime:
        familiar_sounds=False
        sound_enabled=False
        def submit_voice(self,*_):return False
        def drain_sound_results(self):return [{"accepted":True,"label":"TEST","priority":1,"score":.99}]
    sink=EventSink("test")
    p=MicrophonePipeline(mode="live-stt",emergency_system=EmergencySystem(),hud=sink,
                         personalized_runtime=Runtime(),display=TranscriptDisplay(io.StringIO()))
    p._pump()
    assert any(e["text"]=="TEST" for e in sink.pending)


def test_mobile_familiar_policy_stale_revision_unknown_and_slow(tmp_path,monkeypatch):
    monkeypatch.setenv("HEARVIS_DATA",str(tmp_path))
    p=Profiles(tmp_path/"profiles").get("demo","default");p["familiar_sounds"]=True
    r=MobileRecognition(p);r.sound_profiles=[{"id":"x","display_name":"TEST","embedding":np.array([1.,0.]),"enabled":True,"priority":5}];r.snapshot_revision=1
    r._embed_samples=lambda *_:(np.array([0.,1.]),{})
    assert not r._recognize_sound((time.monotonic(),np.ones(16000)))["accepted"]
    assert r._recognize_sound((time.monotonic()-3,np.ones(16000)))["reason"]=="stale_audio"
    from types import SimpleNamespace
    def result(priority,revision):return SimpleNamespace(key="1",result={"accepted":True,"priority":priority,"snapshot_revision":revision,"profile_revision":0})
    r.sound_worker.results.put(result(1,1));r.sound_worker.results.put(result(5,0));r.sound_worker.results.put(result(3,1))
    accepted=r.drain_sound_results();assert len(accepted)==1 and accepted[0]["priority"]==3
    r.close()


def test_help_silence_partial_final_identity_and_explicit_clear():
    sink=EventSink("test")
    system=EmergencySystem()
    pipeline=MicrophonePipeline(mode="live-stt",emergency_system=system,hud=sink,display=TranscriptDisplay(io.StringIO()))
    sink.bind_utterance(17)
    pipeline._dispatch_recognition(RecognitionResult("PARTIAL",17,"giúp",event_sequence=1))
    pipeline._dispatch_recognition(RecognitionResult("FINAL",17,"giúp tôi",event_sequence=2))
    assert system.help_active
    for _ in range(5):pipeline._pump()
    assert system.help_active # No invented FINAL just because the user is silent.
    speech=[e for e in sink.pending if e["kind"] in ("partial_subtitle","subtitle") and e["text"]]
    assert {e["utterance"] for e in speech}=={17}
    assert speech[-1]["revision"]>speech[0]["revision"]
    from mobile.server.runtime import dismiss_alert
    old=sink.alert_id;sink.alert_id+=1
    assert not dismiss_alert(pipeline,old) and system.help_active
    assert dismiss_alert(pipeline,sink.alert_id) and not system.help_active
    pipeline._pump();assert not system.help_active
