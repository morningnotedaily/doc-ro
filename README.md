# Đọc Rõ — Sàng lọc nguy cơ đọc tiểu học Việt Nam

> **Trẻ đọc to 60 giây → bản đồ lỗi từng tiếng theo đặc thù chữ Quốc ngữ → giáo viên lật lại từng tiếng bằng một chạm → điểm nguy cơ tính lại theo quyết định của giáo viên.**
>
> Agora Edtech Sprint (HCM) — VisionTech, Thành phố Hồ Chí Minh · Ethan Cole · Nhóm **Morning Note**

Đọc Rõ là MVP chạy được ngay, **không cần API key**. Lần chạy đầu tiên tự tạo dữ liệu lớp demo: Trường Tiểu học Nguyễn Bỉnh Khiêm (Q.1, TP.HCM) — lớp 2A, 8 học sinh, 10 phiên sàng lọc, 4 bài đọc, âm thanh WAV đồng bộ theo từng tiếng, một liên kết báo cáo phụ huynh dùng chung.

- **Ngôn ngữ giao diện:** tiếng Việt là mặc định (nút `VI → KO` ở góc phải chuyển sang bản dịch tiếng Hàn để người phát triển đối chiếu).
- **Tài liệu nộp bài:** `SUBMISSION_SUMMARY.md` (tiếng Việt + English), `DocRo_pitch_deck_vi.pdf` (7 slide), `parent_report_vi.pdf` (báo cáo phụ huynh mẫu). Video demo `demo_video.mp4` nằm cùng thư mục nộp trên Drive (114 giây).

---

## 1. Chạy thử (không cần API key)

Yêu cầu: Python 3.10+ (đã kiểm thử trên 3.12).

```bash
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- Giao diện: `http://127.0.0.1:8000`
- Tài liệu API (Swagger): `http://127.0.0.1:8000/docs`
- Kiểm tra sức khỏe: `http://127.0.0.1:8000/api/health`
- Báo cáo phụ huynh mở trực tiếp (không đăng nhập): `http://127.0.0.1:8000/report/zalo-demo-khang-2026`

Docker (tùy chọn): `docker compose up --build`

Lần chạy đầu mất khoảng 10 giây để tạo cơ sở dữ liệu SQLite và âm thanh demo; các lần sau khởi động ngay. Muốn quay lại dữ liệu sạch: xóa `data/docro.db` rồi chạy lại.

---

## 2. Đường đi demo (khoảng 100–120 giây)

### Cảnh 1 — Bộ lọc phương ngữ (0:00–0:30)

1. Mở trang chủ: tab **Bản đồ lỗi & Kiểm duyệt** tự mở phiên tháng 12 của **Nguyễn Minh Khang (HS-2A-01)**.
   - KPI: **53,6 WCPM · 93,1% · Đạt chuẩn tiến độ · 6 tiếng được miễn trừ vùng miền**.
   - Các tiếng có nhãn xanh (`về→dề`, `vườn→dườn`, `hỏi→hõi`, `gió→dó`…) được ghi là **biến thể vùng miền**, không tính là lỗi.
2. Bấm **Miền Bắc (Hà Nội)** trong dải phương ngữ → băng đen hiện ngay **53,6 → 50,4 WCPM, 93,1% → 87,5%, Đạt chuẩn → Cần theo dõi thêm**.
3. Bấm **Chuẩn nghiêm ngặt** → **48,8 WCPM · 84,7% · Cần hỗ trợ tăng cường**: không có bộ lọc phương ngữ, trẻ miền Nam bị báo sai.
4. Bấm lại **Miền Nam (TP.HCM)** để trở về mặc định.

### Cảnh 2 — Nghe lại từng tiếng và một chạm lật lại (0:30–0:55)

1. Bấm tiếng màu cam **`nắng`** (lỗi thanh điệu) → phát đoạn âm thanh 2,00s–2,95s; bảng phải hiện **Nguyên văn `[n]+[ăng]·sắc` vs Phát âm `[n]+[ăng]·huyền`**.
2. Ghi chú vào ô *Ghi chú của giáo viên* (ví dụ “Nhiễu quạt trần — học sinh đọc đúng thanh sắc”) rồi bấm **✓ Công nhận đọc đúng** → WCPM **53,6 → 54,4**, độ chính xác **93,1% → 94,4%**, bảng *Nhật ký kiểm toán chỉ-thêm* ghi thêm dòng có mã băm.
3. Bấm **✓ Chuỗi băm SHA-256 toàn vẹn** để cho thấy nhật ký kiểm tra được; bấm **Xác nhận phán định** để giáo viên ký phiên.

### Cảnh 3 — Trẻ đọc 60 giây, an toàn và ngoại tuyến (0:55–1:20)

1. Tab **Đọc & Ghi âm (Trẻ em)** → chọn học sinh, bài đọc, phương ngữ; bật **Mô phỏng chế độ lớp học ngoại tuyến**.
2. Bấm **🎙 Bắt đầu màn hình đọc của trẻ** → màn hình kem chỉ có bài đọc và một nút, **không điểm số, không lỗi đỏ**.
3. Bấm **Bắt đầu ghi âm** → chờ vài giây (sóng âm) → **Hoàn thành & lưu bản đọc**.
4. Thẻ **Hàng đợi lưu ngoại tuyến (1)** xuất hiện → bấm **☁ Đồng bộ & chấm điểm khi trực tuyến** → tự chuyển sang bản đồ lỗi của phiên mới.

### Cảnh 4 — Cả lớp và phụ huynh (1:20–1:55)

1. Tab **Bảng điều khiển lớp**: WCPM trung bình, phân bố mức theo dõi, biểu đồ lỗi lặp lại, **gợi ý nhóm luyện** cho tuần sau, nút **⬇ Tải CSV kết quả lớp** (UTF-8 BOM, mở được bằng Excel).
2. Tab **Báo cáo phụ huynh**: dòng **⚠ KHÔNG PHẢI CHẨN ĐOÁN Y KHOA**, xu hướng WCPM theo tháng, **ba bài luyện tại nhà**, nút **📄 Tải báo cáo PDF tiếng Việt** và **↗ Mở trang dành riêng cho phụ huynh** (liên kết Zalo, không cần đăng nhập).

---

## 3. Kiểm thử tự động

```bash
python -m pytest -q tests/test_docro.py
```

Kết quả trên máy phát triển: **4 passed**. Nội dung kiểm thử:

- Tách tiếng Việt thành âm đầu · vần · thanh điệu (`nghỉ`, `gió`, `gì`, `quên`, `bưởi`).
- Cùng một dãy tiếng, bộ lọc `south_hcm` và `north_hanoi` cho kết quả khác nhau (miễn trừ đúng chỗ).
- Căn chỉnh Needleman–Wunsch và quy tắc **tự sửa không bị trừ điểm**.
- Bảng `audit_logs` chặn `UPDATE`/`DELETE` (trigger chỉ-thêm) và chuỗi băm SHA-256 còn nguyên vẹn.
- Toàn bộ REST API, WAV theo từng tiếng, CSV UTF-8 BOM, PDF tiếng Việt.

---

## 4. Cấu trúc

```text
app/
  main.py                  # FastAPI + phục vụ SPA tĩnh
  config.py                # biến môi trường (mặc định: ASR mock, phương ngữ south_hcm)
  schemas.py               # Pydantic v2
  api/routes.py            # phiên, đổi phương ngữ, lật phán định, dashboard, CSV, PDF, audio
  db/database.py           # SQLite WAL, trigger chỉ-thêm, chuỗi băm SHA-256
  db/seed.py               # lớp demo 2A: 8 học sinh · 10 phiên · 4 bài đọc
  engine/vietnamese_phonology.py   # tách âm đầu · vần · 6 thanh điệu
  engine/dialect_profiles.py       # 4 cấu hình phương ngữ + giải thích (VI/KO)
  engine/alignment.py              # căn chỉnh, tự sửa, tính WCPM và mức theo dõi
  services/asr_adapter.py          # ASR thay thế được: mock (mặc định) hoặc OpenAI Whisper
  services/audio_synth.py          # sinh WAV đồng bộ theo từng tiếng
  services/pdf_report.py           # báo cáo phụ huynh PDF tiếng Việt (ReportLab)
  static/                          # giao diện 4 tab (VI mặc định, KO đối chiếu)
tests/test_docro.py
docs/internal-ko/          # tài liệu nội bộ thời phát triển (tiếng Hàn): Proposal, SPEC, bản trình bày chi tiết
data/                      # SQLite + WAV sinh tự động (không kèm dữ liệu trong gói)
```

---

## 5. Dữ liệu, riêng tư và giới hạn

- Đây là **công cụ sàng lọc sư phạm**, không phải chẩn đoán y khoa; mọi báo cáo đều mang dòng ghi chú này.
- Giữ **bản ghi gốc + nghe lại từng tiếng + quyền lật của giáo viên**; tiếng không đọc được ghi là “không đọc được”, không suy đoán.
- Âm thanh lưu 90 ngày, dữ liệu thuộc về nhà trường; bản ghi ngoại tuyến nằm trên máy cho tới khi đồng bộ.
- Điểm số dùng **dải tham chiếu thí điểm của trường**, không dùng chuẩn lâm sàng; chưa có dữ liệu chuẩn hóa quốc gia.
- Bản demo dùng dữ liệu **mô phỏng có chủ đích**; không sử dụng giọng đọc của trẻ em thật.
- Phương ngữ không bị tính là lỗi — nếu thiếu bộ lọc này, trẻ miền Nam bị bất lợi một cách hệ thống.

Giấy phép và ghi công thư viện: xem mục **Acknowledgements** trong `SUBMISSION_SUMMARY.md`.
