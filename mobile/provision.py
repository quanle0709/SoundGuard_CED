"""Explicit model provisioning/verification, separate from offline live startup."""
import argparse
import hashlib
import json
import os
from pathlib import Path

CED_REVISION="ace276d29dd0bb3f3517b0fa8cf300738c409019"
DTLN_SHA={"model_1.tflite":"91281a38e80fe9fd330e28eda7e16fe4e483ee5199a3e687a099939013c25de0",
          "model_2.tflite":"7ae37ec802862d8a65b5cdabfbcbbe22caaf7cd39e79adf574d15837d1520830"}

def digest(path):
    with path.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()

def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--download",action="store_true");p.add_argument("--verify",action="store_true");args=p.parse_args()
    root=args.root.resolve();manifest=root/"manifest.json"
    if args.verify:
        document=json.loads(manifest.read_text("utf-8"))
        for item in document["files"]:
            path=(root/item["path"]).resolve()
            if root not in path.parents or digest(path)!=item["sha256"]:raise RuntimeError("model_manifest_mismatch")
        print("Model manifest verified");return
    if not args.download:raise SystemExit("Use --download explicitly, or --verify")
    os.environ["HF_HOME"]=str(root/"hf");os.environ["HF_HUB_OFFLINE"]="0";os.environ["TRANSFORMERS_OFFLINE"]="0"
    from huggingface_hub import snapshot_download
    snapshot=Path(snapshot_download("mispeech/ced-tiny",revision=CED_REVISION,cache_dir=str(root/"hf/hub")))
    # Silero weights ship in its pinned wheel. Record package asset hashes too.
    import silero_vad
    silero=Path(silero_vad.__file__).parent/"data"
    records=[]
    for path in sorted(snapshot.rglob("*")):
        if path.is_file():records.append({"path":path.relative_to(root).as_posix(),"sha256":digest(path)})
    for name,sha in DTLN_SHA.items():
        path=root/"dtln"/name
        if path.exists():
            if digest(path)!=sha:raise RuntimeError("DTLN checksum mismatch")
            records.append({"path":path.relative_to(root).as_posix(),"sha256":sha})
    document={"ced_revision":CED_REVISION,"files":records,"silero_wheel_assets":{p.name:digest(p) for p in silero.glob("*") if p.suffix in (".jit",".onnx")},"optional":"DTLN/WeSpeaker/EfficientAT are separate reviewed mounts; not downloaded here"}
    manifest.write_text(json.dumps(document,indent=2),encoding="utf-8")
    print("Provisioned CED; verify checksums before mounting read-only")

if __name__=="__main__":main()
