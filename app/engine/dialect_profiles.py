"""Regional Vietnamese dialect neutralization profiles.

Ensures regional pronunciation variants (e.g., Ho Chi Minh City Southern mergers of
hỏi↔ngã tones or v↔d↔gi onsets) are tagged as `regional_variant` and excluded from
reading-risk error penalties, rather than falsely flagging students as at-risk.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, FrozenSet, List, Optional, Tuple

from .vietnamese_phonology import SyllableStructure


@dataclass(frozen=True)
class DialectRule:
    code: str
    kind: str  # "tone" | "onset" | "coda"
    group: FrozenSet[str]
    label_vi: str
    label_ko: str
    explanation: str
    explanation_vi: str = ""


@dataclass(frozen=True)
class DialectProfile:
    id: str
    name_vi: str
    name_ko: str
    region: str
    description_ko: str
    description_vi: str
    rules: Tuple[DialectRule, ...] = field(default_factory=tuple)

    def to_dict(self) -> Dict[str, object]:
        return {
            "id": self.id,
            "name_vi": self.name_vi,
            "name_ko": self.name_ko,
            "region": self.region,
            "description_ko": self.description_ko,
            "description_vi": self.description_vi,
            "rules": [
                {
                    "code": r.code,
                    "kind": r.kind,
                    "group": sorted(r.group),
                    "label_vi": r.label_vi,
                    "label_ko": r.label_ko,
                    "explanation": r.explanation,
                    "explanation_vi": r.explanation_vi,
                }
                for r in self.rules
            ],
        }


SOUTH_HCM_RULES: Tuple[DialectRule, ...] = (
    DialectRule(
        code="SOUTH_TONE_HOI_NGA",
        kind="tone",
        group=frozenset({"hoi", "nga"}),
        label_vi="Hòa nhập thanh hỏi ↔ ngã (Nam Bộ)",
        label_ko="남부 성조 합류: hỏi ↔ ngã",
        explanation="남부(호치민시) 방언에서는 hỏi와 ngã 성조가 자연스럽게 합류하므로 읽기 오류로 감점하지 않습니다.",
        explanation_vi="Trong phương ngữ miền Nam (TP.HCM), thanh hỏi và thanh ngã thường hòa nhập nên không bị trừ điểm như lỗi đọc.",
    ),
    DialectRule(
        code="SOUTH_ONSET_V_D_GI",
        kind="onset",
        group=frozenset({"v", "d", "gi"}),
        label_vi="Hòa nhập phụ âm đầu v ↔ d ↔ gi (Nam Bộ)",
        label_ko="남부 초성 합류: v ↔ d ↔ gi",
        explanation="남부 구어에서 v, d, gi 초성이 /j/ 계열로 합류하는 발음은 지역 변이로 인정됩니다.",
        explanation_vi="Trong khẩu ngữ miền Nam, các âm đầu v, d, gi cùng chuyển thành /j/ nên được công nhận là biến thể vùng miền.",
    ),
    DialectRule(
        code="SOUTH_ONSET_TR_CH",
        kind="onset",
        group=frozenset({"tr", "ch"}),
        label_vi="Phát âm gần tr ↔ ch (Nam Bộ)",
        label_ko="남부 초성 변이: tr ↔ ch",
        explanation="남부 일상 구어에서 권설음 tr과 ch의 혼용은 방언 변이로 처리됩니다.",
        explanation_vi="Trong khẩu ngữ miền Nam, tr và ch được dùng lẫn nhau nên được xử lý là biến thể vùng miền.",
    ),
    DialectRule(
        code="SOUTH_ONSET_S_X",
        kind="onset",
        group=frozenset({"s", "x"}),
        label_vi="Phát âm gần s ↔ x (Nam Bộ)",
        label_ko="남부 초성 변이: s ↔ x",
        explanation="남부 일상 구어에서 s와 x 초성의 합류는 방언 변이로 처리됩니다.",
        explanation_vi="Trong khẩu ngữ miền Nam, âm đầu s và x hòa vào nhau nên được xử lý là biến thể vùng miền.",
    ),
    DialectRule(
        code="SOUTH_CODA_N_NG",
        kind="coda",
        group=frozenset({"n", "ng"}),
        label_vi="Hòa nhập vần cuối -n ↔ -ng (Nam Bộ)",
        label_ko="남부 종성 변이: -n ↔ -ng",
        explanation="남부 방언에서 일부 모음 뒤 종성 -n과 -ng의 중화는 지역 변이로 분류됩니다.",
        explanation_vi="Trong phương ngữ miền Nam, âm cuối -n và -ng bị trung hòa sau một số nguyên âm nên được xếp là biến thể vùng miền.",
    ),
)

NORTH_HANOI_RULES: Tuple[DialectRule, ...] = (
    DialectRule(
        code="NORTH_ONSET_TR_CH",
        kind="onset",
        group=frozenset({"tr", "ch"}),
        label_vi="Hòa nhập phụ âm đầu tr ↔ ch (Bắc Bộ)",
        label_ko="북부 초성 합류: tr ↔ ch",
        explanation="북부(하노이) 방언에서는 tr과 ch가 동일하게 실현됩니다.",
        explanation_vi="Trong phương ngữ miền Bắc (Hà Nội), tr và ch được phát âm giống nhau.",
    ),
    DialectRule(
        code="NORTH_ONSET_S_X",
        kind="onset",
        group=frozenset({"s", "x"}),
        label_vi="Hòa nhập phụ âm đầu s ↔ x (Bắc Bộ)",
        label_ko="북부 초성 합류: s ↔ x",
        explanation="북부(하노이) 방언에서는 s와 x가 동일하게 실현됩니다.",
        explanation_vi="Trong phương ngữ miền Bắc (Hà Nội), s và x được phát âm giống nhau.",
    ),
    DialectRule(
        code="NORTH_ONSET_R_D_GI",
        kind="onset",
        group=frozenset({"r", "d", "gi"}),
        label_vi="Hòa nhập phụ âm đầu r ↔ d ↔ gi (Bắc Bộ)",
        label_ko="북부 초성 합류: r ↔ d ↔ gi",
        explanation="북부 방언에서는 r, d, gi가 /z/로 합류하지만 v와 hỏi/ngã는 엄격히 구분됩니다.",
        explanation_vi="Trong phương ngữ miền Bắc, r, d, gi cùng chuyển thành /z/, còn v và thanh hỏi/ngã vẫn được phân biệt chặt chẽ.",
    ),
)

CENTRAL_HUE_RULES: Tuple[DialectRule, ...] = (
    DialectRule(
        code="CENTRAL_TONE_HOI_NGA",
        kind="tone",
        group=frozenset({"hoi", "nga"}),
        label_vi="Hòa nhập thanh hỏi ↔ ngã (Trung Bộ)",
        label_ko="중부 성조 합류: hỏi ↔ ngã",
        explanation="중부(후에) 방언에서는 hỏi와 ngã 성조가 합류하는 경향이 있습니다.",
        explanation_vi="Trong phương ngữ miền Trung (Huế), thanh hỏi và thanh ngã có xu hướng hòa nhập.",
    ),
)

DIALECT_PROFILES: Dict[str, DialectProfile] = {
    "south_hcm": DialectProfile(
        id="south_hcm",
        name_vi="Miền Nam (TP. Hồ Chí Minh)",
        name_ko="남부 방언 (호치민시)",
        region="South Vietnam (HCMC)",
        description_ko="hỏi↔ngã 성조 합류 및 v↔d↔gi, tr↔ch, s↔x 초성 변이를 오류가 아닌 regional_variant로 제외합니다.",
        description_vi="Bỏ qua biến thể vùng miền Nam Bộ (hỏi↔ngã, v↔d↔gi, tr↔ch, s↔x) khi tính điểm rủi ro.",
        rules=SOUTH_HCM_RULES,
    ),
    "north_hanoi": DialectProfile(
        id="north_hanoi",
        name_vi="Miền Bắc (Hà Nội)",
        name_ko="북부 방언 (하노이)",
        region="North Vietnam (Hanoi)",
        description_ko="tr↔ch, s↔x, r↔d↔gi 초성 합류만 허용하며, hỏi↔ngã 성조 및 v 초성은 엄격하게 평가합니다.",
        description_vi="Chấp nhận biến thể Bắc Bộ (tr↔ch, s↔x, r↔d↔gi); phân biệt nghiêm ngặt hỏi↔ngã và âm v.",
        rules=NORTH_HANOI_RULES,
    ),
    "central_hue": DialectProfile(
        id="central_hue",
        name_vi="Miền Trung (Huế)",
        name_ko="중부 방언 (후에)",
        region="Central Vietnam (Hue)",
        description_ko="hỏi↔ngã 성조 합류를 변이로 인정하며 tr/ch, s/x, v/d 구분은 유지합니다.",
        description_vi="Chấp nhận hòa nhập thanh hỏi↔ngã miền Trung; giữ phân biệt tr/ch, s/x và v/d.",
        rules=CENTRAL_HUE_RULES,
    ),
    "strict_standard": DialectProfile(
        id="strict_standard",
        name_vi="Chuẩn chính tả nghiêm ngặt",
        name_ko="표준 철자 엄격 모드",
        region="Standard Orthography",
        description_ko="지역 방언 예외 없이 모든 성조·초성·운 차이를 오류로 분류합니다(비교 검증용).",
        description_vi="Không áp dụng miễn trừ phương ngữ; ghi nhận mọi khác biệt về thanh điệu, âm đầu và vần.",
        rules=(),
    ),
}


def _match_coda_variant(rime_a: str, rime_b: str, rule: DialectRule) -> bool:
    """Check if two rimes differ solely by a permitted regional coda merger (e.g., -n vs -ng)."""
    if rime_a == rime_b:
        return True
    if rule.code == "SOUTH_CODA_N_NG":
        # Southern coda merger commonly affects -n/-ng after a, â, ă, o, ô, u, ư (not i/ê/e)
        for c1, c2 in (("n", "ng"), ("ng", "n")):
            if rime_a.endswith(c1) and rime_b.endswith(c2):
                stem_a = rime_a[:-len(c1)]
                stem_b = rime_b[:-len(c2)]
                if stem_a == stem_b and stem_a and stem_a[-1] not in {"i", "ê", "e"}:
                    return True
    return False


def check_dialect_variant(
    ref: SyllableStructure,
    hyp: SyllableStructure,
    profile_id: str,
) -> Optional[DialectRule]:
    """Return the matching DialectRule if (ref, hyp) differs ONLY by permitted dialect mergers.

    If there is an additional non-dialect error (e.g., completely wrong rime AND a dialect tone),
    returns None so the real reading error is NOT hidden by the dialect filter.
    """
    profile = DIALECT_PROFILES.get(profile_id, DIALECT_PROFILES["south_hcm"])
    if not profile.rules:
        return None
    if ref.normalized == hyp.normalized:
        return None

    matched_rules: List[DialectRule] = []

    # 1. Check onset difference
    onset_ok = ref.canonical_onset == hyp.canonical_onset
    if not onset_ok:
        for rule in profile.rules:
            if rule.kind == "onset" and ref.onset in rule.group and hyp.onset in rule.group:
                onset_ok = True
                matched_rules.append(rule)
                break

    # 2. Check rime difference
    rime_ok = ref.rime == hyp.rime
    if not rime_ok:
        for rule in profile.rules:
            if rule.kind == "coda" and _match_coda_variant(ref.rime, hyp.rime, rule):
                rime_ok = True
                matched_rules.append(rule)
                break

    # 3. Check tone difference
    tone_ok = ref.tone == hyp.tone
    if not tone_ok:
        for rule in profile.rules:
            if rule.kind == "tone" and ref.tone in rule.group and hyp.tone in rule.group:
                tone_ok = True
                matched_rules.append(rule)
                break

    if onset_ok and rime_ok and tone_ok and matched_rules:
        return matched_rules[0]
    return None
