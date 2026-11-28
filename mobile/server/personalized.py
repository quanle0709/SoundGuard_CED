"""Mobile-only revision fencing and notification policy over existing recognizers."""
import json
from collections import deque
import os
from pathlib import Path
import threading
import time
import numpy as np
from personalization.runtime import PersonalizedRecognitionRuntime
from personalization.recognition import EmbeddingClient, RecognitionStore, open_set_match, TemporalDecisionGate
from .embedding import MobileEmbeddingClient


class MobileRecognition(PersonalizedRecognitionRuntime):
    def __init__(self,profile):
        self.profile=profile
        self.snapshot_lock=threading.RLock()
        self.snapshot_revision=-1
        self.snapshot_mtime=None
        self.pointer=Path(os.environ.get("HEARVIS_DATA","mobile/local-data"))/"enrollment"/profile["owner"]/profile["profile_id"]/"active.json"
        super().__init__(familiar_sounds=True,familiar_voices=True,
                         store=RecognitionStore(self.pointer.parent/"unused-live-store"),
                         client=MobileEmbeddingClient())
        self.retry_at={"sound":0.,"voice":0.}
        self._observations=deque(maxlen=32)
        self._voice_notifications=deque(maxlen=16)
        self.voice_notification_gate=TemporalDecisionGate(required=1,window=1,cooldown_seconds=8)
        self.reload()

    def reload(self):
        stamp=self.pointer.stat().st_mtime_ns if self.pointer.exists() else None
        if stamp==self.snapshot_mtime:return False
        document=json.loads(self.pointer.read_text("utf-8")) if stamp else {"revision":0,"sound":[],"voice":[]}
        with self.snapshot_lock:
            self.sound_profiles=[dict(x,embedding=np.asarray(x["embedding"],dtype=np.float32)) for x in document["sound"]]
            self.voice_profiles=[dict(x,embedding=np.asarray(x["embedding"],dtype=np.float32)) for x in document["voice"]]
            self.snapshot_revision=document["revision"];self.snapshot_mtime=stamp
            self.sound_gate=TemporalDecisionGate(required=2,window=3,cooldown_seconds=5)
            with self._cache_lock:
                self._voice_cache.clear();self._voice_notifications.clear();self._observations.clear()
                self.voice_notification_gate=TemporalDecisionGate(required=1,window=1,cooldown_seconds=8)
        if self.started:
            if self.sound_enabled:self.client.preload_async("sound")
            if self.voice_enabled:self.client.preload_async("voice")
        return True

    @property
    def sound_enabled(self):return self.profile["familiar_sounds"] and super().sound_enabled
    @property
    def voice_enabled(self):return self.profile["familiar_voices"] and super().voice_enabled

    def _recognize(self,kind,samples):
        captured,samples=samples
        if time.monotonic()-captured>2:return {"accepted":False,"reason":"stale_audio"}
        with self.snapshot_lock:
            revision=self.snapshot_revision
            profile_revision=self.profile["revision"]
            profiles=list(self.sound_profiles if kind=="sound" else self.voice_profiles)
        vector,metadata=self._embed_samples(kind,samples)
        result=open_set_match(vector,profiles)
        with self.snapshot_lock:
            if revision!=self.snapshot_revision:return {"accepted":False,"reason":"stale_revision"}
            if time.monotonic()-captured>2:return {"accepted":False,"reason":"slow_worker"}
            if kind=="sound":result=self.sound_gate.apply(result)
            return dict(result,model=metadata,snapshot_revision=revision,profile_revision=profile_revision)

    def apply_profile(self,profile):
        with self.snapshot_lock:
            self.profile=profile
            self.sound_gate=TemporalDecisionGate(required=2,window=3,cooldown_seconds=5)
            with self._cache_lock:
                self._voice_cache.clear();self._voice_notifications.clear();self._observations.clear()
                self.voice_notification_gate=TemporalDecisionGate(required=1,window=1,cooldown_seconds=8)
        if self.sound_enabled:self.client.preload_async("sound")
        if self.voice_enabled:self.client.preload_async("voice")

    def _observe(self,kind,result):
        fields=("accepted","label","profile_id","score","threshold","margin","margin_required","reason","snapshot_revision","profile_revision")
        record={key:result.get(key) for key in fields}
        record.update(kind=kind,monotonic=time.monotonic())
        with self._cache_lock:self._observations.append(record)

    def _recognize_sound(self,samples):
        result=self._recognize("sound",samples)
        self._observe("sound",result)
        return result

    def _recognize_voice(self,samples):
        result=self._recognize("voice",samples)
        self._observe("voice",result)
        # A speaker decision must not depend on Google returning Vietnamese text.
        # Retain the original result for the existing caption-prefix consumer.
        with self._cache_lock:self._voice_notifications.append(result)
        return result

    def drain_observations(self):
        with self._cache_lock:
            values=list(self._observations);self._observations.clear()
        return values

    def drain_voice_notifications(self):
        with self._cache_lock:
            values=list(self._voice_notifications);self._voice_notifications.clear()
        return [self.voice_notification_gate.apply(r) for r in values
                if self.voice_enabled and self.current(r)]

    def worker_ready(self,kind):
        state=self.client.status(kind)["status"]
        if state=="ready":return True
        if state in ("idle","failed") and time.monotonic()>=self.retry_at[kind]:
            self.retry_at[kind]=time.monotonic()+10
            self.client.preload_async(kind)
        return False

    def submit_sound(self,samples,key=None):
        if not self.sound_enabled or not self.worker_ready("sound"):return False
        return self.sound_worker.submit(key or str(time.time_ns()),(time.monotonic(),np.asarray(samples).copy()))

    def submit_voice(self,utterance_id,samples):
        if not self.voice_enabled or not self.worker_ready("voice"):return False
        return self.voice_worker.submit(str(utterance_id),(time.monotonic(),np.asarray(samples).copy()))

    def current(self,result):
        return result and result.get("snapshot_revision")==self.snapshot_revision and result.get("profile_revision")==self.profile["revision"]

    def drain_sound_results(self):
        # Named policy familiar-notification-v1: 1/2 silent, 3/4/5 CED label only.
        # No familiar result enters EmergencySystem or promotes a CRITICAL alert.
        return [r for r in super().drain_sound_results() if self.sound_enabled and self.current(r) and int(r.get("priority",3))>=3]

    def take_voice_result(self,utterance_id,timeout=0):
        result=super().take_voice_result(utterance_id,timeout)
        return result if self.voice_enabled and self.current(result) else None

    def close(self):
        # Kill owned optional subprocesses first so join never waits on a hung
        # embedding read; no orphan is left when the model epoch is shut down.
        for kind in ("sound","voice"):self.client._close_kind(kind)
        super().close()
