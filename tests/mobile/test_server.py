import time
from starlette.testclient import TestClient
from mobile.server.app import create_app
from mobile.server.contract import EventSink, audio_packet


class FakeWorker:
    """Explicit test double only. No public server mock mode exists."""
    def __init__(self, config):
        self.ready=True; self.process=self; self.events=[];self.frames=0
    def is_alive(self): return True
    def close(self): pass
    def send(self, c):
        if c["type"] == "start":
            self.sid=c["session_id"]
            self.events.append({"type":"active","session_id":self.sid,"profile_revision":0})
        elif c["type"] == "profile":
            self.events.append({"type":"profile_active","session_id":self.sid,"revision":c["profile"]["revision"]})
        elif c["type"] == "audio":
            self.frames+=1
            if self.frames == 2:
                s=EventSink(self.sid);s.set_subtitle("TEST FIXTURE ONLY")
                self.events.extend(s.pending)
        elif c["type"] == "stop": self.events.append({"type":"stopped"})
    def poll(self): values,self.events=self.events,[];return values


def test_authenticated_audio_and_session_fencing(tmp_path,monkeypatch):
    monkeypatch.setenv("HEARVIS_TOKEN","x"*32);monkeypatch.setenv("HEARVIS_DATA",str(tmp_path))
    headers={"Authorization":"Bearer "+"x"*32}
    with TestClient(create_app(FakeWorker)) as client:
        assert client.get("/health").status_code==401
        assert client.get("/health",headers=headers).json()["ready"]
        with client.websocket_connect("/live",headers=headers) as ws:
            ws.send_json({"type":"hello","version":1,"format":{"encoding":"pcm_s16le","rate":16000,"channels":1}})
            ready=ws.receive_json();sid=ready["session_id"]
            assert ws.receive_json()["type"]=="active"
            ws.send_bytes(audio_packet(sid,0,0,bytes(2048)))
            assert ws.receive_json()["kind"]=="subtitle"
            p=client.get("/profiles/default",headers=headers).json();p["context"]="indoor"
            assert client.put("/profiles/default",headers=headers,json=p).status_code==200
            assert ws.receive_json()=={"type":"profile_active","session_id":sid,"revision":1}
            ws.send_bytes(audio_packet(sid,3,1024,bytes(1024)))
            assert ws.receive_json()["code"]=="audio_discontinuity"


def test_invalid_format_and_owner_isolation(tmp_path,monkeypatch):
    monkeypatch.setenv("HEARVIS_TOKEN","x"*32);monkeypatch.setenv("HEARVIS_DATA",str(tmp_path))
    headers={"Authorization":"Bearer "+"x"*32}
    with TestClient(create_app(FakeWorker)) as client:
        p=client.get("/profiles/default",headers=headers).json();p["owner"]="someone_else"
        assert client.put("/profiles/default",headers=headers,json=p).status_code==409
        with client.websocket_connect("/live",headers=headers) as ws:
            ws.send_json({"type":"hello","version":99})
            assert ws.receive_json()["code"]=="hello_format"
