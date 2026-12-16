"""v2 분류 규칙(CLAUDE.md 2장) 단위 테스트.  실행: python -m unittest tests/test_classify.py -v"""
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from sources._common import classify_field, classify_org, hospital_sub, pay_info, region_group  # noqa: E402

CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))

# (기관명, 출처, 기대 유형, 기대 병원 세부, 기대 분야)
ORGS = [
    ("전남대학교병원", "", "대학병원급", None, "일반·기타"),
    ("화순전남대학교병원", "", "대학병원급", None, "일반·기타"),
    ("조선대학교병원", "", "대학병원급", None, "일반·기타"),
    ("연세대학교 용인세브란스병원", "", "대학병원급", None, "일반·기타"),
    ("가천대 길병원", "", "대학병원급", None, "일반·기타"),
    ("인제대학교 상계백병원", "", "대학병원급", None, "일반·기타"),
    ("서울대학교병원", "", "대학병원급", None, "일반·기타"),
    ("OO대학교 노인전문병원", "", "병원급", "일반 병원", "노인·요양재활"),
    ("국립재활원", "", "공공기관", None, "일반·기타"),
    ("호남권역재활병원", "", "공공기관", None, "신경계"),
    ("광주보훈병원", "", "공공기관", None, "일반·기타"),
    ("광주광역시 서구보건소", "", "공공기관", None, "일반·기타"),
    ("서울특별시 서북병원", "잡알리오", "공공기관", None, "일반·기타"),
    ("근로복지공단 순천병원", "", "공공기관", None, "일반·기타"),
    ("성남시의료원", "", "공공기관", None, "일반·기타"),
    ("광주시립제2요양병원", "", "공공기관", None, "노인·요양재활"),
    ("광주기독병원", "", "3차·종합병원급", None, "일반·기타"),
    ("성가롤로병원", "", "3차·종합병원급", None, "일반·기타"),
    ("OO종합병원", "", "3차·종합병원급", None, "일반·기타"),
    ("행복한요양원", "", "요양·복지시설", None, "노인·요양재활"),
    ("푸른주간보호센터", "", "요양·복지시설", None, "노인·요양재활"),
    ("사랑재가복지센터", "", "요양·복지시설", None, "노인·요양재활"),
    ("효사랑요양병원", "", "병원급", "요양병원", "노인·요양재활"),
    ("자생한방병원", "", "병원급", "한방병원", "근골격계(도수)"),
    ("새날재활병원", "", "병원급", "회복기 재활 전문병원", "신경계"),
    ("보바스기념병원", "", "병원급", "일반 병원", "신경계"),
    ("바른세상관절병원", "", "병원급", "수술 전문병원(관절·척추)", "근골격계(도수)"),
    ("우리들척추병원", "", "병원급", "수술 전문병원(관절·척추)", "근골격계(도수)"),
    ("의료법인 OO의료재단", "", "병원급", "일반 병원", "일반·기타"),
    ("미래정형외과의원", "", "의원급", None, "근골격계(도수)"),
    ("튼튼재활의학과의원", "", "의원급", None, "근골격계(도수)"),
    ("바른마취통증의학과의원", "", "의원급", None, "근골격계(도수)"),
    ("경희한의원", "", "의원급", None, "일반·기타"),
    ("OO신경외과", "", "의원급", None, "일반·기타"),
    ("바디밸런스 재활운동센터", "", "기타(센터·기업)", None, "일반·기타"),
    ("OO필라테스", "", "기타(센터·기업)", None, "일반·기타"),
    ("대한배드민턴협회", "", "기타(센터·기업)", None, "일반·기타"),
    ("OO프로축구단 스포츠의학팀", "", "기타(센터·기업)", None, "근골격계(도수)"),
]


class OrgTypeTest(unittest.TestCase):
    def test_orgs(self):
        bad = []
        for name, src, typ, sub, fld in ORGS:
            t = classify_org(name, "", CFG, src)
            s = hospital_sub(t, name, "", CFG)
            f = classify_field(t, s, name, "", CFG)
            if (t, s, f) != (typ, sub, fld):
                bad.append(f"{name}: {(t, s, f)} ≠ {(typ, sub, fld)}")
        self.assertEqual(bad, [], "\n".join(bad))
        self.assertGreaterEqual(len(ORGS), 30)

    def test_title_fallback(self):
        self.assertEqual(classify_org("", "OO요양병원 물리치료사 모집", CFG), "병원급")
        self.assertEqual(classify_org("주식회사 휴먼", "부속의원 물리치료사", CFG), "의원급")


class RegionGroupTest(unittest.TestCase):
    def test_groups(self):
        for sido, g in [("서울", "수도권"), ("인천", "수도권"), ("세종", "충청권"), ("광주", "호남제주권"),
                        ("제주", "호남제주권"), ("강원", "영남강원권"), ("경남", "영남강원권"), (None, None)]:
            self.assertEqual(region_group(sido, CFG), g, sido)


class PayTest(unittest.TestCase):
    def test_pay(self):
        cases = [
            ("월 280만원", "monthly", 33_600_000),
            ("월급 2,800,000원", "monthly", 33_600_000),
            ("연봉 3,600만원", "annual", 36_000_000),
            ("연봉 4000", "annual", 40_000_000),
            ("시급 12,000원", "unit", None),
            ("방문 건당 25,000원", "unit", None),
            ("일당 15만원", "unit", None),
            ("면접 후 결정", "none", None),
            ("", "none", None),
        ]
        for text, kind, annual in cases:
            p = pay_info(text)
            self.assertEqual((p["payKind"], p["payAnnual"]), (kind, annual), text)


if __name__ == "__main__":
    unittest.main()
