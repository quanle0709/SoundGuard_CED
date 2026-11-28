"""Read-only inventory of the original runtime assets, never audio/enrollments."""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
from huggingface_hub import snapshot_download
import silero_vad
from mobile.provision import CED_REVISION,DTLN_SHA,digest

def main():
    p=argparse.ArgumentParser();p.add_argument("--original",type=Path,required=True);args=p.parse_args()
    snapshot=Path(snapshot_download("mispeech/ced-tiny",revision=CED_REVISION,local_files_only=True))
    assets=[]
    for path in sorted(snapshot.rglob("*")):
        if path.is_file():assets.append({"component":"ced","relative":path.relative_to(snapshot).as_posix(),"sha256":digest(path)})
    for path in (Path(silero_vad.__file__).parent/"data").glob("*"):
        if path.suffix in (".jit",".onnx"):assets.append({"component":"silero","relative":path.name,"sha256":digest(path)})
    for name,sha in DTLN_SHA.items():
        path=args.original/"external/DTLN-master/pretrained_model"/name
        actual=digest(path);assert actual==sha
        assets.append({"component":"dtln","relative":name,"sha256":actual})
    packages={n:importlib.metadata.version(n) for n in ("torch","torchaudio","transformers","silero-vad","librosa","numpy","tensorflow","SpeechRecognition","starlette","uvicorn")}
    Path("mobile/evidence/models-local.json").write_text(json.dumps({"ced_revision":CED_REVISION,"ced_snapshot_read_only":str(snapshot),"packages_reference_windows":packages,"assets":assets},indent=2),encoding="utf-8")
    print(f"Inventoried {len(assets)} model assets; no audio copied")
if __name__=="__main__":main()
