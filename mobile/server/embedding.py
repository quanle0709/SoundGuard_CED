"""Warm preprocessing as well as weights before advertising optional readiness."""
import os
from pathlib import Path
import tempfile
import numpy as np
import soundfile as sf
from personalization.recognition import EmbeddingClient,ModelUnavailable

class MobileEmbeddingClient(EmbeddingClient):
    def __init__(self):
        os.environ.setdefault("SOUNDGUARD_WORKER_TEMP",str(Path(tempfile.gettempdir())/"hearvis-optional"))
        os.environ.setdefault("NUMBA_CACHE_DIR",str(Path(tempfile.gettempdir())/"hearvis-numba"))
        super().__init__(timeout_seconds=90)

    def _perform_preload(self,kind):
        self._set_state(kind,"loading")
        try:
            with self._kind_locks[kind]:
                self._request(kind,{"action":"preload"})
                # Anonymous silence only warms librosa/numba/model execution; it
                # never becomes enrollment audio or an emitted recognition event.
                with tempfile.TemporaryDirectory() as folder:
                    path=Path(folder)/"warm.wav";sf.write(path,np.zeros(48000,dtype=np.float32),16000,subtype="PCM_16")
                    result=self._request(kind,{"action":"embed","audio_path":str(path.resolve())})
            metadata=dict(result["metadata"]);metadata["preprocessing_warm"]=True
            self._set_state(kind,"ready",metadata=metadata)
            return metadata
        except Exception as exc:
            self._close_kind(kind);self._set_state(kind,"failed",error=type(exc).__name__)
            raise ModelUnavailable("optional_warmup_failed") from None

    def embed(self,kind,path):
        if self.status(kind)["status"] in ("idle","failed"):self._perform_preload(kind)
        return super().embed(kind,path)

    def _start(self,kind):
        with self._process_lock:
            if self._closing:raise ModelUnavailable("client_closed")
            return super()._start(kind)

    def close(self):
        with self._process_lock:self._closing=True
        for kind in ("sound","voice"):self._close_kind(kind)
        super().close()
