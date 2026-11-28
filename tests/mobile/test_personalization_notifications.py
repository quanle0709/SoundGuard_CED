import io
import time
from types import SimpleNamespace
import numpy as np
from mobile.server.personalized import MobileRecognition
from mobile.server.profiles import Profiles
from mobile.server.runtime import pump_personalized_notifications
from mobile.server.contract import EventSink
from soundguard.speech.live_speech_to_text import TranscriptDisplay


def make_runtime(tmp_path,monkeypatch):
    monkeypatch.setenv('HEARVIS_DATA',str(tmp_path))
    profile=Profiles(tmp_path/'profiles').get('demo','default')
    profile['familiar_voices']=True
    runtime=MobileRecognition(profile)
    runtime.voice_profiles=[dict(id='test',display_name='KNOWN',enabled=True,
                                embedding=np.array([1.,0.]),threshold=.72,margin=.06)]
    runtime.snapshot_revision=1
    return runtime


def test_speaker_notice_does_not_require_any_stt_result(tmp_path,monkeypatch):
    runtime=make_runtime(tmp_path,monkeypatch)
    runtime._embed_samples=lambda *_:(np.array([1.,0.]),{})
    try:
        assert runtime._recognize_voice((time.monotonic(),np.ones(16000)))['accepted']
        sink=EventSink('test')
        pipe=SimpleNamespace(personalized_runtime=runtime,display=TranscriptDisplay(io.StringIO()),
                             active_hud_alert='',clock=lambda:10.,ced_display_ttl_seconds=5.5,hud=sink)
        pump_personalized_notifications(pipe)
        assert [(e['kind'],e['text']) for e in sink.pending]==[('environmental_sound','KNOWN')]
        assert pipe.ced_display_expires_at==15.5
        runtime._recognize_voice((time.monotonic(),np.ones(16000)))
        pump_personalized_notifications(pipe)
        assert len(sink.pending)==1  # Eight-second cooldown, no repeated takeover.
    finally:runtime.close()


def test_unknown_does_not_emit_known_label(tmp_path,monkeypatch):
    runtime=make_runtime(tmp_path,monkeypatch)
    runtime._embed_samples=lambda *_:(np.array([0.,1.]),{})
    try:
        result=runtime._recognize_voice((time.monotonic(),np.ones(16000)))
        assert not result['accepted'] and result['threshold']==.72
        sink=EventSink('test')
        pipe=SimpleNamespace(personalized_runtime=runtime,display=TranscriptDisplay(io.StringIO()),active_hud_alert='',hud=sink)
        pump_personalized_notifications(pipe)
        assert not sink.pending
    finally:runtime.close()


def test_alert_and_changed_revision_block_optional_notice(tmp_path,monkeypatch):
    runtime=make_runtime(tmp_path,monkeypatch)
    runtime._embed_samples=lambda *_:(np.array([1.,0.]),{})
    try:
        sink=EventSink('test');sink.set_alert_state('SIREN')
        before=list(sink.pending)
        runtime._recognize_voice((time.monotonic(),np.ones(16000)))
        pipe=SimpleNamespace(personalized_runtime=runtime,display=TranscriptDisplay(io.StringIO()),active_hud_alert='SIREN',hud=sink)
        pump_personalized_notifications(pipe)
        assert list(sink.pending)==before
        runtime._recognize_voice((time.monotonic(),np.ones(16000)))
        runtime.snapshot_revision+=1
        pipe.active_hud_alert=''
        pump_personalized_notifications(pipe)
        assert list(sink.pending)==before
    finally:runtime.close()
