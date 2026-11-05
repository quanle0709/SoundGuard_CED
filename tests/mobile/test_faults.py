import base64
import io
import json
import uuid
from pathlib import Path
import numpy as np
import pytest
import soundfile as sf
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from mobile.server.app import create_app
from mobile.server.contract import EventSink,validate_sg
from mobile.server.profiles import Profiles
from mobile.server.enrollment import Enrollment
from mobile.server.personalized import MobileRecognition
from tests.mobile.test_server import FakeWorker

HELLO={"type":"hello","version":1,"format":{"encoding":"pcm_s16le","rate":16000,"channels":1}}

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv("HEARVIS_TOKEN","t"*32);monkeypatch.setenv("HEARVIS_DATA",str(tmp_path))
    with TestClient(create_app(FakeWorker)) as c:yield c,{"Authorization":"Bearer "+"t"*32}

def test_wrong_token_single_stream_old_control_and_restart(client):
    c,h=client
    with pytest.raises(WebSocketDisconnect):
        with c.websocket_connect("/live"):pass
    for _ in range(2):
        with c.websocket_connect("/live",headers=h) as ws:
            ws.send_json(HELLO);sid=ws.receive_json()["session_id"];ws.receive_json()
            with pytest.raises(WebSocketDisconnect):
                with c.websocket_connect("/live",headers=h):pass
            ws.send_json({"type":"stop","session_id":str(uuid.uuid4())})
            assert ws.receive_json()["code"]=="control_session"

def test_enrollment_auth_quality_path_and_missing_worker(client):
    c,h=client;url="/enrollment/default/voice"
    assert c.get(url).status_code==401
    assert c.post(url,headers=h,json={"display_name":"fixture","consent_acknowledged":False}).status_code==400
    response=c.post(url,headers=h,json={"display_name":"fixture","consent_acknowledged":True})
    entry=response.json()["result"]["id"]
    assert c.post(url+"?op=build&id="+entry,headers=h,content=b"").status_code==503
    assert c.post(url+"?op=sample&id="+entry,headers=h,content=b"not wave").status_code==400
    assert c.post(url+"?op=delete&id=..",headers=h,content=b"").status_code==400
    assert c.post(url+"?op=delete&id="+entry,headers=h,content=b"").status_code==200
    assert c.get(url,headers=h).json()["profiles"]==[]

def test_hud_phrase_uses_existing_codec_and_profile_body_limit(client):
    c,h=client;validate_sg(base64.b64decode(c.get("/hud-test",headers=h).json()["hud"]))
    assert c.put("/profiles/default",headers=h,content=b" "*32769).status_code==413

def test_stable_alert_identity_across_renewal():
    sink=EventSink(str(uuid.uuid4()),clock=lambda:10)
    sink.set_alert_state("",True);first=sink.pending[-1]["alert_id"]
    sink.update();assert sink.pending[-1]["alert_id"]==first
    sink.set_alert_state("SIREN",True);assert sink.pending[-1]["alert_id"]!=first

def test_profile_control_overload_rolls_back_disk(tmp_path,monkeypatch):
    import queue
    class Full(FakeWorker):
        def send(self,c):
            if c["type"]=="profile":raise queue.Full()
            super().send(c)
    monkeypatch.setenv("HEARVIS_TOKEN","t"*32);monkeypatch.setenv("HEARVIS_DATA",str(tmp_path));h={"Authorization":"Bearer "+"t"*32}
    with TestClient(create_app(Full)) as c:
        with c.websocket_connect("/live",headers=h) as ws:
            ws.send_json(HELLO);sid=ws.receive_json()["session_id"];ws.receive_json()
            p=c.get("/profiles/default",headers=h).json();p["context"]="indoor"
            assert c.put("/profiles/default",headers=h,json=p).status_code==409
            saved=c.get("/profiles/default",headers=h).json();assert saved["revision"]==0 and saved["context"]=="neutral"
            ws.send_json({"type":"stop","session_id":sid})

def test_worker_error_closes_epoch_and_next_session_can_start(tmp_path,monkeypatch):
    class Failed(FakeWorker):
        def send(self,c):
            super().send(c)
            if c["type"]=="start":self.events.append({"type":"error","code":"test_failure"})
    monkeypatch.setenv("HEARVIS_TOKEN","t"*32);monkeypatch.setenv("HEARVIS_DATA",str(tmp_path));h={"Authorization":"Bearer "+"t"*32}
    with TestClient(create_app(Failed)) as c:
        for _ in range(2):
            with c.websocket_connect("/live",headers=h) as ws:
                ws.send_json(HELLO);ws.receive_json();ws.receive_json()
                assert ws.receive_json()["code"]=="model_worker_failed"

def test_atomic_enrollment_snapshot_failure_delete_and_stale_result(tmp_path,monkeypatch):
    monkeypatch.setenv("HEARVIS_DATA",str(tmp_path))
    profiles=Profiles(tmp_path/"profiles");p=profiles.get("demo","default");p["familiar_sounds"]=True
    service=Enrollment(tmp_path,"demo",profiles,{},lambda _:True)
    store=service.store("default");entry=store.create("sound","fixture",priority=1)
    for freq in (400,450):
        buf=io.BytesIO();sf.write(buf,np.sin(np.arange(16000)*2*np.pi*freq/16000)*.1,16000,format="WAV",subtype="PCM_16")
        store.add_sample("sound",entry["id"],buf.getvalue())
    store.build("sound",entry["id"],lambda *_:(np.array([1.,0.]),{"model":"TEST DOUBLE"}))
    revision=service.publish("default","sound",entry["id"])
    runtime=MobileRecognition(p)
    assert runtime.sound_enabled and runtime.snapshot_revision==revision
    pointer=runtime.pointer.read_bytes()
    def fail(*_):raise RuntimeError("test build failure")
    with pytest.raises(RuntimeError):store.build("sound",entry["id"],fail)
    assert runtime.pointer.read_bytes()==pointer
    assert not runtime.current({"snapshot_revision":revision-1,"profile_revision":0})
    service.publish("default","sound",entry["id"],True);runtime.reload()
    assert not runtime.sound_enabled
    assert not runtime.current({"snapshot_revision":revision,"profile_revision":0})
    runtime.close()

def test_legacy_context_characterization_and_mobile_difference(tmp_path):
    from personalization.priority_adapter import PriorityAdapter
    from personalization.profile_manager import ProfileManager
    from mobile.server.profiles import MobilePriority
    manager=ProfileManager(tmp_path/"legacy.json");p=Profiles(tmp_path/"mobile").get("demo","default")
    manager.save(p["legacy"]);old=PriorityAdapter(manager)
    assert old.get_priority("dog_barking","indoor")==old.get_priority("dog_barking","outdoor")
    p["context_priorities"]={"indoor":{"dog_barking":4},"outdoor":{"dog_barking":1}}
    assert MobilePriority(p).get_priority("dog_barking","indoor")!=MobilePriority(p).get_priority("dog_barking","outdoor")
