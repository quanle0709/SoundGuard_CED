from __future__ import annotations
import asyncio
import hmac
import json
import os
import queue
import time
import uuid
import base64
from contextlib import asynccontextmanager
from pathlib import Path

from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route, WebSocketRoute
from starlette.websockets import WebSocketDisconnect

from .contract import Reframer, ContractError, EventSink
from .profiles import Profiles, identifier
from .runtime import ModelWorker
from .enrollment import Enrollment
from soundguard.display.display_transport import encode_hud_frame


def create_app(worker_factory=ModelWorker):
    token = os.environ.get("HEARVIS_TOKEN", "")
    owner = identifier(os.environ.get("HEARVIS_OWNER", "demo"))
    profiles = Profiles(Path(os.environ.get("HEARVIS_DATA", "mobile/local-data")) / "profiles")
    state = {"worker":None, "active":None, "profile_id":None, "revision":None}
    lock = asyncio.Lock()
    def authorized(headers):
        return len(token) >= 24 and hmac.compare_digest(headers.get("authorization", ""), "Bearer " + token)
    enrollment=Enrollment(profiles.root.parent,owner,profiles,state,authorized)

    @asynccontextmanager
    async def lifespan(app):
        if len(token) < 24: raise RuntimeError("HEARVIS_TOKEN must contain at least 24 characters")
        state["worker"] = worker_factory({"dtln":os.environ.get("HEARVIS_DTLN") == "1"})
        yield
        await asyncio.to_thread(state["worker"].close)
        await enrollment.close()

    async def health(request):
        if not authorized(request.headers): return JSONResponse({"error":"unauthorized"},401)
        w = state["worker"]
        if not state["active"]: w.poll()
        return JSONResponse({"ready":w.ready and w.process.is_alive(), "busy":bool(state["active"]),
                             "version":1, "profile_revision":state["revision"]})

    async def profile(request):
        if not authorized(request.headers): return JSONResponse({"error":"unauthorized"},401)
        try:
            pid = identifier(request.path_params["profile_id"])
            async with lock:
                if request.method == "GET": return JSONResponse(profiles.get(owner,pid))
                body = bytearray()
                async for chunk in request.stream():
                    body.extend(chunk)
                    if len(body) > 32768: return JSONResponse({"error":"too_large"},413)
                p = json.loads(body)
                previous=profiles.get(owner,pid)
                updated = profiles.apply(owner,pid,p,p["revision"])
                target_active=state["active"] and state["profile_id"] == pid
                if target_active:
                    try:state["worker"].send({"type":"profile", "session_id":state["active"], "profile":updated})
                    except queue.Full:
                        profiles.write(owner,pid,previous)
                        raise
                return JSONResponse({"profile":updated, "active_revision":state["revision"],
                                     "activation":"await_profile_active_event" if target_active else "next_session"})
        except (ValueError,KeyError,TypeError,queue.Full): return JSONResponse({"error":"invalid_profile_or_revision_conflict"},409)

    async def hud_test(request):
        if not authorized(request.headers): return JSONResponse({"error":"unauthorized"},401)
        return JSONResponse({"hud":base64.b64encode(encode_hud_frame("subtitle","Xin chào, đây là kính HearVis.")).decode(),"ttl_ms":8000})

    async def live(ws):
        if not authorized(ws.headers): await ws.close(code=4401); return
        if state["active"]: await ws.close(code=4429); return
        sid = str(uuid.uuid4())
        # Reserve before the first await: two simultaneous upgrades cannot both
        # observe an empty demo slot.
        state["active"] = sid
        w = state["worker"]
        receiver = None
        last_id = 0
        try:
            await ws.accept()
            hello = await asyncio.wait_for(ws.receive_json(),10)
            if (not isinstance(hello,dict) or hello.get("type") != "hello" or type(hello.get("version")) is not int or hello.get("version") != 1 or
                hello.get("format") != {"encoding":"pcm_s16le","rate":16000,"channels":1}):
                raise ContractError("hello_format")
            pid = identifier(hello.get("profile_id", "default"))
            profile_data = profiles.get(owner,pid)
            state["profile_id"] = pid
            deadline = time.monotonic() + 90
            while not w.ready:
                w.poll()
                if not w.process.is_alive() or time.monotonic() > deadline: raise ContractError("model_unavailable")
                await asyncio.sleep(.05)
            await ws.send_json({"type":"ready", "version":1, "session_id":sid,
                                "server_ms":int(time.monotonic()*1000), "profile":profile_data,
                                "max_pcm_bytes":8192})
            w.send({"type":"start","session_id":sid,"profile":profile_data})
            reframe = Reframer(sid)
            last_audio = time.monotonic()
            receiver = asyncio.create_task(ws.receive())
            while True:
                done,_ = await asyncio.wait([receiver],timeout=.02)
                if done:
                    msg = receiver.result()
                    if msg["type"] == "websocket.disconnect": break
                    if msg.get("bytes") is not None:
                        for pcm in reframe.feed(msg["bytes"]):
                            w.send({"type":"audio","session_id":sid,"pcm":pcm,"received":time.monotonic()})
                        last_audio = time.monotonic()
                    else:
                        text = msg.get("text", "")
                        if len(text) > 4096: raise ContractError("control_size")
                        control = json.loads(text)
                        if not isinstance(control,dict):raise ContractError("control_format")
                        if control.get("session_id") != sid: raise ContractError("control_session")
                        if control.get("type") == "stop": break
                        elif control.get("type") == "dismiss":
                            w.send({"type":"dismiss","session_id":sid,"alert_id":control.get("alert_id")})
                        elif control.get("type") == "ping":
                            await ws.send_json({"type":"pong","session_id":sid,"server_ms":int(time.monotonic()*1000)})
                        else: raise ContractError("control_type")
                    receiver = asyncio.create_task(ws.receive())
                for event in w.poll():
                    if event.get("session_id",sid) != sid: continue
                    if event["type"] == "error":
                        code=event.get("code")
                        raise ContractError(code if code in {"audio_queue_lag","audio_overload_resync_required","worker_stop_timeout","downlink_backpressure"} else "model_worker_failed")
                    if event["type"] == "profile_active": state["revision"] = event["revision"]
                    if event["type"] == "active": state["revision"] = event["profile_revision"]
                    if event.get("expires_ms",float("inf")) <= time.monotonic()*1000: continue
                    last_id = max(last_id,event.get("id",0))
                    await asyncio.wait_for(ws.send_json(event),1)
                if not w.process.is_alive(): raise ContractError("model_worker_exited")
                if time.monotonic()-last_audio > 10: raise ContractError("audio_timeout")
        except (ContractError,ValueError,KeyError,asyncio.TimeoutError,queue.Full) as exc:
            try: await ws.send_json({"type":"error","code":str(exc) if isinstance(exc,ContractError) else "session_failed"})
            except (RuntimeError,WebSocketDisconnect): pass
        except WebSocketDisconnect: pass
        finally:
            if receiver:
                receiver.cancel()
                await asyncio.gather(receiver,return_exceptions=True)
            # Expiring clear is useful on graceful stop; physical BLE leases cover
            # the case where the network cannot deliver it.
            clear = EventSink(sid); clear.serial=last_id; clear.clear()
            try:
                for event in clear.pending: await asyncio.wait_for(ws.send_json(event),.3)
                await ws.close()
            except (RuntimeError,WebSocketDisconnect,asyncio.TimeoutError): pass
            # Acknowledged stop retains warm CED/VAD. Every old thread must finish
            # before admitting a new epoch; a stuck/crashed worker is replaced.
            stopped=False
            try:
                w.send({"type":"stop","session_id":sid})
                deadline=time.monotonic()+14
                while w.process.is_alive() and time.monotonic()<deadline:
                    if any(e["type"]=="stopped" for e in w.poll()): stopped=True;break
                    await asyncio.sleep(.02)
            except queue.Full: pass
            if not stopped:
                await asyncio.to_thread(w.close)
                state["worker"] = worker_factory({"dtln":os.environ.get("HEARVIS_DTLN") == "1"})
            state.update(active=None,profile_id=None,revision=None)

    return Starlette(routes=[Route("/health",health),Route("/hud-test",hud_test),Route("/profiles/{profile_id}",profile,methods=["GET","PUT"]),
                              Route("/enrollment/{profile_id}/{kind}",enrollment.route,methods=["GET","POST"]),
                              WebSocketRoute("/live",live)], lifespan=lifespan)


app = create_app()
