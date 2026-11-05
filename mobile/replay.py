"""Replay an explicitly supplied public/test WAV in real time; never saves text."""
import argparse
import asyncio
import json
import os
import time
import wave
from mobile.server.contract import audio_packet, validate_sg
import base64


async def replay(args):
    from websockets.asyncio.client import connect
    counts = {}
    nonempty = {}
    timings = {}; metrics=[];send_lag=[]
    with wave.open(args.wav,"rb") as wav:
        if (wav.getframerate(),wav.getnchannels(),wav.getsampwidth()) != (16000,1,2):
            raise ValueError("WAV must be PCM16 mono 16000 Hz")
        async with connect(args.url,additional_headers={"Authorization":"Bearer " + os.environ["HEARVIS_TOKEN"]},
                           max_size=16384,max_queue=8,compression=None,open_timeout=100) as ws:
            await ws.send(json.dumps({"type":"hello","version":1,"profile_id":"default",
                                      "format":{"encoding":"pcm_s16le","rate":16000,"channels":1}}))
            ready = json.loads(await asyncio.wait_for(ws.recv(),100))
            assert ready["type"] == "ready",ready
            sid = ready["session_id"]
            async def receive():
                async for message in ws:
                    event = json.loads(message)
                    kind = event.get("kind",event["type"])
                    counts[kind] = counts.get(kind,0)+1
                    if event.get("text"):nonempty[kind]=nonempty.get(kind,0)+1
                    if event["type"]=="timing":timings.setdefault(event["branch"],[]).append(event["arrival_frame_end_to_event_ms"])
                    if event["type"]=="metrics":metrics.append(event)
                    if "hud" in event: validate_sg(base64.b64decode(event["hud"]))
                    if event["type"] == "error": raise RuntimeError(event["code"])
            task = asyncio.create_task(receive())
            start=time.monotonic(); seq=sample=0
            while True:
                if getattr(args,"seconds",0) and sample>=args.seconds*16000:break
                pcm=wav.readframes(512)
                if not pcm:
                    if getattr(args,"seconds",0):wav.rewind();continue
                    break
                await asyncio.sleep(max(0,start+sample/16000-time.monotonic()))
                send_lag.append(max(0,(time.monotonic()-start-sample/16000)*1000))
                await ws.send(audio_packet(sid,seq,sample,pcm));seq+=1;sample+=len(pcm)//2
            # Tail silence finalizes VAD while CED continues at real-time cadence.
            for _ in range(125):
                await asyncio.sleep(.032)
                await ws.send(audio_packet(sid,seq,sample,bytes(1024)));seq+=1;sample+=512
            await ws.send(json.dumps({"type":"stop","session_id":sid}))
            await asyncio.wait_for(task,15)
    def quantiles(values):
        import numpy as np
        return {"n":len(values),"p50_ms":float(np.percentile(values,50)),"p95_ms":float(np.percentile(values,95)),"max_ms":max(values)} if values else {"n":0}
    duration=time.monotonic()-start
    result={"audio_samples":sample,"elapsed_s":duration,"event_counts":counts,"nonempty_event_counts":nonempty,
            "server_arrival_frame_end_to_event":{k:quantiles(v) for k,v in timings.items()},"replay_send_lag":quantiles(send_lag)}
    if metrics:
        result["model_metrics"]={"peak_rss_bytes":max(m.get("model_peak_rss_bytes") or 0 for m in metrics),
            "max_queue_lag_ms":max(m["max_queue_lag_ms"] for m in metrics),"dropped_frames":max(m["dropped_frames"] for m in metrics),
            "ced_windows_dropped":max(m["ced_windows_dropped"] for m in metrics),
            "cpu_one_core_percent":100*(metrics[-1]["model_cpu_seconds"]-metrics[0]["model_cpu_seconds"])/duration}
    print(json.dumps(result))
    return result


if __name__ == "__main__":
    p=argparse.ArgumentParser();p.add_argument("wav");p.add_argument("--url",default="ws://127.0.0.1:8766/live");p.add_argument("--seconds",type=int,default=0)
    asyncio.run(replay(p.parse_args()))
