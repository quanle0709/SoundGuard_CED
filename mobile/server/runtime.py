"""Single warm model process, single active demo session; no audio hardware."""
from __future__ import annotations
import multiprocessing as mp
import json
import os
import queue
import time

from .contract import EventSink
from .profiles import MobilePriority


class QuietDisplay:
    def __init__(self, emit): self.emit = emit
    def show_partial(self, text): pass
    def clear_partial(self): pass
    def print_permanent(self, text):
        # Never log transcripts, raw WAV paths, model exception text or PII.
        if text.startswith("STT ") and "error:" in text:
            self.emit({"type":"status", "stt":"temporarily_unavailable"})


class NetworkStream:
    def __init__(self, **kwargs): self.callback = kwargs["callback"]
    def start(self): pass
    def stop(self): pass
    def close(self): pass


def pump_personalized_notifications(pipe):
    """Mobile speaker labels use the existing C frame, below the ALERT layer."""
    optional=pipe.personalized_runtime
    if optional is None or not hasattr(optional,"drain_voice_notifications"):return
    for observation in optional.drain_observations():
        pipe.display.print_permanent("FAMILIAR audit: "+json.dumps(observation,sort_keys=True))
    for result in optional.drain_voice_notifications():
        if not result.get("accepted") or pipe.active_hud_alert:continue
        label=" ".join(str(result.get("label","")).split())[:32]
        if not label:continue
        pipe.active_ced_display_label=label
        pipe.ced_last_confirmed_at=pipe.clock()
        pipe.ced_display_expires_at=pipe.ced_last_confirmed_at+pipe.ced_display_ttl_seconds
        pipe.hud.set_environmental_sound(label)


def dismiss_alert(pipe, alert_id):
    if type(alert_id) is not int or alert_id!=pipe.hud.alert_id:return False
    pipe.emergency_system.help_active=False
    pipe.emergency_system.help_missing_cycles=0
    pipe.emergency_system.active_sound=None
    pipe.emergency_system.history.clear()
    pipe.active_hud_alert=""
    pipe.hud.set_alert_state()
    return True


def worker_main(inbox, outbox, config, controls):
    # One process owns global VAD/DTLN/CED; never share these between users.
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    os.environ.setdefault("HEARVIS_STT_TIMEOUT", "8")
    import numpy as np
    from soundguard.audio.audio_pipeline import MicrophonePipeline
    from soundguard.detection.sound_classifier import _get_classifier
    from soundguard.speech.voice_activity_detector import _load_vad, reset_streaming_vad
    from soundguard.speech.live_speech_to_text import recognize_snapshot
    from soundguard.emergency.emergency_system import EmergencySystem
    from .personalized import MobileRecognition

    def emit(value): outbox.put_nowait(value)
    pipe = None
    sid = None
    last_stt_failure = -100.0
    latest_alert_id = None
    next_metrics = 0
    max_queue_lag = 0.0

    class NetworkPipeline(MicrophonePipeline):
        def _pump(self):
            super()._pump()
            pump_personalized_notifications(self)

        def _dispatch_event(self,event):
            super()._dispatch_event(event)
            if event.kind=="CED":
                emit({"type":"timing","session_id":sid,"branch":"ced",
                      "arrival_frame_end_to_event_ms":max(0,(time.time()-event.capture_ended_at)*1000)})
        def _dispatch_recognition(self,result):
            self.hud.bind_utterance(result.utterance_id)
            from soundguard.emergency.emergency_system import detect_help_request
            if result.kind=="FINAL" and detect_help_request(result.transcript):
                # A fresh HELP confirmation invalidates a tap sent before it,
                # including when the visible text remains unchanged.
                self.hud.alert_id+=1
            super()._dispatch_recognition(result)
            emit({"type":"timing","session_id":sid,"branch":result.kind.lower(),
                  "arrival_frame_end_to_event_ms":max(0,(time.time()-result.capture_ended_at)*1000),
                  "success":not bool(result.error)})

    def recognize(audio, use_dtln):
        nonlocal last_stt_failure
        if os.environ.get("HEARVIS_ALLOW_GOOGLE") != "1":
            raise RuntimeError("external_stt_not_enabled")
        if time.monotonic() - last_stt_failure < 3:
            raise RuntimeError("stt_backoff")
        try:
            return recognize_snapshot(audio, use_dtln)
        except Exception:
            last_stt_failure = time.monotonic()
            raise RuntimeError("stt_unavailable") from None

    def stop():
        nonlocal pipe, sid
        if pipe:
            # Discard queued audio/jobs at session boundary; don't force a final
            # from private/stale audio after Stop/disconnect.
            for q in (pipe.hub.speech_frames, pipe.hub.ced_frames, pipe.speech.worker.jobs,
                      pipe.ced.inference_queue):
                while True:
                    try: q.get_nowait()
                    except queue.Empty: break
            pipe.speech.stop(); pipe.ced.stop()
            if pipe.familiar_sound:pipe.familiar_sound.stop();pipe.familiar_sound.join()
            if pipe.personalized_runtime:pipe.personalized_runtime.close()
            pipe.speech.join_capture(); pipe.ced.join()
            pipe.speech.stop_recognition(timeout=12)
            if pipe.speech.worker.thread.is_alive() or pipe.ced.inference_thread.is_alive():
                raise RuntimeError("worker_stop_timeout")
            pipe = None
        reset_streaming_vad()
        sid = None

    try:
        _load_vad(); _get_classifier()
        # DTLN is deliberately first loaded on its recognition thread.
        emit({"type":"model_ready", "ced":"ready", "vad":"ready"})
        while True:
            try: command = controls.get_nowait()
            except queue.Empty:
                try: command = inbox.get(timeout=0.015)
                except queue.Empty: command = None
            if command:
                kind = command["type"]
                if kind == "shutdown": stop(); return
                if kind == "stop":
                    if sid is None or command.get("session_id")==sid:
                        stop(); emit({"type":"stopped"})
                    continue
                if kind == "start":
                    stop(); sid = command["session_id"]
                    max_queue_lag=0.0;next_metrics=0
                    sink = EventSink(sid)
                    profile = command["profile"]
                    priority = MobilePriority(profile)
                    personalized=MobileRecognition(profile)
                    pipe = NetworkPipeline(
                        mode="live-stt", emergency_system=EmergencySystem(
                            context=profile["context"], priority_provider=priority.get_priority),
                        use_dtln=config.get("dtln", False), hud=sink,
                        display=QuietDisplay(emit), recognizer=recognize,
                        show_all_detected_sounds_on_hud=True,
                        stream_factory=NetworkStream, queue_seconds=1.0,
                        personalized_runtime=personalized,
                    )
                    # Internal capture queues remain bounded to <=1 second.
                    pipe.hub.ced_frames = queue.Queue(maxsize=31)
                    pipe.ced.frames = pipe.hub.ced_frames
                    pipe.speech.worker.jobs = queue.Queue(maxsize=2)
                    pipe.ced.inference_queue = queue.Queue(maxsize=1)
                    pipe.speech.start(); pipe.ced.start()
                    personalized.start()
                    if pipe.familiar_sound:pipe.familiar_sound.start()
                    sink.clear()
                    from soundguard.display.display_transport import encode_clock_payload
                    sink.emit("clock",encode_clock_payload(time.time(),int(os.environ.get("HEARVIS_UTC_OFFSET_MINUTES","420"))),12000)
                    emit({"type":"active", "session_id":sid, "profile_revision":profile["revision"]})
                elif command.get("session_id") != sid:
                    continue
                elif kind == "audio" and pipe:
                    max_queue_lag=max(max_queue_lag,time.monotonic()-command["received"])
                    if time.monotonic() - command["received"] > 1:
                        raise RuntimeError("audio_queue_lag")
                    samples = np.frombuffer(command["pcm"], dtype="<i2").astype(np.float32) / 32768
                    pipe.hub._callback(samples.reshape(-1,1), 512, None, None)
                    if pipe.hub.dropped_ced_frames or pipe.hub.dropped_speech_frames:
                        raise RuntimeError("audio_overload_resync_required")
                elif kind == "profile" and pipe:
                    priority.profile = command["profile"]
                    pipe.personalized_runtime.apply_profile(priority.profile)
                    pipe.emergency_system.context = priority.profile["context"]
                    # An Apply never retroactively creates an alert; fresh evidence
                    # must pass unchanged recognition thresholds and 2/3 voting.
                    pipe.emergency_system.history.clear()
                    pipe.emergency_system.active_sound = None
                    pipe.hud.set_alert_state("", pipe.emergency_system.help_active)
                    emit({"type":"profile_active", "session_id":sid,
                          "revision":priority.profile["revision"]})
                elif kind == "dismiss" and pipe:
                    # Compare exact current event; a late tap cannot dismiss a new one.
                    if dismiss_alert(pipe,command.get("alert_id")):
                        emit({"type":"dismissed", "session_id":sid})
            if pipe:
                if time.monotonic()>=next_metrics:
                    next_metrics=time.monotonic()+1
                    if pipe.personalized_runtime.reload():
                        emit({"type":"enrollment_active","session_id":sid,"revision":pipe.personalized_runtime.snapshot_revision})
                    from personalization.recognition_model_worker import _memory_bytes
                    rss,peak=_memory_bytes()
                    emit({"type":"metrics","session_id":sid,"model_cpu_seconds":time.process_time(),
                          "model_rss_bytes":rss,"model_peak_rss_bytes":peak,"max_queue_lag_ms":max_queue_lag*1000,
                          "dropped_frames":pipe.hub.dropped_ced_frames+pipe.hub.dropped_speech_frames,
                          "ced_windows_dropped":pipe.ced.windows_dropped,"optional":pipe.personalized_runtime.counters})
                pipe._pump(); pipe.hud.update()
                while pipe.hud.pending:
                    event = pipe.hud.pending.popleft()
                    if event["kind"] == "alert_state": latest_alert_id = event["alert_id"]
                    emit(event)
    except Exception as exc:
        public_codes={"audio_queue_lag","audio_overload_resync_required","worker_stop_timeout","downlink_backpressure"}
        code=str(exc) if str(exc) in public_codes else type(exc).__name__
        try: emit({"type":"error", "code":code})
        except queue.Full: pass
        # Process exits: parent creates a clean warm worker on next admission.
    finally:
        if pipe and pipe.personalized_runtime:
            pipe.personalized_runtime.close()


class ModelWorker:
    def __init__(self, config=None):
        ctx = mp.get_context("spawn")
        self.input = ctx.Queue(maxsize=32)
        self.output = ctx.Queue(maxsize=64)
        self.controls = ctx.Queue(maxsize=8)
        self.process = ctx.Process(target=worker_main, args=(self.input,self.output,config or {},self.controls), daemon=True)
        self.process.start()
        self.ready = False

    def send(self, command):
        (self.input if command["type"]=="audio" else self.controls).put_nowait(command)
    def poll(self):
        values = []
        while True:
            try: value = self.output.get_nowait()
            except queue.Empty: break
            if value["type"] == "model_ready": self.ready = True
            values.append(value)
        return values

    def close(self):
        try: self.send({"type":"shutdown"})
        except queue.Full: pass
        self.process.join(15)
        if self.process.is_alive(): self.process.terminate(); self.process.join(3)
        self.input.cancel_join_thread(); self.output.cancel_join_thread()
        self.input.close(); self.output.close()
        self.controls.cancel_join_thread();self.controls.close()
