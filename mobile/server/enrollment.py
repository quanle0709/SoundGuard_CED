"""Authenticated adapter over the existing store; immutable built snapshots.

Raw recordings are kept in the owner's draft store. A failed build never changes
the active snapshot. Each mutation is serialized; live workers only read snapshots.
"""
from __future__ import annotations
import asyncio
import json
import os
from pathlib import Path
import uuid
import wave
from starlette.responses import JSONResponse
from personalization.recognition import RecognitionStore, EmbeddingClient, ModelUnavailable
from .profiles import identifier
from .embedding import MobileEmbeddingClient


class Enrollment:
    def __init__(self, root, owner, profiles, state, auth):
        self.root=Path(root)/"enrollment"/owner
        self.owner,self.profiles,self.state,self.auth=owner,profiles,state,auth
        self.lock=asyncio.Lock()
        self.client=MobileEmbeddingClient()

    def store(self,pid): return RecognitionStore(self.root/identifier(pid)/"draft")

    def publish(self,pid,kind,entry_id=None,delete=False):
        root=self.root/pid
        pointer=root/"active.json"
        previous=json.loads(pointer.read_text("utf-8")) if pointer.exists() else {"revision":0,"sound":[],"voice":[]}
        updated=dict(previous);updated["revision"]+=1
        # Only replace the requested profile; unrelated unfinished drafts never
        # remove a known-good live prototype.
        items=[x for x in previous[kind] if x["id"]!=entry_id]
        if not delete:
            for item in self.store(pid).matcher_profiles(kind):
                if item["id"]==entry_id:
                    value=dict(item);value["embedding"]=item["embedding"].tolist();items.append(value)
        updated[kind]=items
        root.mkdir(parents=True,exist_ok=True)
        temp=pointer.with_suffix(".tmp")
        with temp.open("w",encoding="utf-8") as stream:
            json.dump(updated,stream,ensure_ascii=False);stream.flush();os.fsync(stream.fileno())
        os.replace(temp,pointer)
        # The live process polls this small atomic pointer at safe pump boundaries.
        return updated["revision"]

    async def route(self,request):
        if not self.auth(request.headers):return JSONResponse({"error":"unauthorized"},401)
        try:
            pid=identifier(request.path_params["profile_id"])
            kind=request.path_params["kind"]
            if kind not in ("sound","voice"):raise ValueError("kind")
            store=self.store(pid)
            if request.method=="GET":
                return JSONResponse({"profiles":store.list(kind),"model":self.client.status(kind),
                                     "available":self.client.python_path.is_file(),"minimum_samples":2 if kind=="sound" else 3})
            raw=bytearray()
            async for chunk in request.stream():
                raw.extend(chunk)
                if len(raw)>900000:return JSONResponse({"error":"upload_too_large"},413)
            operation=request.query_params.get("op","create")
            entry_id=request.query_params.get("id")
            if entry_id is not None:entry_id=str(uuid.UUID(entry_id))
            if self.lock.locked():return JSONResponse({"error":"enrollment_busy"},409)
            async with self.lock:
                if operation in ("sample","test"):
                    # Strict mobile format before the existing quality validator.
                    import io
                    with wave.open(io.BytesIO(raw),"rb") as wav:
                        if (wav.getframerate(),wav.getnchannels(),wav.getsampwidth())!=(16000,1,2):raise ValueError("audio_format")
                    if operation=="sample":result=await asyncio.to_thread(store.add_sample,kind,entry_id,bytes(raw))
                    else:
                        if not self.client.python_path.is_file():raise ModelUnavailable("worker_missing")
                        # Test requires a distinct take, never an enrollment sample.
                        import hashlib
                        if any(s["sha256"]==hashlib.sha256(raw).hexdigest() for p in store.list(kind) for s in p["samples"]):raise ValueError("test_must_be_separate_take")
                        result=await asyncio.to_thread(store.test,kind,bytes(raw),self.client.embed)
                elif operation=="build":
                    if not self.client.python_path.is_file():raise ModelUnavailable("worker_missing")
                    result=await asyncio.to_thread(store.build,kind,entry_id,self.client.embed)
                    result["active_revision"]=self.publish(pid,kind,entry_id)
                elif operation=="delete":
                    # Existing store validates UUID and confines paths to this owner.
                    result=await asyncio.to_thread(store.delete,kind,entry_id)
                    result["active_revision"]=self.publish(pid,kind,entry_id,True)
                elif operation=="update":
                    body=json.loads(raw)
                    if set(body)-{"enabled","priority","display_name"}:raise ValueError("update_fields")
                    if "enabled" in body and type(body["enabled"]) is not bool:raise ValueError("enabled")
                    result=store.update(kind,entry_id,body)
                    result["active_revision"]=self.publish(pid,kind,entry_id,not result["enabled"])
                elif operation=="create":
                    body=json.loads(raw)
                    if set(body)-{"display_name","consent_acknowledged","priority"}:raise ValueError("create_fields")
                    if body.get("consent_acknowledged") is not True:raise ValueError("consent_required")
                    result=store.create(kind,**body)
                else:raise ValueError("operation")
                return JSONResponse({"result":result})
        except ModelUnavailable:return JSONResponse({"error":"optional_worker_unavailable","v2_continues":True},503)
        except (ValueError,KeyError,TypeError,EOFError,wave.Error):return JSONResponse({"error":"invalid_enrollment_or_audio"},400)

    async def close(self):await asyncio.to_thread(self.client.close)
