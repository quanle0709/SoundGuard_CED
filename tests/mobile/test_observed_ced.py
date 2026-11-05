"""Replay observed scores through real HUD policy; no model-accuracy claim."""
import io
import json
from pathlib import Path

import pytest

from mobile.server.contract import EventSink
from soundguard.audio.audio_pipeline import MicrophonePipeline
from soundguard.emergency.emergency_system import EmergencySystem
from soundguard.speech.live_speech_to_text import TranscriptDisplay

CASES = json.loads((Path(__file__).parent / 'fixtures/a31_ced_observed.json').read_text())['cases']

def pipeline():
    now = [100.0]
    clock = lambda: now[0]
    sink = EventSink('observation-test', clock=clock)
    pipe = MicrophonePipeline(mode='live-stt', emergency_system=EmergencySystem(),
        display=TranscriptDisplay(io.StringIO()), hud=sink,
        show_all_detected_sounds_on_hud=True, clock=clock)
    return pipe, sink, now

@pytest.mark.parametrize('case,label', [('dog','DOG'), ('horn','HORN')])
def test_observed_dog_and_horn_reach_mobile_hud(case, label):
    pipe, sink, _ = pipeline()
    pipe._update_ced_display(CASES[case], {'event_state':'NO_EVENT'})
    assert sink.pending[-1]['text'] == label
    assert sink.pending[-1]['expires_ms'] == 105500

def test_quiet_false_positive_is_new_evidence_then_expires_without_refresh():
    pipe, sink, now = pipeline()
    # Characterizes the known false positive; deliberately does not tune the
    # calibrated threshold using this one observed room-noise sample.
    pipe._update_ced_display(CASES['quiet_animal'], {'event_state':'NO_EVENT'})
    assert sink.pending[-1]['text'] == 'ANIMAL'
    first_id = sink.pending[-1]['id']
    now[0] = 105.0
    pipe._update_ced_display(CASES['background_after_animal'], {'event_state':'NO_EVENT'})
    assert sink.pending[-1]['id'] == first_id  # background does not renew lease
    assert pipe.active_ced_display_label == 'ANIMAL'
    now[0] = 105.51
    pipe._expire_ced_display_if_needed()
    assert sink.pending[-1]['text'] == ''
    assert pipe.active_ced_display_label == ''
