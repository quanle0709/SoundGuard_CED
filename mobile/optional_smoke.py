"""Public ESC-50 enrollment with REAL existing optional worker; no threshold tuning."""
import argparse
import csv
import io
import json
import os
from pathlib import Path
import tempfile
import time
import librosa
import soundfile as sf
from personalization.recognition import EmbeddingClient
from mobile.server.enrollment import Enrollment
from mobile.server.profiles import Profiles

def main():
    p=argparse.ArgumentParser();p.add_argument("--esc50",type=Path,required=True);p.add_argument("--output",type=Path,required=True);args=p.parse_args()
    rows=list(csv.DictReader((args.esc50/"esc50.csv").open()))
    dogs=[r["filename"] for r in rows if r["category"]=="dog"][:3]
    other=next(r["filename"] for r in rows if r["category"]=="vacuum_cleaner")
    def wav(name):
        audio,_=librosa.load(args.esc50/"audio"/name,sr=16000,mono=True)
        buf=io.BytesIO();sf.write(buf,audio,16000,format="WAV",subtype="PCM_16");return buf.getvalue()
    with tempfile.TemporaryDirectory() as folder:
        service=Enrollment(folder,"demo",Profiles(Path(folder)/"profiles"),{},lambda _:True)
        client=service.client;client.timeout_seconds=90;store=service.store("default")
        try:
            before=time.monotonic();client._perform_preload("sound")
            cold=time.monotonic()-before
            voice={}
            try:voice=client._perform_preload("voice")
            except Exception:voice={"status":"unavailable"}
            entry=store.create("sound","PUBLIC DOG FIXTURE",priority=3)
            for name in dogs[:2]:store.add_sample("sound",entry["id"],wav(name))
            build=store.build("sound",entry["id"],client.embed)
            revision=service.publish("default","sound",entry["id"])
            results=[]
            for name in (dogs[2],other):
                result=store.test("sound",wav(name),client.embed)
                results.append({"fixture":name,**result})
            args.output.write_text(json.dumps({"scope":"public fixture enrollment, real EfficientAT; voice preload only; not a user accuracy study",
                "sound_cold_seconds":cold,"voice_preload":voice,"prototype_model":build["model"],"snapshot_revision":revision,"threshold_unchanged":build["threshold"],"results":results},indent=2),encoding="utf-8")
            print("Real optional enrollment completed; see evidence, including UNKNOWN/rejections")
        finally:client.close()
if __name__=="__main__":main()
