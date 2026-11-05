# HearVis mobile demo

Worktree: `D:\AI_Projects\SoundGuard_CED\tmp\hearvis-mobile`, nhánh
`feature/hearvis-mobile-vps`, tách từ `8f0646d7e487abe89087be4b347f29233c72aa55`.
Repo laptop gốc vẫn ở `D:\AI_Projects\SoundGuard_CED`. Không reset, push, merge,
nâng thư viện chung hoặc nạp firmware trong lần triển khai này.

**Có APK debug, firmware BLE, firmware USB dự phòng và backend chạy model thật
qua WebSocket cục bộ, gồm Docker/Linux. Chưa nghiệm thu điện thoại → WSS/4G → OLED.**
Samsung A31 đã nhận mic/CED; người dùng xác nhận Google STT tiếng Việt đạt.
Kính vẫn chờ kết nối; chưa có VPS/domain. Xem [nghiệm thu Linux](evidence/LINUX-ACCEPTANCE.md).

## Bằng chứng hiện có

| Tính năng | Phần đã build/test | Thiết bị/dịch vụ thật đã kiểm tra | Phần còn chờ / giới hạn |
|---|---|---|---|
| Baseline gốc | 287 tests + 7 subtests; 4 warnings | Python Windows | Có 6 test untracked chỉ nằm ở repo gốc |
| Regression worktree | 307 tests + 7 subtests; 4 warnings | Python Windows, fixture gốc chỉ đọc; chạy lại sau sửa Linux | 281 tracked baseline + 26 mobile; Google golden là mock |
| Android | APK có chữ ký hợp lệ, 5 unit/contract tests; lint 0 errors | Samsung A31 đã cài/mở, mic chó/còi và STT tiếng Việt đã thử | Còn checklist vòng đời app/BLE/4G; STT được người dùng xác nhận |
| Firmware | `usb_restore` và `esp32c3_ble` build được; hash/dry-run đạt | Chưa kính thật | Chưa flash, chưa quan sát OLED/BLE vật lý |
| V2 realtime 10 phút | 120 cửa sổ CED; 0 dropped frames; 0 dropped CED windows | WebSocket TCP localhost, Silero/CED thật | WAV chó sủa công khai lặp; Google tắt |
| CED timing | P50 112 ms, P95 264 ms, N=120 | Windows localhost | Từ cuối frame **đã tới server** đến event; vẫn cộng cửa sổ 5 giây/voting, không phải độ trễ âm thanh → mắt |
| Model V2 | Peak RSS 535 MB; CPU khoảng 10,2% của một core | Model process trên máy này | Chưa tổng VPS/4 vCPU |
| Stop/Start giữ ấm | Stop → ready khoảng 1,63 giây | Một lần trong smoke localhost | Chưa số liệu tự phục hồi 4G |
| Familiar sound | Prototype từ 2 WAV ESC-50; test WAV khác và UNKNOWN | EfficientAT thật trên Windows | Fixture kỹ thuật, chưa nghiên cứu độ chính xác người dùng hoặc vòng trên điện thoại |
| Familiar voice | Worker preload gồm xử lý đầu vào | WeSpeaker thật trên Windows | Chưa enrollment/test giọng từ điện thoại |
| Linux | Image build đạt, model ready 11,25 s; replay 30 s + đuôi 4 s, 6 sự kiện CED có nhãn, 0 frame/cửa sổ rớt | Docker Engine 29.9.3, Ubuntu 24.04.5, WSL2 | Google tắt trong phép thử Linux; chưa VPS/WSS/4G |

Kết quả JSON: `evidence/realtime-10min.json`, `optional-public-smoke.json`.
Không chuyển số liệu desktop Layer 1/2/3 thành số liệu mobile.

## 1. Cài APK và chạy với máy Windows trước

Mở PowerShell tại worktree trên. APK bàn giao:
`mobile\artifacts\HearVis-debug.apk`. Kiểm SHA-256 trong
`mobile\evidence\artifacts.json`. Build lại nếu sửa Android:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File mobile/build-android.ps1
```

Toolchain cục bộ nằm trên D: trong `mobile/toolchain`: JDK 17.0.18+8,
Gradle wrapper 8.10.2, AGP 8.7.3, Kotlin 2.0.21, SDK 35, minSdk 26.
Trên máy khác cài JDK 17 + SDK 35, đặt JAVA_HOME/ANDROID_HOME và chạy
`mobile/android/gradlew.bat :app:assembleDebug :app:testDebugUnitTest`.

**Cắm điện thoại Android bằng cáp dữ liệu**, bật Developer options → USB debugging,
mở khóa và chấp nhận RSA của máy tính. Lệnh sau chỉ dùng khi điện thoại đã hiện
`device`, không dùng `unauthorized`:

```powershell
$adb = "$PWD\mobile\toolchain\sdk\platform-tools\adb.exe"
& $adb devices
& $adb install -r mobile/artifacts/HearVis-debug.apk
& $adb reverse tcp:8766 tcp:8766
```

Đặt token ngẫu nhiên riêng (ít nhất 24 ký tự) trong biến môi trường của terminal,
nhập cùng token trong app; không dán token vào Git, APK hoặc log. Ví dụ thao tác:

```powershell
$env:HEARVIS_TOKEN = Read-Host 'Token demo riêng'
$env:HEARVIS_ALLOW_GOOGLE = '0'
powershell -NoProfile -ExecutionPolicy Bypass -File mobile/run-local.ps1
```

App: endpoint **`ws://127.0.0.1:8766`** (không thêm `/live`), token, Kiểm tra kết nối.
Chờ Model sẵn sàng. Bấm Bắt đầu, cấp quyền mic, rồi bấm lại; không tự thu sau khi
được cấp quyền. Mic phải báo 16 kHz. Nếu không hỗ trợ, app báo lỗi; không đổi nhãn
48 kHz thành 16 kHz. Bản này dừng mic khi ra nền/khóa màn hình, không có foreground
service. Dừng hủy socket/queue cũ; nối lại bằng Bắt đầu sau khi server hết busy.

**Phụ đề Google thật:** chỉ khi bạn chủ động cho phép gửi giọng demo tới Google,
dừng server rồi đặt `$env:HEARVIS_ALLOW_GOOGLE='1'` và chạy lại. Nói “Xin chào,
tôi đang thử kính HearVis”, dừng nói; cần thấy FINAL do backend trả về. Lỗi Google
hiện “phụ đề tạm gián đoạn”; không thay bằng câu mẫu. recognize_google không phải
dịch vụ có SLA/quota đã mua. CED tiếp tục nhận audio thô. DTLN mặc định tắt cho
server demo; bật bằng HEARVIS_DTLN=1 và HEARVIS_DTLN_DIR trỏ thư mục 2 model đã hash.

LAN debug: HEARVIS_HOST=0.0.0.0, endpoint `ws://<IP-máy>:8766`, firewall chỉ cho LAN
thử nghiệm. Dùng WSS cho Internet. Release không cho cleartext và không bỏ kiểm TLS.

## 2. Kính và bản USB dự phòng — không flash tự động

Board đã cấu hình: **ESP32-C3 DevKitM-1, flash 4 MB**, OLED SSD1306 64×32,
I²C 0x3C, SDA4/SCL5, rotation0. Xác nhận board và dây thực tế trước khi nạp.
Không dùng binary C3 cho ESP32 thường. Các thư mục artifact:

* `usb-existing/`: bản binary có sẵn trong repo gốc ngày 23/08, được sao lưu và hash;
  **không phải đọc ngược từ flash trên kính**.
* `usb_restore/`: rebuild USB với GFX1.12.6 và toolchain đã ghim.
* `esp32c3_ble/`: BLE + USB fallback. BLE đang nối sở hữu HUD; Serial bị xả.
  Bấm “Ngắt kính / dùng USB” trên app để trả quyền về USB và reset parser.
* `usb-baseline/`: rebuild đầu tiên bằng dependencies caret, GFX1.13.0; giữ làm bằng chứng.

`firmware/platformio-mobile.ini` ghim espressif32 7.0.1, Arduino 2.0.17,
GFX1.12.6/SSD1306 2.5.17/BusIO1.17.4/U8g2 1.8.0, NimBLE1.4.3.
USB dùng 14.952 byte RAM, 290.888 byte flash; BLE dùng 25.868 byte RAM,
564.266 byte flash (static build report, chưa đo runtime heap).

**Cắm kính qua cáp dữ liệu**, kiểm Device Manager để lấy COM thật, không mặc định COM9.
Script dưới mặc định chỉ dry-run và kiểm hash. Thay COM12 bằng COM thật:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File mobile/flash-c3.ps1 -Port COM12 -Image esp32c3_ble
# Chỉ tự chạy dòng này khi đã xác nhận board/COM và muốn nạp:
powershell -NoProfile -ExecutionPolicy Bypass -File mobile/flash-c3.ps1 -Port COM12 -Image esp32c3_ble -Flash
# Khôi phục bản USB có sẵn đã sao lưu:
powershell -NoProfile -ExecutionPolicy Bypass -File mobile/flash-c3.ps1 -Port COM12 -Image usb-existing -Flash
```

Offsets: bootloader 0x0, partitions 0x8000, boot_app0 0xE000, application 0x10000;
esptool 4.11, chip esp32c3, dio/80m/4MB. Nếu firmware lỗi không tự reset được:
giữ BOOT, bấm RESET, thả BOOT, xem lại COM rồi chạy khôi phục. Không erase toàn flash.

Sau nạp BLE: khởi động kính, trong 60 giây chọn HearVis-C3 trên app. Khi Android
hỏi pairing, nhập PIN sáu số hiện trên OLED. Chỉ nhận thiết bị đã bond sau lần đầu.
Để đổi điện thoại: giữ BOOT khoảng 3 giây **khi firmware đang chạy**, quên thiết bị
trên Android, rồi ghép lại. Không giữ BOOT lúc cấp nguồn trừ khi muốn ROM bootloader.

Bấm “Thử câu tiếng Việt trên kính”: phải nhìn thấy **Xin chào, đây là kính HearVis.**
Bytes câu thử do backend encode bằng codec SG. `R:id` chỉ báo display() đã chạy;
`A:id` là đã nhận nhưng đang chờ màn hình ưu tiên. Cần nhìn OLED để xác nhận đúng chữ.

## 3. VPS/Linux, WSS và tắt laptop

### Thử Docker/Linux cục bộ trước khi thuê VPS

Đã cài WSL 3.0.3 và Docker Engine; nghiệm thu Linux đạt ngày 05/11/2026.
Distro/VHD và Docker layers nằm trong `mobile/toolchain/wsl-ubuntu` trên D:;
swap nằm ở `mobile/toolchain/wsl-swap.vhdx`. WSL runtime được cài trên C:.
WSL giới hạn 4 GB RAM/2 CPU, swap 1 GB; container smoke giới hạn 2 CPU/3 GB.
Máy có khoảng 8 GB RAM tổng; số liệu này không đại diện VPS 4 vCPU/8 GB.
Không dùng cổng 8766 đang phục vụ Samsung; smoke mở riêng localhost:18766.

Trong Ubuntu/WSL, tại worktree trên D: (Docker context phải là local Linux):

```sh
cd /mnt/d/AI_Projects/SoundGuard_CED/tmp/hearvis-mobile
python3 -m mobile.docker_smoke \
  /mnt/d/AI_Projects/SoundGuard_CED/benchmark_data/external/esc50/audio/1-30226-A-0.wav \
  --models "$PWD/mobile/deploy/models" --provision --seconds 30
```

Script build từ archive allowlist, provision/verify model, chạy container non-root
với root filesystem read-only, chờ `/health.ready`, phát WAV test qua WebSocket
trong Linux bằng dependency của image, kiểm SG/CRC, nhãn CED và số frame mất.
Token riêng chỉ dùng cho smoke, Google tắt; file WAV chỉ mount read-only, không
đưa vào image. Container tự dừng sau test, image/model cache giữ để chạy lại.
Kết quả nằm ở `mobile/local-data/linux-smoke-*/result.json`; chỉ có `passed: true`
sau khi mọi kiểm tra thực sự đạt. Bỏ `--provision` khi model đã có manifest hợp lệ.
Cache cũ chỉ có CED cần chạy lại `--provision`: CedConfig còn phụ thuộc bảng 527 nhãn
AudioSet từ `topel/ConvNeXt-Tiny-AT`; bước provision mới ghim revision và kiểm SHA-256.
Container đã phân loại được cả khi dùng `--network none`, với cache mount read-only.

Hướng dẫn chính thức: [cài WSL](https://learn.microsoft.com/en-us/windows/wsl/install),
[chọn vị trí distro](https://learn.microsoft.com/en-us/windows/wsl/basic-commands),
[Docker Engine trên Ubuntu](https://docs.docker.com/engine/install/ubuntu/).

### Triển khai VPS sau khi nghiệm thu Linux

Chuẩn bị VPS Linux x86_64, Docker Engine + Compose, DNS A/AAAA của domain trỏ đúng IP,
mở TCP80/443 (UDP443 tùy chọn), giữ 8766 nội bộ. 4vCPU/8GB là cấu hình **cần benchmark**.
Không triển khai tài khoản hoặc mua VPS trong lần làm này.

Gói `mobile/artifacts/server-context.tar.gz` chỉ chứa source allowlist; danh sách/hash
ở `evidence/server-context.json`. Không có human_study, participant_data, WAV cá nhân,
secrets, .venv hay cache Windows. Không dùng `docker build` với COPY toàn repo.

Trên Linux từ bản source này:

```sh
cd mobile/deploy
cp env.example .env
# Sửa .env: token riêng, domain thật, image tag có version; Google vẫn 0 nếu chưa cho phép.
mkdir -p data models
sudo chown 10001:10001 data
docker compose build backend
docker run --rm --user 0 -v "$PWD/models:/models" hearvis-mobile:local \
  python -m mobile.provision --root /models --download
docker run --rm -v "$PWD/models:/models:ro" hearvis-mobile:local \
  python -m mobile.provision --root /models --verify
docker compose config --quiet
docker compose up -d
docker compose ps
```

Model được provision một lần; live offline, cache model mount read-only, một Uvicorn
process/một model process/một stream demo. Caddy tự lấy certificate hợp lệ.
`requirements.lock` đã resolve cho CPython3.12 Linux x86_64 và có hashes; môi trường
Linux này khác bản Windows baseline; đã build và replay cục bộ, nhưng vẫn cần
nghiệm thu trên VPS thực tế trước khi thi.
Target Docker `dtln` là tùy chọn chưa kiểm trên Linux; DTLN không tự download.
Không bật EfficientSED V3 cho mobile v1: adapter desktop hiện có đọc pipe không timeout,
chưa đạt điều kiện cách ly độ trễ trên VPS. V2 là nền đã kiểm chứng ở máy hiện tại.

Nhập `wss://<domain>` và token trong app, tắt adb reverse/laptop, điện thoại dùng 4G,
kính dùng pin/nguồn độc lập. Chỉ đánh dấu đạt sau checklist bên dưới. Có thể replay
WAV PCM16 mono16k công khai từ client có websockets15.0.1:

```sh
export HEARVIS_TOKEN='token-riêng'
python -m mobile.replay public-fixture-16k.wav --url wss://<domain>/live --seconds 600
```

Rollback dịch vụ: giữ image tag/digest cũ và bản sao `data/` trước nâng cấp, dừng
backend, chọn image cũ trong `.env`, phục hồi bản sao dữ liệu tương ứng nếu schema
đổi, rồi `docker compose up -d --no-build`. Không ghi đè backup bằng dữ liệu đang live.
Không đóng gói backup enrollment vào image; token phải giữ ngoài image/APK.

## 4. Cá nhân hóa trên điện thoại

“Ngữ cảnh và ưu tiên” đọc profile server, chọn neutral/indoor/outdoor, tùy chọn sửa
ưu tiên chung hoặc override cho một âm. Apply có CAS revision; đọc cả dòng “đã lưu”
và “đang dùng”. Nếu conflict, nạp lại profile. Override ngữ cảnh → profile chung →
default đã validate; universal critical giữ mức tối thiểu. Thay ưu tiên không đổi
confidence, ngưỡng nhận dạng hay voting2/3. Test `test_priority_does_not_bypass_evidence`
dùng cùng Bark .9: indoor4 cảnh báo, outdoor1 không cảnh báo; .1 luôn bị loại.

Để demo khác biệt: indoor đặt dog_barking4, outdoor đặt1; phát **cùng** fixture DOG
đã biết, đợi ít nhất hai cửa sổ đạt điều kiện, Apply trong phiên, kiểm active revision.
Phép thử hành vi vật lý này vẫn chờ điện thoại/kính.

Familiar: mở “Cá nhân hóa” (live chỉ dừng khi bắt đầu ghi mẫu), chọn sound/voice, tên,
xác nhận đồng ý; Tạo → Ghi5s → Nghe → Gửi; âm tối thiểu2 mẫu, giọng3 mẫu khác nhau.
Build → ghi lần khác để Test/unknown → bật/tắt/xóa. Sau đó bật tính năng tương ứng
ở profile và Bắt đầu. Server không có worker/prototype thì báo rõ; V2 vẫn chạy.
Không có enrollment sản phẩm nào được sao chép từ bản gốc.

Windows optional cần SOUNDGUARD_PERSONALIZED_PYTHON trỏ interpreter riêng đã có,
SOUNDGUARD_EFFICIENTAT_ROOT trỏ source/weights EfficientAT và HF_HOME của WeSpeaker.
Linux cần interpreter worker/weights riêng được provision và kiểm license;
SOUNDGUARD_MODEL_CACHE, SOUNDGUARD_WORKER_TEMP, NUMBA_CACHE_DIR đều cấu hình được.
Chưa cung cấp image optional worker đã chạy Linux. Preload mobile làm ấm cả xử lý
đầu vào bằng silence vô danh trước khi báo ready; timeout90s, không khóa FINAL.
Kết quả audio optional quá2s hoặc khác revision bị bỏ. Không hạ threshold0.72/margin.

Policy mới `familiar-notification-v1`: priority1/2 im lặng; 3/4/5 chỉ hiện nhãn CED,
không tạo CRITICAL. CED chuẩn vẫn được xét độc lập. Tên giọng chỉ thêm khi gate chấp
nhận; HELP luôn nhận transcript gốc. HELP giữ khi im lặng; nút xác nhận/dismiss có
ID thế hệ, tap cũ không tắt xác nhận HELP mới. Snapshot enrollment atomic; xóa gỡ
prototype và cache active, kết quả cũ không được nhận lại.

## 5. Checklist nghiệm thu thực tế còn chờ

1. Điện thoại USB debugging: cài APK, cấp/từ chối mic/Bluetooth, tắt/mở Bluetooth;
   mic16k, Stop hết thu, khóa máy/ra nền dừng, Start/Stop lặp10 lần.
2. Kính USB: lưu binary dự phòng, xác nhận C3/pin/COM, tự chọn flash BLE; pairingPIN,
   câu cố định tiếng Việt, câu dài nhiều gói MTU23 và nhiều trang OLED.
3. Server: Google được bạn bật; nói tiếng Việt → FINAL; phát DOG/còi fixture cùng lúc;
   alert ưu tiên, clear rồi resume FINAL **còn TTL**. Không sửa rule để nhanh hơn.
4. Mất mạng khi alert; sau tối đa lease còn lại kính hết stale. Mất BLE giữa frame,
   nối lại không phát queue cũ. Chạy lại với mic bị thu hồi quyền. Ghi số lần và thời gian.
5. Apply indoor/outdoor lúc live, kiểm revision active và cùng fixture; enrollment,
   mẫu khác/unknown, disable/delete trong phiên (API hoặc giao diện rồi Start lại).
6. Tắt laptop; kính nguồn riêng, điện thoại4G/Wi-Fi tới WSS; chạy10 phút mỗi lượt,
   ít nhất3 lượt. Ghi mẫu máy/Android, RSS/CPU server, mạng, số dropout, N/P50/P95.
7. Đo riêng server-frame→event, Android-send→software ACK cùng đồng hồ Android,
   và âm thanh→OLED nhìn thấy bằng quay ngoài/đồng bộ phù hợp. Không gộp các đại lượng.

Laptop dự phòng vẫn chạy từ repo gốc:
`python app.py --list-devices`, rồi
`python app.py --live-stt --device <mic-thật> --hud-port <COM-thật>`.
Preflight23/08 là mốc lịch sử. Lần kiểm hiện tại `--list-devices` trả không có input;
`run_study.py --preflight-only` dừng ở network probe bị sandbox chặn trước khi ghi/STT.
Không chạy tiếp bước tự ghi và gửi Google trong phiên này. Khi có thiết bị và bạn
cho phép test giọng ngoài, chạy preflight với mic/COM thật; không thu dữ liệu người dùng mới.

Chi tiết contract: [CONTRACT.md](CONTRACT.md). Nguồn/phiên bản/license:
[SOURCES.md](SOURCES.md). Lệnh và giới hạn bằng chứng: [evidence/BASELINE.md](evidence/BASELINE.md).
