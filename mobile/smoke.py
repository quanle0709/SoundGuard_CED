"""Real TCP WebSocket + real local CED/VAD; Google disabled unless explicitly allowed."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.request


def main():
    p=argparse.ArgumentParser();p.add_argument("wav");p.add_argument("--output",required=True);p.add_argument("--seconds",type=int,default=0);p.add_argument("--warm-repeat",action="store_true");args=p.parse_args()
    import soundfile as sf
    import librosa
    from mobile.replay import replay
    with tempfile.TemporaryDirectory() as tmp:
        env=dict(os.environ,HEARVIS_TOKEN=secrets.token_urlsafe(32),HEARVIS_DATA=tmp,HEARVIS_ALLOW_GOOGLE="0")
        # Public fixture only, normalize for transport; no user recording copied.
        a,_=librosa.load(args.wav,sr=16000,mono=True)
        path=Path(tmp)/"fixture.wav";sf.write(path,a,16000,subtype="PCM_16")
        start=time.monotonic()
        process=subprocess.Popen([sys.executable,"-m","mobile.server"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            ready=False
            for _ in range(180):
                if process.poll() is not None: raise RuntimeError("server exited")
                try:
                    req=urllib.request.Request("http://127.0.0.1:8766/health",headers={"Authorization":"Bearer "+env["HEARVIS_TOKEN"]})
                    with urllib.request.urlopen(req,timeout=2) as response: ready=json.load(response)["ready"]
                except OSError: pass
                if ready: break
                time.sleep(.5)
            if not ready: raise RuntimeError("model readiness timed out")
            cold=time.monotonic()-start
            os.environ["HEARVIS_TOKEN"]=env["HEARVIS_TOKEN"]
            result=asyncio.run(replay(argparse.Namespace(wav=str(path),url="ws://127.0.0.1:8766/live",seconds=args.seconds)))
            report={"boundary":"public WAV realtime -> TCP WebSocket -> real VAD/CED -> SG bytes",
                    "google":"disabled, no synthetic transcript", "hardware":"not connected", "cold_ready_seconds":cold,
                    "result":result}
            if result["nonempty_event_counts"].get("environmental_sound",0)<1: raise RuntimeError("no CED label event")
            if args.warm_repeat:
                warm=time.monotonic()
                for _ in range(150):
                    with urllib.request.urlopen(req,timeout=2) as response:health=json.load(response)
                    if health["ready"] and not health["busy"]:break
                    time.sleep(.1)
                else:raise RuntimeError("warm stop did not complete")
                report["stop_to_ready_seconds"]=time.monotonic()-warm
                report["warm_result"]=asyncio.run(replay(argparse.Namespace(wav=str(path),url="ws://127.0.0.1:8766/live",seconds=10)))
            Path(args.output).write_text(json.dumps(report,indent=2),encoding="utf-8")
        finally:
            process.terminate();process.wait(timeout=15)


if __name__ == "__main__":main()
