"""Collect validated local builds and hash deliverables; never flashes hardware."""
import hashlib
import json
from pathlib import Path
import shutil
from mobile.provision import digest

def main():
    root=Path(__file__).resolve().parents[1];artifacts=root/"mobile/artifacts"
    for target in ("usb_restore","esp32c3_ble"):
        for name in ("firmware.bin","bootloader.bin","partitions.bin"):
            shutil.copyfile(root/"firmware/.pio/build"/target/name,artifacts/target/name)
    shutil.copyfile(root/"mobile/android/app/build/outputs/apk/debug/app-debug.apk",artifacts/"HearVis-debug.apk")
    files=[{"path":p.relative_to(root).as_posix(),"bytes":p.stat().st_size,"sha256":digest(p)} for p in sorted(artifacts.rglob("*")) if p.is_file() and p.suffix in (".bin",".apk",".gz")]
    source={p.relative_to(root).as_posix():digest(p) for folder in ("firmware/src","mobile/android/app/src","mobile/server") for p in sorted((root/folder).rglob("*")) if p.is_file() and p.suffix in (".cpp",".h",".kt",".xml",".py")}
    manifest={"base_sha":"8f0646d7e487abe89087be4b347f29233c72aa55","board":"esp32-c3-devkitm-1, 4MB, OLED64x32 0x3C; physical board must be verified before flash",
        "oled_wiring":{"esp32c3_ble":{"sda":4,"scl":3},"usb-existing":{"sda":4,"scl":5},"usb_restore":{"sda":4,"scl":5}},
        "flash_performed":False,"usb_existing":"Copied from original on-disk Aug23 build, NOT flash readback",
        "build_usage":{"usb_restore":{"ram":14952,"flash":290888},"esp32c3_ble":{"ram":25868,"flash":564448}},
        "source_sha256":source,"files":files}
    (root/"mobile/evidence/artifacts.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    for p in (root/"mobile/android/app/build/test-results/testDebugUnitTest").glob("TEST-*.xml"):
        shutil.copyfile(p,root/"mobile/evidence"/("android-"+p.name))
    shutil.copyfile(root/"mobile/android/app/build/reports/lint-results-debug.txt",root/"mobile/evidence/android-lint.txt")
    print(f"Collected {len(files)} artifacts and source hashes; no flash")
if __name__=="__main__":main()
