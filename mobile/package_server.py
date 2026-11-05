"""Build a reviewable source-only Docker context; never traverse personal data."""
import hashlib
import json
from pathlib import Path
import tarfile

def files(root):
    patterns=("soundguard/**/*.py","personalization/*.py","personalization/default_profile.json",
              "mobile/__init__.py","mobile/server/*.py","mobile/replay.py","mobile/provision.py",
              "mobile/package_server.py","mobile/docker_smoke.py","mobile/README.md",
              "mobile/deploy/requirements.lock","mobile/deploy/Dockerfile","mobile/deploy/Dockerfile.dockerignore",
              "mobile/deploy/compose.yaml","mobile/deploy/Caddyfile","mobile/deploy/env.example")
    return sorted({p for pattern in patterns for p in root.glob(pattern) if p.is_file()})

def main():
    root=Path(__file__).resolve().parents[1]
    output=root/"mobile/artifacts/server-context.tar.gz";output.parent.mkdir(parents=True,exist_ok=True)
    manifest=[]
    with tarfile.open(output,"w:gz") as bundle:
        for path in files(root):
            relative=path.relative_to(root).as_posix()
            if path.is_symlink():raise ValueError("context_symlink")
            info=bundle.gettarinfo(str(path),arcname=relative);info.uid=info.gid=0;info.uname=info.gname=""
            with path.open("rb") as stream:bundle.addfile(info,stream)
            manifest.append({"path":relative,"sha256":hashlib.sha256(path.read_bytes()).hexdigest()})
    with tarfile.open(output) as bundle:
        assert bundle.getnames()==[x["path"] for x in manifest]
        assert all(not any(x in n for x in ("human_study","participant_data",".env",".wav",".venv")) for n in bundle.getnames())
    (root/"mobile/evidence/server-context.json").write_text(json.dumps({"files":manifest,"archive_sha256":hashlib.sha256(output.read_bytes()).hexdigest(),"image_contents":"Archive inspection only; recorded Linux image hashes and replay are in linux-image-files.json and linux-smoke.json"},indent=2),encoding="utf-8")
    print(f"Verified source allowlist: {len(manifest)} files")
if __name__=="__main__":main()
