"""Vietnamese-capable PDF Parent Report generator using ReportLab + Unicode TTF fonts."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any, Dict, List, Tuple

from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

FONT_REGISTERED = False
FONT_REGULAR = "Helvetica"
FONT_BOLD = "Helvetica-Bold"


def _register_vietnamese_fonts() -> Tuple[str, str]:
    """Register Unicode TTF fonts supporting full Vietnamese diacritics across OSes."""
    global FONT_REGISTERED, FONT_REGULAR, FONT_BOLD
    if FONT_REGISTERED:
        return FONT_REGULAR, FONT_BOLD

    candidates = [
        # Windows system fonts with full Vietnamese Unicode support
        (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf"), "DocRoArial"),
        (Path("C:/Windows/Fonts/segoeui.ttf"), Path("C:/Windows/Fonts/segoeuib.ttf"), "DocRoSegoe"),
        (Path("C:/Windows/Fonts/tahoma.ttf"), Path("C:/Windows/Fonts/tahomabd.ttf"), "DocRoTahoma"),
        # Linux / Docker fonts
        (
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
            "DocRoDejaVu",
        ),
        (
            Path("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"),
            "DocRoNoto",
        ),
        # Minimal containers / sandboxes (Noto Sans CJK ships full Vietnamese diacritics)
        (
            Path("/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"),
            Path("/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"),
            "DocRoNotoCJK",
        ),
        (
            Path("/workspace/.local/chromedeps/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
            Path("/workspace/.local/chromedeps/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
            "DocRoNotoCJK2",
        ),
        (
            Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
            Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
            "DocRoLiberation",
        ),
    ]

    for reg_path, bold_path, family in candidates:
        if reg_path.exists():
            try:
                if str(reg_path).lower().endswith(".ttc"):
                    pdfmetrics.registerFont(TTFont(family, str(reg_path), subfontIndex=0))
                else:
                    pdfmetrics.registerFont(TTFont(family, str(reg_path)))
                if bold_path.exists() and bold_path != reg_path:
                    if str(bold_path).lower().endswith(".ttc"):
                        pdfmetrics.registerFont(TTFont(f"{family}-Bold", str(bold_path), subfontIndex=1))
                    else:
                        pdfmetrics.registerFont(TTFont(f"{family}-Bold", str(bold_path)))
                    FONT_BOLD = f"{family}-Bold"
                else:
                    FONT_BOLD = family
                FONT_REGULAR = family
                FONT_REGISTERED = True
                return FONT_REGULAR, FONT_BOLD
            except Exception:
                continue

    FONT_REGISTERED = True
    return FONT_REGULAR, FONT_BOLD


def build_home_practice_tips(error_counts: Dict[str, int]) -> List[Dict[str, str]]:
    """Return 3 tailored Vietnamese (+ Korean) home reading exercises based on error profile."""
    tip_bank = {
        "tone_error": {
            "title_vi": "1. Trò chơi phân biệt thanh điệu (5 phút/ngày)",
            "desc_vi": "Cùng con đọc cặp từ tối thiểu như 'ba - bà - bá - bả - bã - bạ' và 'bán - bàn'. Đọc chậm, vẽ đường thanh điệu bằng tay trên không trung.",
            "title_ko": "성조 대비 놀이 (하루 5분)",
            "desc_ko": "'bán–bàn', 'ngủ–ngụ'처럼 성조만 다른 최소 대립쌍을 손으로 높낮이를 그리며 천천히 따라 읽습니다.",
        },
        "rime_reversal": {
            "title_vi": "2. Ghép thẻ vần chậm rãi (5 phút/ngày)",
            "desc_vi": "Viết riêng âm đầu và vần (ví dụ: h + oa → hoa, qu + ên → quên) lên hai thẻ giấy. Cho con chỉ tay từng chữ cái từ trái sang phải trước khi ghép thành tiếng.",
            "title_ko": "초성·운 분리 카드 조합 연습 (하루 5분)",
            "desc_ko": "초성과 운(예: h + oa → hoa)을 색카드로 나누어 왼쪽에서 오른쪽으로 손가락으로 짚으며 소리 내어 합칩니다.",
        },
        "onset_confusion": {
            "title_vi": "3. Luyện âm đầu trước gương (5 phút/ngày)",
            "desc_vi": "Luyện phân biệt cặp âm đầu dễ nhầm (như b/p, d/đ, l/n) bằng cách quan sát khẩu hình môi và lưỡi cùng bố mẹ trước gương nhỏ.",
            "title_ko": "거울 보고 초성 조음 연습 (하루 5분)",
            "desc_ko": "혼동하기 쉬운 초성 쌍(b/p, d/đ, l/n)을 작은 거울 앞에서 입술과 혀의 위치를 확인하며 3회씩 반복합니다.",
        },
        "omission": {
            "title_vi": "4. Đọc theo dòng bằng thước chỉ (5 phút/ngày)",
            "desc_vi": "Dùng thước kẻ giấy hoặc ngón tay trỏ di chuyển dưới từng tiếng để con không bị nhảy chữ hoặc bỏ sót tiếng giữa câu.",
            "title_ko": "읽기 자(줄 짚기)로 빠뜨림 방지 (하루 5분)",
            "desc_ko": "종이 자나 손가락으로 문장 아래를 한 음절씩 짚어 가며 줄 건너뛰기와 단어 생략을 줄입니다.",
        },
        "general_fluency": {
            "title_vi": "5. Đọc luân phiên cùng gia đình (10 phút buổi tối)",
            "desc_vi": "Bố mẹ đọc một câu mẫu rõ ràng, con đọc tiếp câu sau. Khen ngợi khi con tự sửa lỗi ('Con tự sửa rất giỏi!') thay vì sửa ngay lập tức.",
            "title_ko": "가족과 번갈아 낭독하기 (저녁 10분)",
            "desc_ko": "부모가 한 문장을 또박또박 읽고 아이가 다음 문장을 읽습니다. 아이가 스스로 고쳐 읽으면 즉시 칭찬해 주세요.",
        },
    }

    ranked = sorted(
        [(k, v) for k, v in error_counts.items() if k in tip_bank and v > 0],
        key=lambda item: item[1],
        reverse=True,
    )
    selected_keys = [k for k, _ in ranked[:3]]
    for fallback_key in ("general_fluency", "tone_error", "rime_reversal"):
        if len(selected_keys) >= 3:
            break
        if fallback_key not in selected_keys:
            selected_keys.append(fallback_key)

    tips = []
    for idx, key in enumerate(selected_keys[:3], start=1):
        raw = dict(tip_bank[key])
        # Normalize numbering 1..3
        raw["title_vi"] = f"{idx}. " + raw["title_vi"].split(". ", 1)[-1]
        raw["title_ko"] = f"{idx}. " + raw["title_ko"]
        tips.append(raw)
    return tips


def generate_parent_report_pdf(report_data: Dict[str, Any]) -> bytes:
    """Render a parent-friendly Vietnamese screening report PDF with trend chart."""
    font_reg, font_bold = _register_vietnamese_fonts()

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Đọc Rõ - Báo cáo đọc của {report_data['student']['full_name']}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DocTitle", parent=styles["Title"], fontName=font_bold, fontSize=18,
        textColor=colors.HexColor("#14532D"), alignment=0, spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "DocSubtitle", parent=styles["Normal"], fontName=font_reg, fontSize=10,
        textColor=colors.HexColor("#475569"), spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "H2", parent=styles["Heading2"], fontName=font_bold, fontSize=12.5,
        textColor=colors.HexColor("#0F172A"), spaceBefore=10, spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "Body", parent=styles["Normal"], fontName=font_reg, fontSize=10,
        leading=14.5, textColor=colors.HexColor("#1E293B"),
    )
    notice_style = ParagraphStyle(
        "Notice", parent=styles["Normal"], fontName=font_bold, fontSize=9.5,
        leading=13.5, textColor=colors.HexColor("#92400E"),
    )

    student = report_data["student"]
    classroom = report_data["classroom"]
    session = report_data["session"]
    history = report_data.get("history", [])
    tips = report_data.get("home_practice_tips", [])

    risk_map = {
        "on_track": ("Đạt chuẩn tiến độ", "#DCFCE7", "#166534"),
        "watch": ("Cần theo dõi và luyện thêm", "#FEF3C7", "#92400E"),
        "at_risk": ("Cần hỗ trợ đọc tăng cường", "#FEE2E2", "#991B1B"),
    }
    risk_label, risk_bg, risk_fg = risk_map.get(
        session["risk_band"], ("Đang theo dõi", "#E2E8F0", "#334155")
    )

    story: List[Any] = []

    # Header
    story.append(Paragraph("ĐỌC RÕ — Báo cáo Sàng lọc Kỹ năng Đọc Tiểu học", title_style))
    story.append(
        Paragraph(
            f"Trường: {classroom['school_name']} | Lớp {classroom['name']} (Khối {classroom['grade']}) | "
            f"Giáo viên: {classroom['teacher_name']}",
            subtitle_style,
        )
    )

    # Non-diagnostic disclaimer box (MANDATORY per Proposal)
    notice_table = Table(
        [[
            Paragraph(
                "LƯU Ý QUAN TRỌNG: Đây là kết quả sàng lọc sư phạm hỗ trợ luyện đọc sớm, "
                "KHÔNG PHẢI chẩn đoán y khoa hay kết luận chứng khó đọc (dyslexia). "
                "Các biến thể phát âm vùng miền (phương ngữ) đã được hệ thống loại trừ khỏi điểm lỗi.",
                notice_style,
            )
        ]],
        colWidths=[174 * mm],
    )
    notice_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFFBEB")),
        ("BOX", (0, 0), (-1, -1), 1.0, colors.HexColor("#F59E0B")),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(notice_table)
    story.append(Spacer(1, 8))

    cell_style = ParagraphStyle(
        "Cell", parent=styles["Normal"], fontName=font_reg, fontSize=9.5, leading=12.5,
        textColor=colors.HexColor("#1E293B"),
    )
    cell_bold = ParagraphStyle("CellBold", parent=cell_style, fontName=font_bold)

    # Student Summary KPI Table
    def _c(text, bold=False):
        return Paragraph(str(text), cell_bold if bold else cell_style)

    summary_data = [
        [_c("Học sinh", True), _c(student["full_name"]), _c("Mã học sinh", True), _c(student["student_code"])],
        [_c("Ngày kiểm tra", True), _c(str(session["created_at"])[:10]), _c("Hồ sơ phương ngữ", True), _c(session["dialect_name_vi"])],
        [_c("Tốc độ đọc đúng (WCPM)", True), _c(f"{session['wcpm']} tiếng/phút"), _c("Độ chính xác", True), _c(f"{session['accuracy_pct']}%")],
        [_c("Biến thể vùng miền (miễn trừ)", True), _c(f"{session['dialect_excluded_count']} tiếng"), _c("Mức theo dõi", True), _c(risk_label, True)],
    ]
    kpi_table = Table(summary_data, colWidths=[48 * mm, 44 * mm, 40 * mm, 42 * mm])
    kpi_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), font_reg),
        ("FONTNAME", (0, 0), (0, -1), font_bold),
        ("FONTNAME", (2, 0), (2, -1), font_bold),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F8FAFC")),
        ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F8FAFC")),
        ("BACKGROUND", (3, 3), (3, 3), colors.HexColor(risk_bg)),
        ("TEXTCOLOR", (3, 3), (3, 3), colors.HexColor(risk_fg)),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(kpi_table)
    story.append(Spacer(1, 8))

    # Monthly Trend Chart
    story.append(Paragraph("1. Biểu đồ tiến bộ theo tháng (WCPM — Số tiếng đọc đúng/phút)", h2_style))
    if history:
        drawing = Drawing(480, 130)
        lp = LinePlot()
        lp.x = 40
        lp.y = 22
        lp.height = 90
        lp.width = 410
        pts = [(i + 1, float(h["wcpm"])) for i, h in enumerate(history)]
        lp.data = [pts]
        lp.lines[0].strokeColor = colors.HexColor("#0F766E")
        lp.lines[0].strokeWidth = 2.5
        lp.xValueAxis.valueMin = 1
        lp.xValueAxis.valueMax = max(len(pts), 2)
        lp.xValueAxis.valueStep = 1
        lp.xValueAxis.labels.visible = False
        lp.yValueAxis.valueMin = 0
        lp.yValueAxis.valueMax = max(max(p[1] for p in pts) + 15, 65)
        drawing.add(lp)
        for i, h in enumerate(history):
            x_pos = 40 + (410 * (i / max(len(history) - 1, 1))) if len(history) > 1 else 245
            _d = str(h["created_at"])[:10]
            drawing.add(String(x_pos - 14, 7, f"{_d[8:10]}/{_d[5:7]}", fontName=font_reg, fontSize=7.5,
                               fillColor=colors.HexColor("#475569")))
            drawing.add(
                String(x_pos - 10, 114, f"{h['wcpm']}", fontName=font_bold, fontSize=8.5, fillColor=colors.HexColor("#0F766E"))
            )
        story.append(drawing)
    else:
        story.append(Paragraph("Đây là lần sàng lọc đầu tiên của học sinh trong học kỳ.", body_style))

    # 3 Home Practice Exercises
    story.append(Paragraph("2. Ba hoạt động luyện đọc tại nhà cùng con (15 phút/ngày)", h2_style))
    for tip in tips:
        story.append(Paragraph(f"<b>{tip['title_vi']}</b>", body_style))
        story.append(Paragraph(tip["desc_vi"], body_style))
        story.append(Spacer(1, 5))

    # Footer / Share link info
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            f"Liên kết báo cáo trực tuyến (Zalo): {report_data.get('share_url', '')}<br/>"
            "Báo cáo được tạo từ dữ liệu đã qua kiểm duyệt của giáo viên trên hệ thống Đọc Rõ.",
            subtitle_style,
        )
    )

    doc.build(story)
    return buf.getvalue()
