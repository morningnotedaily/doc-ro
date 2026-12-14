/* Đọc Rõ — Interactive SPA Controller */

const state = {
  lang: "vi",
  bootstrap: null,
  activeSession: null,
  selectedTokenId: null,
  dashboard: null,
  activeParentReport: null,
  audioStopTimer: null,
  recordingTimer: null,
  recordingSeconds: 0,
  mediaRecorder: null,
  recordedChunks: [],
  offlineQueue: [],
};

const OFFLINE_STORAGE_KEY = "docro_offline_queue_v1";

const CATEGORY_META = {
  correct: { ko: "정확", vi: "Đúng", color: "#15803D" },
  regional_variant: { ko: "방언 변이 (제외)", vi: "Biến thể vùng miền", color: "#0D9488" },
  self_correction: { ko: "자기 수정 (인정)", vi: "Tự sửa lỗi", color: "#0284C7" },
  tone_error: { ko: "성조 오류", vi: "Lỗi thanh điệu", color: "#EA580C" },
  rime_reversal: { ko: "운 오류", vi: "Lỗi vần / đảo vần", color: "#E11D48" },
  onset_confusion: { ko: "초성 혼동", vi: "Nhầm phụ âm đầu", color: "#7C3AED" },
  omission: { ko: "생략", vi: "Bỏ sót tiếng", color: "#64748B" },
  insertion: { ko: "삽입", vi: "Thêm tiếng", color: "#4F46E5" },
  unreadable: { ko: "읽지 못함", vi: "Không đọc được", color: "#991B1B" },
};

const RISK_META = {
  on_track: { ko: "양호 (On Track)", vi: "Đạt chuẩn tiến độ", cls: "risk-bg-on_track" },
  watch: { ko: "관찰 필요 (Watch)", vi: "Cần theo dõi thêm", cls: "risk-bg-watch" },
  at_risk: { ko: "집중 지원 (At Risk)", vi: "Cần hỗ trợ tăng cường", cls: "risk-bg-at_risk" },
  unscreened: { ko: "미검사", vi: "Chưa sàng lọc", cls: "" },
};

const TONE_NAMES = {
  vi: { ngang: "ngang", huyen: "huyền", sac: "sắc", hoi: "hỏi", nga: "ngã", nang: "nặng" },
  ko: { ngang: "ngang(평)", huyen: "huyền(하강)", sac: "sắc(상승)", hoi: "hỏi(호이)", nga: "ngã(응아)", nang: "nặng(낭)" },
};

/** Pick a string for the active UI language. Đọc Rõ is a Vietnamese-first product. */
function L(ko, vi) {
  return state.lang === "ko" ? ko : vi;
}

const DIALECT_LABEL = {
  south_hcm: { vi: "Miền Nam (TP.HCM)", ko: "남부 HCM" },
  north_hanoi: { vi: "Miền Bắc (Hà Nội)", ko: "북부 Hà Nội" },
  central_hue: { vi: "Miền Trung (Huế)", ko: "중부 Huế" },
  strict_standard: { vi: "Chuẩn nghiêm ngặt", ko: "표준 엄격" },
};

function dialectLabel(slug) {
  const m = DIALECT_LABEL[slug];
  return m ? m[state.lang] || m.vi : slug;
}

/* Audit-log field names and values, shown to the teacher reading the trail. */
function auditKey(key) {
  const map = {
    word: L("단어", "từ"),
    effective_category: L("판정", "phán định"),
    dialect_profile: L("방언", "phương ngữ"),
    wcpm: "WCPM",
    risk_band: L("위험구간", "mức theo dõi"),
    status: L("상태", "trạng thái"),
  };
  return map[key] || key;
}

/* Audit event names shown as plain-Vietnamese chips instead of raw system codes. */
function auditEvent(code) {
  const map = {
    token_override: L("교사 판정 변경", "giáo viên đổi phán định"),
    dialect_profile_switched: L("방언 프로필 전환", "đổi phương ngữ"),
    offline_sync_scored: L("오프라인 동기화 채점", "đồng bộ ngoại tuyến & chấm điểm"),
    session_scored: L("새 낭독 채점", "chấm điểm bản đọc mới"),
    teacher_verified: L("교사 판정 확정", "giáo viên xác nhận"),
    session_finalized: L("교사 판정 확정", "giáo viên xác nhận"),
  };
  return map[code] || code;
}

function auditValue(key, value) {
  if (key === "effective_category") return catLabel(value);
  if (key === "dialect_profile") return dialectLabel(value);
  if (key === "risk_band") return riskLabel(value);
  if (key === "status") {
    if (value === "reviewed") return L("확정", "đã xác nhận");
    if (value === "pending_review") return L("검수 대기", "chờ duyệt");
  }
  return value;
}

const I18N = {
  ko: {
    subtitle: "베트남 초등 읽기 위험 스크리닝 · 교사가 방어할 수 있는 기록",
    nav_review: "오류 맵 & 교사 판정",
    nav_record: "낭독 녹음 (아동 모드)",
    nav_dashboard: "학급 대시보드",
    nav_parent: "학부모 리포트",
    review_title: "오류 맵 & 감사 가능한 교사 판정",
    review_desc: "단어를 클릭해 해당 음절 오디오를 재생하고, 한 탭으로 교사 판정을 뒤집으면 WCPM·정확도·위험구간이 즉시 재계산되며 append-only 감사 로그에 기록됩니다.",
    select_session: "검사 기록 선택",
    dialect_eyebrow: "방언 변이 필터 (동일 녹음 실시간 재해석)",
    kpi_wcpm: "분당 정확 어절 (WCPM)",
    kpi_acc: "읽기 정확도",
    kpi_risk: "위험 구간 판정",
    kpi_dialect: "방언 변이 감점 제외",
    kpi_status: "교사 검수 상태",
    btn_verify: "교사 판정 확정",
    inspector_eyebrow: "단어별 음운 분석 & 한 탭 교사 판정",
    audit_title: "감사 가능한 교사 판정 로그 (Append-Only · SHA-256 해시 체인)",
    record_title: "낭독 녹음 (Read & Record)",
    record_desc: "학년·학기 지문을 선택해 60초 낭독을 녹음합니다. 아동 화면에는 점수와 붉은 오류 표시가 전혀 노출되지 않으며, 교실 Wi-Fi가 불안정할 때 오프라인 보관 후 재전송할 수 있습니다.",
    dash_title: "학급 읽기 위험 대시보드 & 소그룹 지도 제안",
    parent_title: "학부모용 베트남어 리포트 (Zalo 공유 & PDF)",
  },
  vi: {
    subtitle: "Sàng lọc nguy cơ đọc tiểu học Việt Nam · Hồ sơ giáo viên có thể giải trình",
    nav_review: "Bản đồ lỗi & Kiểm duyệt",
    nav_record: "Đọc & Ghi âm (Trẻ em)",
    nav_dashboard: "Bảng điều khiển lớp",
    nav_parent: "Báo cáo phụ huynh",
    review_title: "Bản đồ lỗi âm vị & Điểm số có kiểm toán",
    review_desc: "Nhấp từng tiếng để nghe đoạn âm thanh tương ứng và chỉnh phán định chỉ với một chạm — WCPM, độ chính xác và mức rủi ro được tính lại ngay lập tức kèm nhật ký chỉ-thêm.",
    select_session: "Chọn phiên sàng lọc",
    dialect_eyebrow: "Bộ lọc phương ngữ vùng miền (Diễn giải trực tiếp trên cùng bản ghi)",
    kpi_wcpm: "Số tiếng đúng/phút (WCPM)",
    kpi_acc: "Độ chính xác",
    kpi_risk: "Phân loại mức theo dõi",
    kpi_dialect: "Biến thể phương ngữ miễn trừ",
    kpi_status: "Trạng thái giáo viên duyệt",
    btn_verify: "Xác nhận kết quả",
    inspector_eyebrow: "Phân tích âm vị từng tiếng & Đảo phán định 1 chạm",
    audit_title: "Nhật ký kiểm toán chỉ-thêm (Append-Only · Chuỗi băm SHA-256)",
    record_title: "Đọc & Ghi âm (Chế độ an toàn cho học sinh)",
    record_desc: "Chọn bài đọc theo khối lớp và ghi âm 60 giây. Màn hình trẻ em hoàn toàn không hiện điểm số hay lỗi đỏ; hỗ trợ lưu ngoại tuyến khi mất Wi-Fi lớp học.",
    dash_title: "Bảng tổng hợp lớp học & Gợi ý nhóm luyện đọc",
    parent_title: "Báo cáo phụ huynh tiếng Việt (Liên kết Zalo & PDF)",
  },
};

/* Bổ sung nhãn tiếng Việt cho toàn bộ mặt UI (bản dự thi Agora Edtech Sprint HCM).
   Sản phẩm hướng tới giáo viên Việt Nam nên tiếng Việt là ngôn ngữ mặc định; tiếng Hàn
   chỉ dùng cho bản dịch đối chiếu của người phát triển. */
const I18N_VI_FIRST = {
  vi: {
    review_disclaimer: "Công cụ sàng lọc sư phạm — không phải chẩn đoán y khoa. Kết quả do giáo viên xác nhận cuối cùng, không phải kết luận về năng lực của trẻ.",
    dialect_south: "Miền Nam (TP.HCM)",
    dialect_north: "Miền Bắc (Hà Nội)",
    dialect_central: "Miền Trung (Huế)",
    dialect_strict: "Chuẩn nghiêm ngặt",
    btn_reverify: "Ghi nhận xác nhận lại",
    passage_title_hint: "Tên bài đọc",
    session_meta_hint: "Học sinh · thời lượng ghi âm · ASR",
    btn_play_full: "▶ Phát toàn bộ bản ghi",
    btn_stop_audio: "■ Dừng",
    legend_correct: "Đúng",
    legend_regional: "Biến thể vùng miền (miễn trừ)",
    legend_selfcorr: "Tự sửa lỗi",
    legend_tone: "Lỗi thanh điệu",
    legend_rime: "Lỗi vần / đảo vần",
    legend_onset: "Nhầm phụ âm đầu",
    legend_omission: "Bỏ sót tiếng",
    legend_insertion: "Thêm tiếng",
    inspector_empty: "Nhấp một tiếng trên bản đồ lỗi bên trái để nghe đoạn âm thanh của tiếng đó và xem kết quả tách âm đầu · vần · thanh điệu, kèm nút đổi phán định chỉ với một chạm.",
    insp_ref_label: "Nguyên văn bài đọc",
    insp_hyp_label: "Phát âm của học sinh (ASR)",
    insp_phon_placeholder: "âm đầu · vần · thanh điệu",
    btn_play_word: "🔊 Nghe lại tiếng này",
    insp_auto_label: "Phán định ban đầu của AI:",
    insp_eff_label: "Phán định đang áp dụng:",
    insp_note_label: "Ghi chú của giáo viên (ghi vào nhật ký kiểm toán)",
    insp_note_placeholder: "Ví dụ: nhiễu nền khiến ASR nhận sai, học sinh phát âm đúng",
    insp_override_hint: "Đổi phán định chỉ với một chạm (tính lại WCPM ngay)",
    ovr_correct: "✓ Công nhận đọc đúng",
    ovr_variant: "◎ Miễn trừ biến thể vùng miền",
    ovr_sc: "↺ Công nhận tự sửa",
    ovr_tone: "Lỗi thanh điệu",
    ovr_rime: "Lỗi vần",
    ovr_onset: "Nhầm âm đầu",
    ovr_omit: "Bỏ sót",
    ovr_reset: "↺ Khôi phục giá trị AI",
    audit_badge_ok: "✓ Chuỗi băm SHA-256 toàn vẹn (Append-Only)",
    audit_badge_bad: "⚠ Cảnh báo toàn vẹn",
    th_time: "Thời điểm (UTC)",
    th_actor: "Người thực hiện",
    th_event: "Sự kiện",
    th_change: "Trước → Sau",
    th_reason: "Lý do / ghi chú",
    th_hash: "Mã băm",
    offline_eyebrow: "HÀNG ĐỢI NGOẠI TUYẾN",
    offline_title: "Hàng đợi lưu ngoại tuyến",
    offline_desc: "Bản ghi được lưu an toàn ngay trên trình duyệt khi chưa có mạng. Khi trực tuyến trở lại, có thể chấm điểm toàn bộ cùng lúc.",
    btn_sync_offline: "☁ Đồng bộ & chấm điểm khi trực tuyến",
    setup_title: "1. Thiết lập phiên sàng lọc",
    rec_student_label: "Chọn học sinh",
    rec_passage_label: "Chọn bài đọc theo khối lớp · học kỳ",
    rec_dialect_label: "Cấu hình phương ngữ vùng",
    dialect_opt_south: "Miền Nam (TP.HCM — miễn trừ hỏi↔ngã, v↔d↔gi)",
    dialect_opt_north: "Miền Bắc (Hà Nội — miễn trừ tr↔ch, s↔x, r↔d↔gi)",
    dialect_opt_central: "Miền Trung (Huế — miễn trừ hỏi↔ngã)",
    dialect_opt_strict: "Chuẩn chính tả nghiêm ngặt",
    rec_scenario_label: "Hồ sơ mô phỏng bản ghi (dùng cho demo, không cần micro)",
    scen_typical: "Học sinh tiểu học miền Nam điển hình (biến thể vùng miền + lỗi thanh điệu, vần, âm đầu)",
    scen_fluent: "Học sinh miền Nam đọc lưu loát (chỉ có biến thể vùng miền — kiểm tra chống báo sai)",
    scen_atrisk: "Học sinh cần hỗ trợ tăng cường (nhiều lỗi thanh điệu, đảo vần, bỏ sót)",
    offline_toggle: "Mô phỏng chế độ lớp học ngoại tuyến",
    offline_toggle_hint: "(bản ghi được lưu vào máy thay vì gửi lên máy chủ)",
    btn_launch_child: "🎙 Bắt đầu màn hình đọc của trẻ (không hiện điểm số)",
    preview_eyebrow: "XEM TRƯỚC BÀI ĐỌC",
    preview_title: "Xem trước bài đọc",
    btn_export_csv: "⬇ Tải CSV kết quả lớp",
    btn_new_screening: "+ Bắt đầu phiên sàng lọc mới",
    dash_kpi_avg: "WCPM trung bình lớp",
    dash_kpi_on_track: "Đạt chuẩn tiến độ",
    dash_kpi_watch: "Cần theo dõi thêm",
    dash_kpi_at_risk: "Cần hỗ trợ tăng cường",
    dash_sub_grade_ok: "Đạt chuẩn theo khối lớp",
    dash_sub_watch_ok: "Theo dõi hằng tháng · gợi ý nhóm nhỏ",
    errors_title: "Tổng hợp lỗi âm vị lặp lại của lớp",
    recs_title: "Gợi ý nhóm luyện tự động (khép vòng can thiệp)",
    students_title: "Tình hình sàng lọc mới nhất theo học sinh",
    students_hint: "Nhấp vào học sinh để mở bản đồ lỗi hoặc báo cáo phụ huynh.",
    th_code: "Mã số",
    th_name: "Họ tên",
    th_acc: "Độ chính xác",
    th_risk: "Mức theo dõi",
    th_dialect: "Miễn trừ vùng miền",
    th_toperr: "Lỗi chính",
    th_status: "Trạng thái",
    th_actions: "Thao tác",
    btn_error_map: "Bản đồ lỗi",
    btn_parent: "Phụ huynh",
    parent_desc: "Phụ huynh mở bằng liên kết mã thông báo an toàn, không cần đăng nhập; báo cáo gồm xu hướng theo tháng, 3 bài luyện tại nhà và dòng ghi chú “không phải chẩn đoán y khoa”.",
    btn_copy_zalo: "🔗 Sao chép liên kết Zalo",
    btn_download_pdf: "📄 Tải báo cáo PDF tiếng Việt",
    parent_banner: "⚠ KHÔNG PHẢI CHẨN ĐOÁN Y KHOA",
    parent_kpi_wcpm: "Tốc độ đọc đúng (WCPM)",
    parent_kpi_acc: "Độ chính xác",
    parent_kpi_dialect: "Biến thể vùng miền miễn trừ",
    parent_h3_trend: "1. Tiến bộ đọc theo tháng",
    parent_h3_tips: "2. Ba bài luyện đọc tại nhà (15 phút/ngày)",
    parent_share_label: "Liên kết Zalo chia sẻ",
    btn_open_standalone: "↗ Mở trang dành riêng cho phụ huynh",
    child_sub_greeting: "Con đọc to, rõ ràng và bình tĩnh nhé! (màn hình an toàn, không hiện điểm số hay lỗi)",
    btn_close: "Đóng",
    child_status_ready: "Sẵn sàng — nhấn nút bên dưới để bắt đầu đọc",
    btn_start_rec: "🎙 Bắt đầu ghi âm (Bắt đầu đọc)",
    btn_finish_rec: "✓ Hoàn thành & lưu bản đọc",
  },
  ko: {
    review_disclaimer: "교육용 읽기 위험 스크리닝 도구이며 의학적 난독증 진단이 아닙니다. 최종 판정은 교사가 확인합니다.",
    dialect_south: "남부 HCM (기본)",
    dialect_north: "북부 Hanoi",
    dialect_central: "중부 Huế",
    dialect_strict: "표준 엄격",
    btn_reverify: "다시 확정 기록",
    passage_title_hint: "지문 제목",
    session_meta_hint: "학생 · 녹음 시간 · ASR",
    btn_play_full: "▶ 전체 녹음 재생",
    btn_stop_audio: "■ 정지",
    legend_correct: "정확",
    legend_regional: "방언 변이 (제외)",
    legend_selfcorr: "자기 수정 (인정)",
    legend_tone: "성조 오류",
    legend_rime: "운 오류",
    legend_onset: "초성 혼동",
    legend_omission: "생략",
    legend_insertion: "삽입",
    inspector_empty: "왼쪽 오류 맵에서 단어를 클릭하면 해당 구간의 오디오가 재생되고 베트남어 초성·운·성조 분해 결과와 1탭 판정 변경 버튼이 표시됩니다.",
    insp_ref_label: "지문 기준 (Reference)",
    insp_hyp_label: "학생 발화 (ASR)",
    insp_phon_placeholder: "초성 · 운 · 성조",
    btn_play_word: "🔊 이 단어 오디오 재생",
    insp_auto_label: "AI 초기 판정:",
    insp_eff_label: "현재 유효 판정:",
    insp_note_label: "교사 판정 메모 (감사 로그에 기록)",
    insp_note_placeholder: "예: 주변 소음으로 인한 ASR 오인식, 학생 발음 정확함",
    insp_override_hint: "한 탭으로 판정 뒤집기 (즉시 WCPM 재계산)",
    ovr_correct: "✓ 정확으로 인정",
    ovr_variant: "◎ 방언 변이 제외",
    ovr_sc: "↺ 자기 수정 인정",
    ovr_tone: "성조 오류",
    ovr_rime: "운 오류",
    ovr_onset: "초성 혼동",
    ovr_omit: "생략",
    ovr_reset: "↺ AI 초기값 복원",
    audit_badge_ok: "✓ SHA-256 해시 체인 무결성 검증됨 (Append-Only)",
    audit_badge_bad: "⚠ 무결성 경고",
    th_time: "시각 (UTC)",
    th_actor: "수행자",
    th_event: "이벤트",
    th_change: "변경 전 → 변경 후",
    th_reason: "사유 / 메모",
    th_hash: "해시",
    offline_eyebrow: "오프라인 대기열",
    offline_title: "오프라인 보관 대기열",
    offline_desc: "네트워크 연결 없이 브라우저에 안전하게 보관된 녹음입니다. 온라인 복구 시 일괄 채점할 수 있습니다.",
    btn_sync_offline: "☁ 온라인 동기화 및 채점 실행",
    setup_title: "1. 스크리닝 세션 설정",
    rec_student_label: "학생 선택",
    rec_passage_label: "학년·학기 지문 선택",
    rec_dialect_label: "지역 방언 프로필",
    dialect_opt_south: "남부 방언 (호치민시 — hỏi↔ngã, v↔d↔gi 제외)",
    dialect_opt_north: "북부 방언 (하노이 — tr↔ch, s↔x, r↔d↔gi 제외)",
    dialect_opt_central: "중부 방언 (후에 — hỏi↔ngã 제외)",
    dialect_opt_strict: "표준 철자 엄격 모드",
    rec_scenario_label: "녹음 시뮬레이션 프로필 (마이크 미연결·데모용)",
    scen_typical: "표준 남부 초등학생 (방언 변이 + 성조·운·초성 오류 혼합)",
    scen_fluent: "유창한 남부 학생 (방언 변이만 다수 — 오탐 방지 검증)",
    scen_atrisk: "집중 지원 필요 학생 (성조·운 뒤집힘·생략 다수)",
    offline_toggle: "오프라인 교실 모드 시뮬레이션",
    offline_toggle_hint: "(녹음 완료 시 서버 전송 대신 로컬 보관함에 저장)",
    btn_launch_child: "🎙 아동 낭독 화면 시작 (점수 비노출 모드)",
    preview_eyebrow: "지문 미리보기",
    preview_title: "지문 미리보기",
    btn_export_csv: "⬇ 학급 결과 CSV 다운로드",
    btn_new_screening: "+ 새 낭독 검사 시작",
    dash_kpi_avg: "학급 평균 WCPM",
    dash_kpi_on_track: "양호 (On Track)",
    dash_kpi_watch: "관찰 필요 (Watch)",
    dash_kpi_at_risk: "집중 지원 (At Risk)",
    dash_sub_grade_ok: "학년 기준 충족",
    dash_sub_watch_ok: "월간 추적·소그룹 권장",
    errors_title: "학급 반복 오류 유형 집계",
    recs_title: "자동 생성 소그룹 지도 제안",
    students_title: "학생별 최신 스크리닝 현황",
    students_hint: "학생을 클릭하면 오류 맵 또는 학부모 리포트로 이동합니다.",
    th_code: "학번",
    th_name: "학생 이름",
    th_acc: "정확도",
    th_risk: "위험 구간",
    th_dialect: "방언 제외",
    th_toperr: "주요 오류",
    th_status: "검수 상태",
    th_actions: "작업",
    btn_error_map: "오류 맵",
    btn_parent: "학부모",
    parent_desc: "로그인 없이 안전 토큰 URL로 열람하며, 월간 추이·가정 연습 3가지·'의학적 진단 아님' 고지가 포함됩니다.",
    btn_copy_zalo: "🔗 Zalo 링크 복사",
    btn_download_pdf: "📄 베트남어 PDF 다운로드",
    parent_banner: "⚠ KHÔNG PHẢI CHẨN ĐOÁN Y KHOA · 의학적 진단 아님",
    parent_kpi_wcpm: "Tốc độ đọc đúng (WCPM)",
    parent_kpi_acc: "Độ chính xác (정확도)",
    parent_kpi_dialect: "Biến thể vùng miền miễn trừ (방언 제외)",
    parent_h3_trend: "1. Tiến bộ đọc theo tháng · 월간 재검사 추이",
    parent_h3_tips: "2. Ba bài tập luyện đọc tại nhà (15 phút/ngày) · 가정 연습 3가지",
    parent_share_label: "Zalo 공유 토큰 링크",
    btn_open_standalone: "↗ 학부모 전용 화면 새 창",
    child_sub_greeting: "Con đọc to, rõ ràng và bình tĩnh nhé! (점수·오류 비노출 안전 화면)",
    btn_close: "닫기",
    child_status_ready: "준비됨 — 아래 버튼을 눌러 낭독을 시작하세요",
    btn_start_rec: "🎙 낭독 녹음 시작 (Bắt đầu đọc)",
    btn_finish_rec: "✓ 낭독 완료 및 저장 (Hoàn thành)",
  },
};

Object.keys(I18N_VI_FIRST).forEach((lang) => Object.assign(I18N[lang], I18N_VI_FIRST[lang]));

function $(id) {
  return document.getElementById(id);
}

function showToast(message) {
  const el = $("toast");
  el.textContent = message;
  el.classList.remove("hidden");
  clearTimeout(el._timer);
  el._timer = setTimeout(() => el.classList.add("hidden"), 3400);
}

async function api(url, options = {}) {
  const resp = await fetch(url, options);
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const err = await resp.json();
      detail = err.detail || detail;
    } catch (_) {}
    throw new Error(detail);
  }
  return resp.json();
}

function catLabel(cat) {
  const m = CATEGORY_META[cat];
  if (!m) return cat;
  return state.lang === "vi" ? m.vi : m.ko;
}

function riskLabel(band) {
  const m = RISK_META[band] || RISK_META.unscreened;
  return state.lang === "vi" ? m.vi : m.ko;
}

function formatPhonology(ph) {
  if (!ph || !ph.normalized) return "—";
  const onset = ph.onset || "∅";
  const rime = ph.rime || "—";
  const tone = (TONE_NAMES[state.lang] || TONE_NAMES.vi)[ph.tone] || ph.tone;
  return `[${onset}] + [${rime}] · ${tone}`;
}

function applyI18n() {
  const dict = I18N[state.lang] || I18N.vi;
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (dict[key]) el.textContent = dict[key];
  });
  document.querySelectorAll("[data-i18n-ph]").forEach((el) => {
    const key = el.getAttribute("data-i18n-ph");
    if (dict[key]) el.setAttribute("placeholder", dict[key]);
  });
  document.documentElement.lang = state.lang;
  $("lang-label").textContent = state.lang === "ko" ? "KO → VI" : "VI → KO";
  document.querySelectorAll(".ko-only").forEach((el) => {
    el.classList.toggle("hidden", state.lang !== "ko");
  });
}

function switchTab(tabName) {
  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === tabName);
  });
  document.querySelectorAll(".view-section").forEach((sec) => {
    sec.classList.toggle("active", sec.id === `view-${tabName}`);
  });

  if (tabName === "dashboard") {
    loadDashboard();
  } else if (tabName === "parent") {
    const selId = Number($("parent-student-select").value) || state.bootstrap?.students?.[0]?.id;
    if (selId) loadParentReportForStudent(selId);
  }
}

/* ==================== BOOTSTRAP & INITIALIZATION ==================== */
async function initApp() {
  loadOfflineQueueFromStorage();
  bindEvents();
  applyI18n();

  // Check if user opened a standalone public parent report URL: /report/{token}
  const pathMatch = window.location.pathname.match(/^\/report\/([^/]+)$/);
  if (pathMatch) {
    const token = decodeURIComponent(pathMatch[1]);
    $("topbar").classList.add("hidden");
    $("parent-admin-toolbar").classList.add("hidden");
    switchTab("parent");
    await loadParentReportByToken(token);
    return;
  }

  try {
    state.bootstrap = await api("/api/bootstrap");
    populateSelectors();

    // Default to flagship student's latest December session (pending_review) for immediate demo impact
    const sessions = state.bootstrap.recent_sessions || [];
    const flagship = sessions.find((s) => s.student_code === "HS-2A-01") || sessions[0];
    if (flagship) {
      $("session-select").value = String(flagship.id);
      await loadSessionDetail(flagship.id);
    }
    updatePassagePreview();
  } catch (err) {
    showToast(L(`초기 로딩 오류: ${err.message}`, `Lỗi tải dữ liệu ban đầu: ${err.message}`));
  }
}

function populateSelectors() {
  const { students, passages, recent_sessions } = state.bootstrap;

  // Session selector
  const sessSel = $("session-select");
  sessSel.innerHTML = recent_sessions
    .map((s) => {
      const dt = String(s.created_at).slice(0, 10);
      return `<option value="${s.id}">${s.student_name} (${s.student_code}) · ${dt} · ${s.wcpm} WCPM</option>`;
    })
    .join("");

  // Recording student selector
  const recSt = $("rec-student");
  recSt.innerHTML = students
    .map((st) => `<option value="${st.id}">${st.full_name} (${st.student_code})</option>`)
    .join("");

  // Parent student selector
  const parSt = $("parent-student-select");
  parSt.innerHTML = students
    .map((st) => `<option value="${st.id}">${st.full_name} (${st.student_code})</option>`)
    .join("");

  // Passage selector
  const recPas = $("rec-passage");
  recPas.innerHTML = passages
    .map((p) => `<option value="${p.id}">[${p.difficulty_level}] ${p.title} (${p.word_count}${L("음절", " tiếng")})</option>`)
    .join("");
  // Default to Grade 2 Sem 1 flagship passage
  if (passages.length > 1) {
    recPas.value = String(passages[1].id);
  }
}

/* ==================== VIEW 1: ERROR MAP & AUDITABLE SCORE ==================== */
async function loadSessionDetail(sessionId, deltaInfo = null) {
  try {
    const data = await api(`/api/sessions/${sessionId}`);
    state.activeSession = data;
    renderSessionDetail(data, deltaInfo);
  } catch (err) {
    showToast(L(`세션 조회 오류: ${err.message}`, `Lỗi tải phiên sàng lọc: ${err.message}`));
  }
}

function renderSessionDetail(sess, deltaInfo = null) {
  // Dialect Bar
  $("dialect-active-title").textContent = L(
    `${sess.dialect_name_ko} (${sess.dialect_name_vi})`,
    `${sess.dialect_name_vi} — miễn trừ biến thể vùng miền`
  );
  document.querySelectorAll("#dialect-switcher .dialect-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.dialect === sess.dialect_profile);
  });

  const deltaEl = $("dialect-delta-banner");
  if (deltaInfo && deltaInfo.previous && deltaInfo.current) {
    const p = deltaInfo.previous;
    const c = deltaInfo.current;
    deltaEl.innerHTML = `
      <div>
        <strong>${L("방언 프로필 재해석 완료:", "Đã diễn giải lại theo phương ngữ:")}</strong>
        ${dialectLabel(p.dialect_profile)} → ${dialectLabel(c.dialect_profile)} |
        WCPM <strong>${p.wcpm} → ${c.wcpm}</strong> |
        ${L("정확도", "Độ chính xác")} <strong>${p.accuracy_pct}% → ${c.accuracy_pct}%</strong> |
        ${L("방언 변이 제외", "Biến thể vùng miền miễn trừ")} <strong>${L(`${p.dialect_excluded_count}건 → ${c.dialect_excluded_count}건`, `${p.dialect_excluded_count} → ${c.dialect_excluded_count} tiếng`)}</strong> |
        ${L("위험구간", "Mức theo dõi")} <strong>${riskLabel(p.risk_band)} → ${riskLabel(c.risk_band)}</strong>
      </div>
      <button class="btn btn-outline btn-xs" style="margin:0;color:#fff;border-color:#475569;background:transparent;" onclick="document.getElementById('dialect-delta-banner').classList.add('hidden')">${L("닫기", "Đóng")}</button>
    `;
    deltaEl.classList.remove("hidden");
  } else {
    deltaEl.classList.add("hidden");
  }

  // KPIs
  $("kpi-wcpm").textContent = `${sess.wcpm}`;
  $("kpi-wcpm-sub").textContent = L(
    `${sess.effective_correct_count} / ${sess.total_ref_words} 음절 (${sess.duration_sec}초)`,
    `${sess.effective_correct_count} / ${sess.total_ref_words} tiếng (${sess.duration_sec} giây)`
  );
  $("kpi-accuracy").textContent = `${sess.accuracy_pct}%`;
  $("kpi-accuracy-sub").textContent = L(
    `교사 판정 수정: ${sess.teacher_override_count}건`,
    `Giáo viên đã chỉnh: ${sess.teacher_override_count} tiếng`
  );

  const riskCard = $("kpi-risk-card");
  riskCard.className = `kpi-card ${(RISK_META[sess.risk_band] || {}).cls || ""}`;
  $("kpi-risk").textContent = riskLabel(sess.risk_band);
  $("kpi-risk-sub").textContent = L(
    `${sess.passage_grade}학년 ${sess.passage_semester}학기 기준`,
    `Chuẩn khối ${sess.passage_grade} · học kỳ ${sess.passage_semester}`
  );

  $("kpi-dialect-excluded").textContent = L(`${sess.dialect_excluded_count}건`, `${sess.dialect_excluded_count} tiếng`);
  $("kpi-self-corr").textContent = L(
    `자기 수정 인정: ${sess.self_correction_count}건`,
    `Tự sửa được công nhận: ${sess.self_correction_count}`
  );

  const isReviewed = sess.status === "reviewed";
  $("kpi-status").textContent = isReviewed
    ? L("✓ 교사 확정됨", "✓ Giáo viên đã xác nhận")
    : L("● 검수 대기", "● Chờ giáo viên duyệt");
  $("btn-finalize-session").textContent = isReviewed
    ? L(I18N.ko.btn_reverify, I18N.vi.btn_reverify)
    : L(I18N.ko.btn_verify, I18N.vi.btn_verify);

  // Passage Header & Audio
  $("passage-title-display").textContent = sess.passage_title;
  $("session-meta-line").textContent = `${sess.student_name} (${sess.student_code}) · ${String(sess.created_at).slice(0, 10)} · ASR: ${sess.asr_provider}`;

  const audioEl = $("session-audio");
  if (sess.audio_url && audioEl.getAttribute("src") !== sess.audio_url) {
    audioEl.src = sess.audio_url;
  }

  // Render Interactive Token Map
  const mapEl = $("token-map");
  mapEl.innerHTML = "";
  sess.tokens.forEach((tok) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `token-pill cat-${tok.effective_category}`;
    btn.dataset.tokenId = String(tok.id);
    if (state.selectedTokenId === tok.id) {
      btn.classList.add("selected");
    }

    const displayRef = tok.ref_word || `(+${tok.hyp_word})`;
    let subText = "";
    if (tok.effective_category === "omission") {
      subText = L("생략", "bỏ sót");
    } else if (tok.effective_category === "insertion") {
      subText = L("삽입", "thêm");
    } else if (tok.hyp_word && tok.ref_word && tok.hyp_word.toLowerCase() !== tok.ref_word.toLowerCase()) {
      subText = tok.hyp_word;
    } else if (tok.effective_category === "regional_variant") {
      subText = tok.hyp_word || L("방언", "vùng miền");
    } else if (tok.effective_category === "self_correction") {
      subText = tok.hyp_word || L("자수정", "tự sửa");
    }

    btn.innerHTML = `
      ${tok.teacher_override_category ? `<span class="tok-override-dot">${L("교사", "GV")}</span>` : ""}
      <span class="tok-ref">${displayRef}</span>
      ${subText ? `<span class="tok-hyp">${subText}</span>` : ""}
    `;
    btn.addEventListener("click", () => selectToken(tok.id, true));
    mapEl.appendChild(btn);
  });

  // Error summary pills
  const errEl = $("session-error-summary");
  const errEntries = Object.entries(sess.error_summary || {});
  errEl.innerHTML = errEntries
    .map(([k, v]) => `<span class="err-stat-pill">${catLabel(k)}: <strong>${v}</strong></span>`)
    .join("");

  // Refresh selected token inspector if still in this session
  const foundSelected = sess.tokens.find((t) => t.id === state.selectedTokenId);
  if (foundSelected) {
    renderTokenInspector(foundSelected);
  } else {
    // Auto-select the first interesting non-correct token so the inspector is immediately alive!
    const firstInteresting = sess.tokens.find((t) => t.effective_category !== "correct") || sess.tokens[0];
    if (firstInteresting) {
      state.selectedTokenId = firstInteresting.id;
      renderTokenInspector(firstInteresting);
      const pill = mapEl.querySelector(`[data-token-id="${firstInteresting.id}"]`);
      if (pill) pill.classList.add("selected");
    }
  }

  // Render Append-Only Audit Log
  $("audit-integrity-badge").textContent = sess.audit_integrity_valid
    ? L(I18N.ko.audit_badge_ok, I18N.vi.audit_badge_ok)
    : L(I18N.ko.audit_badge_bad, I18N.vi.audit_badge_bad);

  const tbody = $("audit-log-tbody");
  tbody.innerHTML = (sess.audit_logs || [])
    .map((log) => {
      const prevStr = log.previous_value
        ? Object.entries(log.previous_value)
            .filter(([k]) => ["word", "effective_category", "dialect_profile", "wcpm", "risk_band", "status"].includes(k))
            .map(([k, v]) => `${auditKey(k)}:${auditValue(k, v)}`)
            .join(", ")
        : "—";
      const newStr = Object.entries(log.new_value || {})
        .filter(([k]) => ["word", "effective_category", "dialect_profile", "wcpm", "risk_band", "status"].includes(k))
        .map(([k, v]) => `${auditKey(k)}:${auditValue(k, v)}`)
        .join(", ");
      return `
        <tr>
          <td>${String(log.created_at).replace("T", " ").replace("Z", "")}</td>
          <td><strong>${log.actor_name}</strong></td>
          <td><span class="tag-chip">${auditEvent(log.action_type)}</span></td>
          <td>${prevStr} → <strong>${newStr}</strong></td>
          <td>${log.reason || "—"}</td>
          <td><span class="hash-code">${log.entry_hash}</span></td>
        </tr>
      `;
    })
    .join("");
}

function selectToken(tokenId, autoPlay = false) {
  state.selectedTokenId = tokenId;
  document.querySelectorAll("#token-map .token-pill").forEach((el) => {
    el.classList.toggle("selected", Number(el.dataset.tokenId) === tokenId);
  });

  const tok = state.activeSession?.tokens?.find((t) => t.id === tokenId);
  if (!tok) return;
  renderTokenInspector(tok);
  if (autoPlay) {
    playTokenAudio(tok);
  }
}

function renderTokenInspector(tok) {
  $("inspector-empty").classList.add("hidden");
  $("inspector-content").classList.remove("hidden");

  $("insp-ref-word").textContent = tok.ref_word || L("(없음)", "(không có)");
  $("insp-hyp-word").textContent = tok.hyp_word || L("(생략됨)", "(bỏ sót)");
  $("insp-ref-phon").textContent = formatPhonology(tok.ref_phonology);
  $("insp-hyp-phon").textContent = formatPhonology(tok.hyp_phonology);

  const sSec = ((tok.start_ms || 0) / 1000).toFixed(2);
  const eSec = ((tok.end_ms || 500) / 1000).toFixed(2);
  $("insp-time-range").textContent = `${sSec}s – ${eSec}s`;

  $("insp-auto-cat").textContent = catLabel(tok.auto_category);
  $("insp-eff-cat").textContent = tok.teacher_override_category
    ? `${catLabel(tok.effective_category)} ${L("(교사 수정됨)", "(GV đã chỉnh)")}`
    : catLabel(tok.effective_category);

  const ruleBox = $("insp-dialect-rule");
  if (tok.dialect_rule_code) {
    const prof = state.bootstrap?.dialect_profiles?.[state.activeSession.dialect_profile];
    const matched = prof?.rules?.find((r) => r.code === tok.dialect_rule_code);
    ruleBox.innerHTML = matched
      ? `<strong>${L("방언 규칙 적용", "Áp dụng quy tắc phương ngữ")} (${matched.code}):</strong> ${L(matched.explanation, matched.explanation_vi || matched.explanation)}`
      : `<strong>${L("방언 규칙 적용:", "Áp dụng quy tắc phương ngữ:")}</strong> ${tok.dialect_rule_code}`;
    ruleBox.classList.remove("hidden");
  } else {
    ruleBox.classList.add("hidden");
  }

  $("insp-teacher-note").value = tok.teacher_note || "";
}

function playTokenAudio(tok) {
  const audioEl = $("session-audio");
  if (!audioEl || !audioEl.src) return;

  clearTimeout(state.audioStopTimer);
  const startSec = Math.max(0, ((tok.start_ms || 0) - 80) / 1000);
  const endSec = Math.max(startSec + 0.35, ((tok.end_ms || 500) + 120) / 1000);
  const durationMs = Math.max(350, (endSec - startSec) * 1000);

  const pill = document.querySelector(`#token-map [data-token-id="${tok.id}"]`);
  document.querySelectorAll(".token-pill.playing").forEach((el) => el.classList.remove("playing"));
  if (pill) pill.classList.add("playing");

  const startPlayback = () => {
    try {
      audioEl.currentTime = startSec;
      audioEl.play().catch(() => {});
      state.audioStopTimer = setTimeout(() => {
        audioEl.pause();
        if (pill) pill.classList.remove("playing");
      }, durationMs);
    } catch (_) {}
  };

  if (audioEl.readyState >= 1) {
    startPlayback();
  } else {
    audioEl.addEventListener("loadedmetadata", startPlayback, { once: true });
    audioEl.load();
  }
}

async function handleTokenOverride(category) {
  if (!state.activeSession || !state.selectedTokenId) return;
  const note = $("insp-teacher-note").value.trim() || null;
  const overrideVal = category === "__RESET__" ? null : category;

  try {
    const updated = await api(
      `/api/sessions/${state.activeSession.id}/tokens/${state.selectedTokenId}`,
      {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          override_category: overrideVal,
          teacher_note: note,
          actor_name: state.activeSession.teacher_name || "Cô Nguyễn Thị Mai",
        }),
      }
    );
    state.activeSession = updated;
    renderSessionDetail(updated);
    const d = updated.last_delta;
    showToast(
      L(
        `교사 판정 반영 완료! WCPM ${d.previous.wcpm} → ${d.current.wcpm} | 정확도 ${d.previous.accuracy_pct}% → ${d.current.accuracy_pct}%`,
        `Đã ghi nhận phán định của giáo viên: WCPM ${d.previous.wcpm} → ${d.current.wcpm} | độ chính xác ${d.previous.accuracy_pct}% → ${d.current.accuracy_pct}%`
      )
    );
  } catch (err) {
    showToast(L(`판정 저장 오류: ${err.message}`, `Lỗi lưu phán định: ${err.message}`));
  }
}

async function handleDialectSwitch(newDialect) {
  if (!state.activeSession || state.activeSession.dialect_profile === newDialect) return;
  try {
    const updated = await api(`/api/sessions/${state.activeSession.id}/dialect`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        dialect_profile: newDialect,
        actor_name: state.activeSession.teacher_name || "Cô Nguyễn Thị Mai",
      }),
    });
    state.activeSession = updated;
    renderSessionDetail(updated, updated.dialect_comparison_delta);
    showToast(L(`방언 프로필 전환 완료 (${updated.dialect_name_ko})`, `Đã chuyển cấu hình phương ngữ (${updated.dialect_name_vi || updated.dialect_name_ko})`));
  } catch (err) {
    showToast(L(`방언 전환 오류: ${err.message}`, `Lỗi chuyển phương ngữ: ${err.message}`));
  }
}

async function handleFinalizeSession() {
  if (!state.activeSession) return;
  try {
    const updated = await api(`/api/sessions/${state.activeSession.id}/finalize`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        actor_name: state.activeSession.teacher_name || "Cô Nguyễn Thị Mai",
        reason: L("단어별 오디오 검수 및 판정 확정", "Giáo viên nghe lại từng tiếng và xác nhận phán định"),
      }),
    });
    state.activeSession = updated;
    renderSessionDetail(updated);
    showToast(L("교사 판정이 확정되어 감사 로그에 기록되었습니다.", "Phán định đã được xác nhận và ghi vào nhật ký kiểm toán."));
  } catch (err) {
    showToast(L(`확정 오류: ${err.message}`, `Lỗi xác nhận: ${err.message}`));
  }
}

/* ==================== VIEW 2: READ & RECORD (CHILD MODE + OFFLINE QUEUE) ==================== */
function updatePassagePreview() {
  const pid = Number($("rec-passage").value);
  const p = state.bootstrap?.passages?.find((item) => item.id === pid);
  if (!p) return;
  $("preview-passage-title").textContent = `${p.title} (${p.difficulty_level})`;
  $("preview-passage-text").textContent = p.text_vi;
  $("preview-passage-ko").textContent = p.text_ko_summary;
  $("preview-passage-tags").innerHTML = (p.target_phonemes || [])
    .map((t) => `<span class="tag-chip">${t}</span>`)
    .join("");
}

function openChildMode() {
  const stId = Number($("rec-student").value);
  const pid = Number($("rec-passage").value);
  const st = state.bootstrap?.students?.find((s) => s.id === stId);
  const p = state.bootstrap?.passages?.find((item) => item.id === pid);
  if (!st || !p) return;

  $("child-student-greeting").textContent = `Chào ${st.full_name}! 🌟`;
  $("child-passage-title").textContent = p.title;
  $("child-passage-body").textContent = p.text_vi;
  $("child-timer-fill").style.width = "0%";
  $("child-timer-text").textContent = "00:00 / 01:00";
  $("child-rec-status").textContent = L(I18N.ko.child_status_ready, I18N.vi.child_status_ready);
  $("btn-start-rec").classList.remove("hidden");
  $("btn-finish-rec").classList.add("hidden");
  $("child-waveform").classList.remove("active");
  $("child-overlay").classList.remove("hidden");
}

function closeChildMode() {
  clearInterval(state.recordingTimer);
  if (state.mediaRecorder && state.mediaRecorder.state !== "inactive") {
    try { state.mediaRecorder.stop(); } catch (_) {}
  }
  $("child-waveform").classList.remove("active");
  $("child-overlay").classList.add("hidden");
}

async function startChildRecording() {
  state.recordingSeconds = 0;
  state.recordedChunks = [];
  state.mediaRecorder = null;

  $("btn-start-rec").classList.add("hidden");
  $("btn-finish-rec").classList.remove("hidden");
  $("child-waveform").classList.add("active");
  $("child-rec-status").textContent = L("Con đọc rất tốt! 낭독 녹음 중...", "Con đọc rất tốt! Đang ghi âm...");

  // Try real browser microphone; seamlessly fall back to demo voice synthesis if unavailable
  if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream);
      mr.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) state.recordedChunks.push(e.data);
      };
      mr.start();
      state.mediaRecorder = mr;
    } catch (_) {
      // No mic permission or headless browser: proceed seamlessly with simulated reading
      state.mediaRecorder = null;
    }
  }

  clearInterval(state.recordingTimer);
  state.recordingTimer = setInterval(() => {
    state.recordingSeconds += 1;
    const pct = Math.min(100, (state.recordingSeconds / 60) * 100);
    const mm = String(Math.floor(state.recordingSeconds / 60)).padStart(2, "0");
    const ss = String(state.recordingSeconds % 60).padStart(2, "0");
    $("child-timer-fill").style.width = `${pct}%`;
    $("child-timer-text").textContent = `${mm}:${ss} / 01:00`;
    if (state.recordingSeconds >= 60) {
      finishChildRecording();
    }
  }, 1000);
}

async function finishChildRecording() {
  clearInterval(state.recordingTimer);
  $("child-waveform").classList.remove("active");

  let audioBlob = null;
  if (state.mediaRecorder && state.mediaRecorder.state !== "inactive") {
    await new Promise((resolve) => {
      state.mediaRecorder.onstop = () => {
        if (state.recordedChunks.length > 0) {
          audioBlob = new Blob(state.recordedChunks, { type: "audio/webm" });
        }
        try {
          state.mediaRecorder.stream.getTracks().forEach((t) => t.stop());
        } catch (_) {}
        resolve();
      };
      state.mediaRecorder.stop();
    });
  }

  const studentId = Number($("rec-student").value);
  const passageId = Number($("rec-passage").value);
  const dialectProfile = $("rec-dialect").value;
  const demoScenario = $("rec-scenario").value;
  const isOffline = $("toggle-offline-sim").checked || !navigator.onLine;
  // Use realistic reading duration if user finished quickly during demo
  const effectiveDuration = state.recordingSeconds >= 12 ? state.recordingSeconds : 54.0;

  closeChildMode();

  if (isOffline) {
    const st = state.bootstrap?.students?.find((s) => s.id === studentId);
    const p = state.bootstrap?.passages?.find((item) => item.id === passageId);
    state.offlineQueue.push({
      id: Date.now(),
      student_id: studentId,
      student_name: st?.full_name || `Student #${studentId}`,
      passage_id: passageId,
      passage_title: p?.title || `Passage #${passageId}`,
      dialect_profile: dialectProfile,
      duration_sec: effectiveDuration,
      demo_scenario: demoScenario,
      recorded_at: new Date().toISOString(),
    });
    saveOfflineQueueToStorage();
    renderOfflineQueue();
    showToast(L("오프라인 모드: 녹음이 로컬 대기열에 안전하게 보관되었습니다!", "Chế độ ngoại tuyến: bản ghi đã được lưu an toàn vào hàng đợi trên máy!"));
    return;
  }

  try {
    showToast(L("음절 정렬 및 방언 필터 채점 중...", "Đang căn chỉnh từng tiếng và chấm điểm qua bộ lọc phương ngữ..."));
    let created;
    if (audioBlob && audioBlob.size > 200) {
      const fd = new FormData();
      fd.append("student_id", String(studentId));
      fd.append("passage_id", String(passageId));
      fd.append("dialect_profile", dialectProfile);
      fd.append("duration_sec", String(effectiveDuration));
      fd.append("demo_scenario", demoScenario);
      fd.append("audio", audioBlob, "child_reading.webm");
      created = await api("/api/sessions", { method: "POST", body: fd });
    } else {
      created = await api("/api/sessions/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          student_id: studentId,
          passage_id: passageId,
          dialect_profile: dialectProfile,
          duration_sec: effectiveDuration,
          demo_scenario: demoScenario,
          offline_synced: false,
        }),
      });
    }

    // Refresh bootstrap session list and open newly scored Error Map!
    state.bootstrap = await api("/api/bootstrap");
    populateSelectors();
    $("session-select").value = String(created.id);
    state.activeSession = created;
    state.selectedTokenId = null;
    switchTab("review");
    renderSessionDetail(created);
    showToast(
      L(
        `새 낭독 분석 완료! (${created.wcpm} WCPM · 방언 제외 ${created.dialect_excluded_count}건)`,
        `Đã phân tích bản đọc mới (${created.wcpm} WCPM · miễn trừ ${created.dialect_excluded_count} biến thể vùng miền)`
      )
    );
  } catch (err) {
    showToast(L(`채점 오류: ${err.message}`, `Lỗi chấm điểm: ${err.message}`));
  }
}

function loadOfflineQueueFromStorage() {
  try {
    const raw = localStorage.getItem(OFFLINE_STORAGE_KEY);
    state.offlineQueue = raw ? JSON.parse(raw) : [];
  } catch (_) {
    state.offlineQueue = [];
  }
  renderOfflineQueue();
}

function saveOfflineQueueToStorage() {
  try {
    localStorage.setItem(OFFLINE_STORAGE_KEY, JSON.stringify(state.offlineQueue));
  } catch (_) {}
}

function renderOfflineQueue() {
  const count = state.offlineQueue.length;
  const badge = $("offline-queue-badge");
  const card = $("offline-queue-card");
  if (count === 0) {
    badge.classList.add("hidden");
    card.classList.add("hidden");
    return;
  }
  badge.textContent = String(count);
  badge.classList.remove("hidden");
  card.classList.remove("hidden");
  $("offline-queue-title").textContent = L(`오프라인 보관 대기열 (${count}건)`, `Hàng đợi ngoại tuyến (${count})`);
  $("offline-queue-list").innerHTML = state.offlineQueue
    .map(
      (item) =>
        `<li><strong>${item.student_name}</strong> · ${item.passage_title} (${item.dialect_profile}, ${item.duration_sec}${L("초", " giây")})</li>`
    )
    .join("");
}

async function syncOfflineQueue() {
  if (state.offlineQueue.length === 0) return;
  let lastCreated = null;
  const remaining = [];
  for (const item of state.offlineQueue) {
    try {
      lastCreated = await api("/api/sessions/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          student_id: item.student_id,
          passage_id: item.passage_id,
          dialect_profile: item.dialect_profile,
          duration_sec: item.duration_sec,
          demo_scenario: item.demo_scenario,
          offline_synced: true,
        }),
      });
    } catch (_) {
      remaining.push(item);
    }
  }
  state.offlineQueue = remaining;
  saveOfflineQueueToStorage();
  renderOfflineQueue();

  if (lastCreated) {
    state.bootstrap = await api("/api/bootstrap");
    populateSelectors();
    $("session-select").value = String(lastCreated.id);
    state.activeSession = lastCreated;
    state.selectedTokenId = null;
    switchTab("review");
    renderSessionDetail(lastCreated);
    showToast(L("오프라인 보관 녹음 동기화 및 채점이 완료되었습니다!", "Đã đồng bộ và chấm điểm bản ghi lưu ngoại tuyến!"));
  }
}

/* ==================== VIEW 3: CLASSROOM DASHBOARD ==================== */
async function loadDashboard() {
  const classId = state.bootstrap?.classrooms?.[0]?.id || 1;
  try {
    const data = await api(`/api/classrooms/${classId}/dashboard`);
    state.dashboard = data;
    renderDashboard(data);
  } catch (err) {
    showToast(L(`대시보드 로딩 오류: ${err.message}`, `Lỗi tải bảng điều khiển: ${err.message}`));
  }
}

function renderDashboard(data) {
  const { classroom, summary, recurring_errors, teaching_recommendations, students } = data;
  $("dash-classroom-meta").textContent = L(
    `${classroom.school_name} · Lớp ${classroom.name} (${classroom.grade}학년 ${classroom.semester}학기) · 담당: ${classroom.teacher_name}`,
    `${classroom.school_name} · Lớp ${classroom.name} (khối ${classroom.grade} · học kỳ ${classroom.semester}) · GV chủ nhiệm: ${classroom.teacher_name}`
  );
  $("dash-avg-wcpm").textContent = `${summary.avg_wcpm}`;
  $("dash-avg-acc").textContent = L(`평균 정확도 ${summary.avg_accuracy_pct}%`, `Độ chính xác trung bình ${summary.avg_accuracy_pct}%`);
  $("dash-cnt-on_track").textContent = L(`${summary.risk_distribution.on_track || 0}명`, `${summary.risk_distribution.on_track || 0} em`);
  $("dash-cnt-watch").textContent = L(`${summary.risk_distribution.watch || 0}명`, `${summary.risk_distribution.watch || 0} em`);
  $("dash-cnt-at_risk").textContent = L(`${summary.risk_distribution.at_risk || 0}명`, `${summary.risk_distribution.at_risk || 0} em`);
  $("dash-dialect-saved").textContent = L(
    `방언 오탐 방지 누적: ${summary.total_dialect_excluded}건`,
    `Đã tránh báo sai do vùng miền: ${summary.total_dialect_excluded} tiếng`
  );

  // Recurring Error Bar Chart
  const maxErr = Math.max(...Object.values(recurring_errors), 1);
  const barsEl = $("dash-error-bars");
  barsEl.innerHTML = Object.entries(recurring_errors)
    .sort((a, b) => b[1] - a[1])
    .filter(([, cnt]) => cnt > 0)
    .map(([key, cnt]) => {
      const pct = Math.round((cnt / maxErr) * 100);
      const color = (CATEGORY_META[key] || {}).color || "#0F766E";
      return `
        <div class="bar-row">
          <div class="bar-row-head">
            <span>${catLabel(key)}</span>
            <span>${L(`${cnt}건`, `${cnt} lượt`)}</span>
          </div>
          <div class="bar-track">
            <div class="bar-fill" style="width:${pct}%;background:${color};"></div>
          </div>
        </div>
      `;
    })
    .join("");

  // Instructional Recommendations
  const recEl = $("dash-recommendations");
  recEl.innerHTML = (teaching_recommendations || [])
    .slice(0, 3)
    .map(
      (rec) => `
      <div class="rec-card">
        <div class="rec-title">${L(rec.focus_ko, rec.focus_vi || rec.focus_ko)} ${L(`(${rec.total_occurrences}회 발생)`, `(${rec.total_occurrences} lượt)`)}</div>
        <div class="rec-activity">${L(rec.activity_ko, rec.activity_vi || rec.activity_ko)}</div>
        <div class="student-chips">
          ${rec.affected_students.map((name) => `<span class="student-chip">${name}</span>`).join("")}
        </div>
      </div>
    `
    )
    .join("");

  // Student Roster Table
  const tbody = $("dash-student-tbody");
  tbody.innerHTML = students
    .map((s) => {
      const rm = RISK_META[s.risk_band] || RISK_META.unscreened;
      return `
        <tr>
          <td><code>${s.student_code}</code></td>
          <td><strong>${s.student_name}</strong></td>
          <td><strong>${s.wcpm ?? "—"}</strong></td>
          <td>${s.accuracy_pct != null ? `${s.accuracy_pct}%` : "—"}</td>
          <td><span class="risk-pill ${rm.cls}">${riskLabel(s.risk_band)}</span></td>
          <td>${s.dialect_excluded_count ?? 0}${L("건", " tiếng")}</td>
          <td>${s.top_error && s.top_error !== "none" ? catLabel(s.top_error) : "—"}</td>
          <td>${s.status === "reviewed" ? L("✓ 확정", "✓ Đã xác nhận") : L("● 대기", "● Chờ duyệt")}</td>
          <td>
            <button class="btn btn-outline btn-xs" style="margin:0;" onclick="window.openStudentSession(${s.session_id})">${L(I18N.ko.btn_error_map, I18N.vi.btn_error_map)}</button>
            <button class="btn btn-teal btn-xs" style="margin:0;" onclick="window.openStudentParentReport(${s.student_id})">${L(I18N.ko.btn_parent, I18N.vi.btn_parent)}</button>
          </td>
        </tr>
      `;
    })
    .join("");
}

window.openStudentSession = async (sessionId) => {
  if (!sessionId) return;
  $("session-select").value = String(sessionId);
  state.selectedTokenId = null;
  switchTab("review");
  await loadSessionDetail(sessionId);
};

window.openStudentParentReport = async (studentId) => {
  $("parent-student-select").value = String(studentId);
  switchTab("parent");
  await loadParentReportForStudent(studentId);
};

/* ==================== VIEW 4: PARENT REPORT (ZALO / PDF) ==================== */
async function loadParentReportForStudent(studentId) {
  try {
    const tokRes = await api(`/api/students/${studentId}/parent-report-token`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}),
    });
    await loadParentReportByToken(tokRes.token);
  } catch (err) {
    showToast(L(`학부모 리포트 생성 오류: ${err.message}`, `Lỗi tạo báo cáo phụ huynh: ${err.message}`));
  }
}

async function loadParentReportByToken(token) {
  try {
    const data = await api(`/api/parent-reports/${token}`);
    state.activeParentReport = data;
    renderParentReport(data);
  } catch (err) {
    showToast(L(`리포트 열람 오류: ${err.message}`, `Lỗi mở báo cáo: ${err.message}`));
  }
}

function renderParentReport(data) {
  const { student, classroom, session, history, home_practice_tips, disclaimer } = data;
  $("pr-student-name").textContent = `${student.full_name} (${student.student_code})`;
  $("pr-school-meta").textContent = `${classroom.school_name} · Lớp ${classroom.name} · GV: ${classroom.teacher_name}`;

  const rm = RISK_META[session.risk_band] || RISK_META.watch;
  const badge = $("pr-risk-badge");
  badge.className = `parent-risk-badge ${rm.cls}`;
  badge.textContent = L(`${rm.vi} (${rm.ko})`, rm.vi);

  $("pr-disclaimer-vi").textContent = disclaimer.vi;
  $("pr-disclaimer-ko").textContent = disclaimer.ko;

  $("pr-wcpm").textContent = `${session.wcpm} tiếng/phút`;
  $("pr-acc").textContent = `${session.accuracy_pct}%`;
  $("pr-dialect").textContent = `${session.dialect_excluded_count} tiếng`;

  $("pr-share-url").textContent = data.share_url;
  $("btn-download-pdf").href = data.pdf_url;
  $("pr-open-standalone").href = `/report/${data.token}`;

  // Render SVG Monthly Progress Trend Chart
  renderTrendSvg(history || []);

  // Render 3 Home Practice Exercises
  $("pr-tips-grid").innerHTML = (home_practice_tips || [])
    .map(
      (tip) => `
      <div class="tip-card">
        <h4>${tip.title_vi}</h4>
        <p>${tip.desc_vi}</p>
        ${state.lang === "ko" ? `<p class="tip-ko"><strong>${tip.title_ko}:</strong> ${tip.desc_ko}</p>` : ""}
      </div>
    `
    )
    .join("");
}

function renderTrendSvg(history) {
  const wrap = $("pr-trend-chart");
  if (!history.length) {
    wrap.innerHTML = `<p class="meta-line">${L("아직 누적 재검사 이력이 없습니다.", "Chưa có dữ liệu kiểm tra lại theo tháng.")}</p>`;
    return;
  }

  const W = 740;
  const H = 190;
  const padL = 46;
  const padR = 34;
  const padT = 26;
  const padB = 34;
  const maxVal = Math.max(...history.map((h) => Number(h.wcpm)), 65);
  const minVal = 0;

  const coords = history.map((h, i) => {
    const x =
      history.length === 1
        ? W / 2
        : padL + (i / (history.length - 1)) * (W - padL - padR);
    const y = padT + (1 - (Number(h.wcpm) - minVal) / (maxVal - minVal)) * (H - padT - padB);
    return { x, y, ...h };
  });

  const polylinePts = coords.map((c) => `${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(" ");

  wrap.innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" width="100%" height="190" role="img" aria-label="Monthly WCPM Trend">
      <line x1="${padL}" y1="${H - padB}" x2="${W - padR}" y2="${H - padB}" stroke="#CBD5E1" stroke-width="1.5" />
      <line x1="${padL}" y1="${padT}" x2="${W - padR}" y2="${padT}" stroke="#E2E8F0" stroke-dasharray="4 4" />
      ${
        coords.length > 1
          ? `<polyline fill="none" stroke="#0F766E" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" points="${polylinePts}" />`
          : ""
      }
      ${coords
        .map(
          (c) => `
          <circle cx="${c.x}" cy="${c.y}" r="6" fill="#0F766E" stroke="#FFFFFF" stroke-width="2.5" />
          <text x="${c.x}" y="${c.y - 12}" text-anchor="middle" font-size="12" font-weight="700" fill="#14532D">${c.wcpm} WCPM (${c.accuracy_pct}%)</text>
          <text x="${c.x}" y="${H - 10}" text-anchor="middle" font-size="11.5" fill="#475569">${String(c.created_at).slice(0, 10)}</text>
        `
        )
        .join("")}
    </svg>
  `;
}

/* ==================== EVENT BINDINGS ==================== */
function bindEvents() {
  // Navigation tabs
  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });
  $("brand-home").addEventListener("click", () => switchTab("review"));

  // Language switcher
  $("lang-toggle").addEventListener("click", () => {
    state.lang = state.lang === "ko" ? "vi" : "ko";
    applyI18n();
    if (state.activeSession) renderSessionDetail(state.activeSession);
    if (state.dashboard) renderDashboard(state.dashboard);
  });

  // Session picker
  $("session-select").addEventListener("change", (e) => {
    state.selectedTokenId = null;
    loadSessionDetail(Number(e.target.value));
  });

  // Live dialect profile switcher
  document.querySelectorAll("#dialect-switcher .dialect-btn").forEach((btn) => {
    btn.addEventListener("click", () => handleDialectSwitch(btn.dataset.dialect));
  });

  // Master audio controls
  $("btn-play-full").addEventListener("click", () => {
    const audioEl = $("session-audio");
    clearTimeout(state.audioStopTimer);
    audioEl.currentTime = 0;
    audioEl.play().catch(() => showToast(L("오디오 재생 준비 중입니다.", "Đang chuẩn bị phát âm thanh.")));
  });
  $("btn-stop-audio").addEventListener("click", () => {
    const audioEl = $("session-audio");
    clearTimeout(state.audioStopTimer);
    audioEl.pause();
  });

  // Word audio replay & 1-tap override buttons
  $("btn-play-word").addEventListener("click", () => {
    const tok = state.activeSession?.tokens?.find((t) => t.id === state.selectedTokenId);
    if (tok) playTokenAudio(tok);
  });
  document.querySelectorAll("#override-buttons .ovr-btn").forEach((btn) => {
    btn.addEventListener("click", () => handleTokenOverride(btn.dataset.cat));
  });
  $("btn-finalize-session").addEventListener("click", handleFinalizeSession);

  // Read & Record controls
  $("rec-passage").addEventListener("change", updatePassagePreview);
  $("btn-launch-child-mode").addEventListener("click", openChildMode);
  $("btn-exit-child-mode").addEventListener("click", closeChildMode);
  $("btn-start-rec").addEventListener("click", startChildRecording);
  $("btn-finish-rec").addEventListener("click", finishChildRecording);
  $("btn-sync-offline").addEventListener("click", syncOfflineQueue);

  // Dashboard CTA
  $("btn-new-screening-from-dash").addEventListener("click", () => switchTab("record"));

  // Parent report controls
  $("parent-student-select").addEventListener("change", (e) => {
    loadParentReportForStudent(Number(e.target.value));
  });
  $("btn-copy-zalo").addEventListener("click", async () => {
    const url = state.activeParentReport?.share_url;
    if (!url) return;
    try {
      await navigator.clipboard.writeText(url);
      showToast(L("Zalo 공유 링크가 클립보드에 복사되었습니다!", "Đã sao chép liên kết chia sẻ Zalo!"));
    } catch (_) {
      showToast(L(`공유 링크: ${url}`, `Liên kết chia sẻ: ${url}`));
    }
  });
}

document.addEventListener("DOMContentLoaded", initApp);
