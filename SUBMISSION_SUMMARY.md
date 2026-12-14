# Đọc Rõ — Hồ sơ dự thi / Submission Summary

> **Cuộc thi (Contest):** Agora Edtech Sprint (HCM) — VisionTech, Thành phố Hồ Chí Minh
> **Trang dự án (Devpost):** https://agora-edtech-sprint-hcm.devpost.com/ · **Thể lệ:** https://agora-edtech-sprint-hcm.devpost.com/rules
> **Cửa nộp bài:** 22 – 28/12/2026 (Devpost hiện ghi “Submissions open soon”, kiểm tra ngày 14/12/2026)
> **Giải thưởng:** 8.000 USD — 3 giải 2.000 USD + thực tập/ươm mầm tại VisionTech; 20 giải Claude Ultra 100 USD
> **Giám khảo:** Anthony Vo (VisionTech), Serena (VisionTech)
> **Tiêu chí chấm:** (1) Đổi mới & độc đáo (2) Triển khai kỹ thuật (3) Tiềm năng thị trường & khả năng mở rộng (4) Mô hình kinh doanh & doanh thu (5) Chất lượng demo & pitch
> **Hồ sơ bắt buộc theo thể lệ:** mô tả dự án · mã nguồn/đường dẫn repository · video demo · pitch deck · ghi công thư viện bên thứ ba
> **Tác giả / đội:** Ethan Cole · Nhóm **Morning Note** · ngôn ngữ nộp: **Tiếng Việt + English**

---

# PHẦN 1 — TIẾNG VIỆT (bản chính để dán vào form)

## 1.1. Tên dự án

**Đọc Rõ — Sàng lọc nguy cơ đọc tiếng Việt, và một con số giáo viên có thể bảo vệ**

## 1.2. Một câu mô tả (tagline)

Trẻ đọc to 60 giây, hệ thống chỉ ra **tiếng nào bị vấp** theo đặc thù chữ Quốc ngữ (thanh điệu, vần, âm đầu), **giáo viên lật lại từng tiếng bằng một chạm**, và điểm nguy cơ được tính lại theo quyết định của giáo viên — để con số mà phụ huynh hay ban giám hiệu nhìn thấy là con số có người chịu trách nhiệm.

## 1.3. Mô tả ngắn (dán vào thẻ dự án, ≤ 300 ký tự)

Sàng lọc đọc 60 giây theo đặc thù tiếng Việt: lỗi thanh điệu, vần, âm đầu; bộ lọc phương ngữ (hỏi↔ngã, v↔d↔gi) để trẻ miền Nam không bị báo sai; giáo viên lật từng tiếng, WCPM tính lại ngay, nhật ký chỉ-thêm SHA-256; báo cáo phụ huynh tiếng Việt mở bằng Zalo.

*(282 ký tự)*

## 1.4. Mô tả đầy đủ (dán vào phần “Project description”)

**Vấn đề.** Ở trường tiểu học Việt Nam, một lớp 35–45 em và một giáo viên có khoảng 1 phút cho mỗi em mỗi học kỳ để nghe đọc. Trong 1 phút đó, giáo viên không thể nhớ em nào sai thanh điệu, em nào đảo vần, em nào nhầm âm đầu; cái còn lại là cảm giác “hơi chậm”. Cảm giác đó không đủ để tư vấn phụ huynh, cũng không đủ để xin hỗ trợ. Nghiên cứu của Trường ĐH Sư phạm Hà Nội (2025, 927 học sinh lớp 1–3 ở 8 trường) cho thấy việc xác định học sinh đọc dưới chuẩn vẫn dựa trên **bảng quan sát do giáo viên điền**, chứ không có hệ thống đo lỗi. Trong khi đó chứng khó đọc ảnh hưởng 5–10% trẻ trong độ tuổi đi học (VnExpress, 27/6/2024) và phần lớn chưa được phát hiện. Các công cụ AI chấm đọc đã phổ biến ở tiếng Anh (Amira, Literably, ReadingFluency) nhưng **không dùng được cho tiếng Việt**: chúng giả định một hệ chữ và một chuẩn phát âm khác.

**Sản phẩm.** Đọc Rõ là ứng dụng web chạy được ngay (FastAPI + SQLite), ba bước:

1. **Trẻ đọc 60 giây.** Bài đọc theo khối lớp, màn hình của trẻ **không có điểm số, không có lỗi đỏ** — chỉ có bài đọc và một nút. Bản ghi được lưu ngay trên máy nếu lớp mất Wi-Fi và đồng bộ sau.
2. **Bản đồ lỗi từng tiếng + bộ lọc phương ngữ.** Hệ thống căn chỉnh âm thanh với bài đọc theo từng tiếng (Needleman–Wunsch trên chuỗi tiếng), tách mỗi tiếng thành **âm đầu · vần · thanh điệu** rồi phân loại: đúng, lỗi thanh điệu, lỗi/đảo vần, nhầm âm đầu, bỏ sót, thêm, tự sửa (tự sửa không bị trừ điểm). **Bộ lọc phương ngữ** loại trừ các biến thể vùng miền có thật: hỏi↔ngã và v↔d↔gi ở miền Nam, tr↔ch, s↔x, r↔d↔gi ở miền Bắc. Trong bản ghi demo, cùng một đoạn đọc: 53,6 WCPM khi áp dụng phương ngữ miền Nam, 50,4 khi chuyển sang miền Bắc, và 48,8 khi tắt miễn trừ hoàn toàn — nghĩa là nếu không có bộ lọc này, một học sinh miền Nam đọc bình thường sẽ bị xếp vào nhóm “cần hỗ trợ tăng cường”.
3. **Giáo viên là người quyết định.** Mỗi tiếng bị đánh dấu đều nghe lại được ngay đoạn âm thanh của chính nó. Giáo viên có thể ghi chú và lật phán định bằng một chạm (“công nhận đọc đúng”, “miễn trừ vùng miền”, “tự sửa”, hoặc gán lỗi khác). WCPM, độ chính xác và mức theo dõi được tính lại tức thì (demo: 53,6 → 54,4 WCPM, 93,1% → 94,4%). Mọi thay đổi được ghi vào **nhật ký chỉ-thêm có chuỗi băm SHA-256**: ai đổi, khi nào, vì sao — sửa lại là chuỗi băm lệch ngay.

**Kết thúc vòng can thiệp.** Bảng điều khiển lớp tổng hợp lỗi lặp lại của cả lớp (ví dụ 20 lượt lỗi thanh điệu) và đề xuất nhóm luyện nhỏ kèm hoạt động 10 phút cho tuần sau. Báo cáo phụ huynh bằng tiếng Việt gồm: xu hướng WCPM theo tháng, ba hoạt động luyện tại nhà chọn theo đúng loại lỗi của con, và dòng ghi chú **“KHÔNG phải chẩn đoán y khoa”** ngay trên đầu. Phụ huynh mở bằng một liên kết Zalo, không cần tài khoản; giáo viên tải được PDF tiếng Việt.

**Vì sao bây giờ.** Chương trình GDPT 2018 đã có chuẩn tốc độ đọc theo khối lớp (mốc so sánh đã tồn tại), điện thoại/máy tính bảng đã có trong lớp, và mô hình nhận dạng tiếng Việt đã đủ tốt để chuyển lời nói thành chuỗi tiếng. Cái còn thiếu chỉ là lớp phần mềm biết tiếng Việt và biết ai là người chịu trách nhiệm cuối cùng.

**Mô hình kinh doanh.** Trường/trung tâm: 3.900.000 ₫/lớp/năm (khoảng 150 USD, 40 học sinh, gồm bảng điều khiển giáo viên và báo cáo phụ huynh). Phụ huynh: 49.000 ₫/tháng cho kiểm tra lại tại nhà + 3 bài luyện + theo dõi tháng. Cơ quan quản lý/địa phương: gói sàng lọc theo học kỳ, báo giá riêng. Chi phí mô hình cho một lần sàng lọc ở mức xu, biên lợi nhuận gộp trên 80% ở gói lớp; dữ liệu âm thanh lưu 90 ngày.

**Thị trường.** Khoảng 8,85 triệu học sinh tiểu học (2024–2025), trong đó khối 1–3 ước khoảng 5,3 triệu. Điểm vào trước: trường tiểu học tư thục, trường quốc tế và trung tâm học thêm ở TP.HCM và Hà Nội — nơi phụ huynh đã trả tiền cho dịch vụ giáo dục và nhà trường muốn chứng minh “chúng tôi phát hiện sớm”.

**Đạo đức và an toàn dữ liệu.** Đây là công cụ sàng lọc sư phạm, không phải chẩn đoán. Hệ thống luôn giữ bản ghi gốc + nghe lại từng tiếng + quyền lật của giáo viên; tiếng không đọc được thì ghi là “không đọc được”, không suy đoán. Điểm số ban đầu dùng dải tham chiếu thí điểm của trường, không dùng chuẩn lâm sàng; âm thanh lưu 90 ngày; dữ liệu thuộc về nhà trường; phương ngữ không bị tính là lỗi.

## 1.5. Video demo

**Tệp:** `demo_video.mp4` — **114 giây**, 1280×720, H.264 + AAC, quay trực tiếp từ ứng dụng đang chạy (không dựng lại, không dùng API key).

| Thời điểm | Nội dung |
|---|---|
| 0:00 | Giới thiệu: Đọc 60 giây → bản đồ lỗi từng tiếng |
| 0:11 | Bản đồ lỗi mặc định: 53,6 WCPM · 93,1% · 6 biến thể vùng miền được miễn trừ |
| 0:16 | Đổi sang phương ngữ miền Bắc trên **cùng bản ghi**: 53,6 → 50,4 WCPM |
| 0:20 | Tắt miễn trừ (chuẩn nghiêm ngặt): 48,8 WCPM · 84,7% · “cần hỗ trợ tăng cường” |
| 0:28 | Nghe lại tiếng “nắng” (sắc) bị đọc thành “nằng” (huyền), tách âm đầu · vần · thanh điệu |
| 0:32 | Giáo viên ghi chú và bấm “công nhận đọc đúng” → 54,4 WCPM · 94,4% |
| 0:35 | Nhật ký chỉ-thêm: ai, khi nào, vì sao, chuỗi băm SHA-256 |
| 0:42 | Giáo viên xác nhận phiên (con số có người bảo lãnh) |
| 0:47 | Chọn lớp/học sinh/bài đọc; bật mô phỏng ngoại tuyến |
| 0:52 | Màn hình của trẻ: chào đúng tên, chữ lớn, **không điểm số** |
| 0:57 | Ghi âm 60 giây với sóng âm nhẹ |
| 1:01 | Mất Wi-Fi: bản ghi vào hàng đợi ngoại tuyến, đồng bộ và chấm điểm sau |
| 1:08 | Bài đọc mới mở ngay bản đồ lỗi mới |
| 1:14 | Bảng điều khiển lớp: phân bố mức theo dõi, lỗi lặp lại |
| 1:18 | Gợi ý nhóm luyện nhỏ + hoạt động cho tuần sau |
| 1:23 | Báo cáo phụ huynh tiếng Việt: xu hướng, 3 bài luyện, ghi chú không chẩn đoán |
| 1:27 | Ba bài luyện tại nhà 15 phút/ngày |
| 1:33 | Báo cáo mở bằng liên kết Zalo, không cần đăng nhập |
| 1:39 | Trang PDF tiếng Việt của báo cáo phụ huynh |
| 1:51 | Kết: “Sàng lọc để hành động, không để dán nhãn” |

**Lưu ý trung thực về dữ liệu:** bản ghi trong video là **dữ liệu mô phỏng có chủ đích** do hệ thống sinh ra cho lớp demo 2A (8 học sinh, 10 phiên, 4 bài đọc) và được ghi rõ là mô phỏng; không có giọng đọc của trẻ thật nào được sử dụng hoặc công bố. Các con số WCPM/độ chính xác là kết quả thật của thuật toán căn chỉnh và bộ lọc phương ngữ trên dữ liệu đó, không phải số dựng.

## 1.6. Mã nguồn và cách chạy

- **Bộ mã trong gói này:** `DocRo_20261214.zip` (FastAPI + Pydantic v2 + SQLite + ReportLab; 4 bài đọc, 8 học sinh, 10 phiên, âm thanh WAV đồng bộ theo từng tiếng, báo cáo phụ huynh PDF tiếng Việt).
- **Chạy (không cần API key):**
  ```bash
  pip install -r requirements.txt
  python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
  # mở http://127.0.0.1:8000
  ```
- **Kiểm thử:** `python -m pytest -q tests/test_docro.py` → **4 passed** (tách âm vị tiếng Việt, phân nhánh bộ lọc phương ngữ Nam/Bắc, căn chỉnh + tự sửa, tính bất biến của nhật ký chỉ-thêm và chuỗi băm, API + CSV UTF-8 BOM + PDF tiếng Việt).
- **Đường dẫn repository:** https://github.com/morningnotedaily/doc-ro (công khai, mã nguồn đầy đủ của bản nộp này)

## 1.7. Ghi công thư viện và nguồn (theo thể lệ)

- FastAPI, Starlette, Uvicorn, Pydantic v2, python-multipart, httpx, pytest — giấy phép MIT/BSD.
- ReportLab — dùng cho báo cáo PDF tiếng Việt (giấy phép BSD).
- Font: Noto Sans CJK (SIL Open Font License) cho hiển thị tiếng Việt trong PDF và giao diện.
- Thuật toán căn chỉnh chuỗi Needleman–Wunsch (cài đặt trong dự án), chuẩn hóa chữ Quốc ngữ theo quy tắc chính tả tiếng Việt.
- Dữ liệu tham chiếu trong phần “Vấn đề”: nghiên cứu đánh giá đọc lớp 1–3 của Trường ĐH Sư phạm Hà Nội (2025) và bài VnExpress 27/6/2024 về sàng lọc chứng khó đọc; số liệu học sinh tiểu học theo tổng hợp của Bộ GD&ĐT (Tuổi Trẻ, 5/9/2024).
- Ứng dụng không sử dụng dữ liệu giọng nói của trẻ em thật; nhận dạng giọng nói có thể thay bằng OpenAI Whisper nếu đơn vị triển khai có khóa API (mặc định dùng bộ mô phỏng xác định).

---

# PART 2 — ENGLISH (judge-facing copy)

## 2.1. Project title

**Đọc Rõ (“Read Clearly”) — Vietnamese reading-risk screening that produces a number a teacher can defend**

## 2.2. Tagline

A child reads aloud for 60 seconds; the app marks **which syllable breaks** along Vietnamese-specific lines (tone, rime, onset); **the teacher overturns any single call with one tap**; and the risk score is recomputed from the teacher's decisions — so the number a parent or a principal sees belongs to someone.

## 2.3. Short description (≤ 300 characters)

Vietnamese-specific 60-second reading screening: tone/rime/onset error map, regional-dialect filter (hỏi↔ngã, v↔d↔gi) so southern children are not falsely flagged, one-tap teacher override with instant WCPM recompute, append-only SHA-256 audit trail, Vietnamese parent report shared via Zalo.

*(293 characters)*

## 2.4. Full description

**Problem.** In a Vietnamese primary classroom one teacher has about one minute per child per term to hear them read. In that minute nobody can remember who missed a tone, who reversed a rime, who confused an onset — what survives is an impression ("a bit slow"), and an impression does not hold up in a parent meeting or a support request. A 2025 Hanoi National University of Education study (927 pupils, grades 1–3, eight schools) shows that identifying children below the curriculum's reading-speed benchmark still depends on a **teacher-completed observation questionnaire**. Dyslexia affects 5–10% of school-age children (VnExpress, 27 June 2024) and most cases go undiagnosed. AI reading assessment is mainstream for English (Amira, Literably, ReadingFluency) but **cannot be pointed at Vietnamese**: those products assume a different orthography and a different pronunciation norm.

**Product.** Đọc Rõ is a runnable web app (FastAPI + SQLite) in three moves:

1. **The child reads for 60 seconds.** Grade-levelled passage; the child's screen has **no score and no red marks** — a passage and one button. If classroom Wi-Fi drops, the recording stays on the device and syncs later.
2. **A word-level error map with a dialect filter.** The audio is aligned to the passage syllable by syllable (Needleman–Wunsch over syllable sequences), each syllable is decomposed into **onset · rime · tone**, and classified as correct, tone error, rime error/reversal, onset confusion, omission, insertion, or self-correction (self-corrections are not penalised). The **dialect filter** excludes genuine regional variants: hỏi↔ngã and v↔d↔gi in the south, tr↔ch, s↔x, r↔d↔gi in the north. On the demo recording the same reading scores 53.6 WCPM under the southern profile, 50.4 under the northern profile, and 48.8 with exemptions off — i.e. without the filter a normally-reading southern child lands in the "needs intensive support" band.
3. **The teacher decides.** Every flagged syllable plays back its own audio. The teacher can add a note and overturn the call with one tap ("read correctly", "regional variant", "self-correction", or re-assign the error type). WCPM, accuracy and risk band recompute instantly (demo: 53.6 → 54.4 WCPM, 93.1% → 94.4%). Every change is written to an **append-only SHA-256 hash-chained audit log**: who, when, why — tampering breaks the chain.

**Closing the loop.** The class dashboard aggregates recurring errors (e.g. 20 tone-error occurrences) and proposes small groups with a 10-minute activity for next week. The Vietnamese parent report carries a monthly WCPM trend, three home exercises chosen for that child's error profile, and the **"NOT a medical diagnosis"** notice at the top. Parents open it from a Zalo link with no account; the teacher downloads a Vietnamese PDF.

**Why now.** The 2018 national curriculum already publishes reading-speed benchmarks (a comparison exists), phones and tablets are in classrooms, and Vietnamese speech recognition is good enough to turn audio into syllable sequences. What is missing is the layer that knows Vietnamese orthography and knows who is accountable for the final call.

**Business model.** Schools/centres: ₫3,900,000 (~US$150) per class per year (40 students, teacher dashboard and parent reports included). Parents: ₫49,000/month for at-home re-checks, three exercises and monthly tracking. Agencies: per-semester screening packages, quoted separately. Model cost per screening is cents, gross margin above 80% at class licence level; audio retention 90 days.

**Market.** About 8.85 million primary pupils (2024–2025), of whom roughly 5.3 million are in grades 1–3. First penetration: private primary schools, international schools and learning centres in Ho Chi Minh City and Hanoi — where parents already pay for education services and schools want to show early detection.

**Responsible design.** This is pedagogical screening, not diagnosis. The system always keeps the original audio, per-syllable playback and the teacher's right to overturn; syllables that cannot be read are left as "unreadable" rather than guessed. Initial scores use pilot school bands, not clinical norms; audio is deleted after 90 days; data belongs to the school; dialect is never scored as error.

## 2.5. Demo video

`demo_video.mp4` — **114 s**, 1280×720, H.264 + AAC, recorded live from the running app (no API key, nothing re-enacted). The timestamp table in §1.5 applies identically. Recording used a **deliberately simulated** demo class (8 pupils, 10 sessions, 4 passages) and is labelled as simulated in the video; no real child's voice is used. The WCPM/accuracy figures are the algorithm's real outputs on that data.

## 2.6. Source and how to run

- Source in this package: `DocRo_20261214.zip`.
- Run: `pip install -r requirements.txt` then `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`, open `http://127.0.0.1:8000`.
- Tests: `python -m pytest -q tests/test_docro.py` → **4 passed**.
- Public repository: https://github.com/morningnotedaily/doc-ro

## 2.7. Acknowledgements

FastAPI, Starlette, Uvicorn, Pydantic v2, python-multipart, httpx, pytest (MIT/BSD); ReportLab for the Vietnamese PDF (BSD); Noto Sans CJK fonts (SIL OFL); Needleman–Wunsch alignment implemented in-project; Vietnamese orthography rules per standard Quốc ngữ spelling; problem-statement sources: Hanoi National University of Education grade 1–3 reading assessment study (2025), VnExpress 27/06/2024 on dyslexia screening, MOET primary enrolment figures via Tuổi Trẻ (05/09/2024). No real children's voice data is used; ASR is swappable to OpenAI Whisper for deployments that hold a key.

---

# PHẦN 3 — 산출물 và trạng thái (Artifacts & status)

| Hạng mục | Tệp / giá trị |
|---|---|
| Video demo | `demo_video.mp4` — 114 giây, 1280×720, H.264+AAC |
| Bản ghi gốc phiên quay | `demo/session.webm` (1600×900), ảnh từng bước `demo/*.png`, số liệu `demo/facts.json` |
| Hồ sơ này | `SUBMISSION_SUMMARY.md` (tiếng Việt chính · English phụ) |
| Mã nguồn | chính repository này (nhánh `main`) — tương đương bản trong `DocRo_20261214.zip` |
| Báo cáo phụ huynh mẫu | `parent_report_vi.pdf` (PDF tiếng Việt, 1 trang) |
| Pitch deck | `DocRo_pitch_deck_vi.pdf` |
| Kiểm thử | `pytest -q tests/test_docro.py` → 4 passed |
| Kiểm tra UI | Không còn chuỗi tiếng Hàn nào ở chế độ VI (6 màn hình kiểm tra), 0 lỗi JS |
| Nộp bài | https://agora-edtech-sprint-hcm.devpost.com/ — mở 22/12/2026, đóng 28/12/2026 (chưa nộp) |

Video demo, bản ghi phiên quay và tệp zip nộp bài nằm trong gói nộp trên Devpost; repository này chứa toàn bộ mã nguồn, tài liệu và hai tệp PDF (pitch deck, báo cáo phụ huynh mẫu).

## Việc còn lại (không nằm trong gói này)

1. **Repository công khai** (GitHub) — **đã công bố:** https://github.com/morningnotedaily/doc-ro
2. **Nộp trên Devpost** khi cửa mở 22/12/2026: tải video + PDF deck + điền mô tả (dùng §1.4) + dán link repo.
3. Nếu có điều kiện: 1 lớp thí điểm 4 tuần tại TP.HCM để thay dải tham chiếu bằng dữ liệu thật.
