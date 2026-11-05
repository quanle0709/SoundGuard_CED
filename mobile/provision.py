"""Explicit model provisioning/verification, separate from offline live startup."""
import argparse
import hashlib
import json
import os
from pathlib import Path

CED_REVISION="ace276d29dd0bb3f3517b0fa8cf300738c409019"
LABEL_REPO="topel/ConvNeXt-Tiny-AT"
LABEL_REVISION="e3eaf4c49769f034942da9062d0fee436657560b"
LABEL_SHA256="cdd1049833c4b86127c2773ac0d14a2754b6a6d0d1798002ed5c66e699708429"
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
    from huggingface_hub import snapshot_download, hf_hub_download
    cache=root/"hf/hub"
    snapshot=Path(snapshot_download("mispeech/ced-tiny",revision=CED_REVISION,cache_dir=str(cache)))
    # The frozen CedConfig calls cached_file(LABEL_REPO, csv) without a revision.
    # Provision the exact table used by the Windows baseline, and pin its offline
    # main alias. Download no ConvNeXt weights and never resolve mutable main live.
    labels=Path(hf_hub_download(LABEL_REPO,"class_labels_indices.csv",
        revision=LABEL_REVISION,cache_dir=str(cache)))
    if digest(labels)!=LABEL_SHA256:raise RuntimeError("AudioSet label checksum mismatch")
    label_ref=cache/"models--topel--ConvNeXt-Tiny-AT/refs/main"
    label_ref.parent.mkdir(parents=True,exist_ok=True)
    label_ref.write_text(LABEL_REVISION,encoding="utf-8")
    # Initialize Transformers' cache version marker while the mount is writable,
    # and prove that CedConfig resolves all 527 labels before offline runtime.
    from transformers import AutoConfig
    config=AutoConfig.from_pretrained("mispeech/ced-tiny",revision=CED_REVISION,
        trust_remote_code=True,local_files_only=True,cache_dir=str(cache))
    if len(config.id2label)!=527:raise RuntimeError("Unexpected CED label table")
    # Silero weights ship in its pinned wheel. Record package asset hashes too.
    import silero_vad
    silero=Path(silero_vad.__file__).parent/"data"
    records=[]
    for path in sorted(snapshot.rglob("*")):
        if path.is_file():records.append({"path":path.relative_to(root).as_posix(),"sha256":digest(path)})
    for path in (labels,label_ref,cache/"version.txt"):
        if path.is_file():records.append({"path":path.relative_to(root).as_posix(),"sha256":digest(path)})
    for name,sha in DTLN_SHA.items():
        path=root/"dtln"/name
        if path.exists():
            if digest(path)!=sha:raise RuntimeError("DTLN checksum mismatch")
            records.append({"path":path.relative_to(root).as_posix(),"sha256":sha})
    document={"ced_revision":CED_REVISION,"label_repository":LABEL_REPO,"label_revision":LABEL_REVISION,"files":records,"silero_wheel_assets":{p.name:digest(p) for p in silero.glob("*") if p.suffix in (".jit",".onnx")},"optional":"DTLN/WeSpeaker/EfficientAT are separate reviewed mounts; not downloaded here"}
    manifest.write_text(json.dumps(document,indent=2),encoding="utf-8")
    print("Provisioned CED; verify checksums before mounting read-only")

if __name__=="__main__":main()
