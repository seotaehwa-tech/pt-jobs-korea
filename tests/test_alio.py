"""잡알리오 모듈 시험 — 공식 명세(2026-12-16 확인)의 항목 이름으로 만든 '가짜 응답'으로 시험한다(실제 공고 아님).
실행: python -m unittest tests/test_alio.py -v"""
import json
import os
import pathlib
import sys
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from sources import alio  # noqa: E402

CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def item(sn, inst, title, ncs="", qlfc="", region="광주광역시", ongoing="Y", wrap=False):
    it = {"recrutPblntSn": sn, "instNm": inst, "recrutPbancTtl": title, "ncsCdNmLst": ncs, "aplyQlfcCn": qlfc,
          "workRgnNmLst": region, "hireTypeNmLst": "비정규직", "recrutSeNm": "신입", "pbancBgngYmd": "20261201",
          "pbancEndYmd": "20261220", "ongoingYn": ongoing, "srcUrl": f"https://example.com/{sn}"}
    return {"item": it} if wrap else it


FAKE = [
    item(1, "전남대학교병원", "2026년 계약직 물리치료사 채용", "보건.의료"),
    item(2, "부산대학교병원", "2026년 12월 직원 공개채용", "보건.의료", qlfc="물리치료사 면허 소지자", region="부산광역시", wrap=True),
    item(3, "광주보훈병원", "업무지원직 채용", "보건.의료"),
    item(4, "한국전력공사", "신입사원 채용", "전기.전자", region="전라남도"),
    item(5, "국립중앙의료원", "물리치료사 채용(마감)", "보건.의료", region="서울특별시", ongoing="N"),
]


class AlioTest(unittest.TestCase):
    def test_pick(self):
        rows = [alio.pick(x, CFG) for x in FAKE]
        self.assertIsNone(rows[3])                       # 의료와 무관한 공고는 버림
        r1, r2, r3, r5 = rows[0], rows[1], rows[2], rows[4]
        self.assertEqual((r1["sido"], r1["orgType"], r1["tags"]), ("광주", "대학병원급", []))
        self.assertEqual((r2["sido"], r2["tags"]), ("부산", ["확인 필요"]))   # 자격요건에만 물리치료 → 통합 공고
        self.assertEqual((r3["orgType"], r3["tags"]), ("공공기관", ["확인 필요"]))  # 보건직 통합 공고
        self.assertEqual((r5["status"], r5["window"], r1["deadline"]), ("마감", "90d", "2026-12-20"))
        self.assertEqual(r1["career"], "신입가능")

    def test_fetch_pages(self):
        pages = {1: {"resultCode": 200, "totalCount": 5, "result": FAKE[:3]},
                 2: {"resultCode": 200, "totalCount": 5, "result": FAKE[3:]}}
        with mock.patch.dict(os.environ, {"DATA_GO_KR_KEY": "test"}), \
                mock.patch.object(alio, "_request", side_effect=lambda p: pages[p["pageNo"]]), \
                mock.patch.object(alio.time, "sleep"):
            got = alio.fetch(CFG)
        self.assertEqual(len(got["jobs"]), 4)

    def test_no_key(self):
        with mock.patch.dict(os.environ, {"DATA_GO_KR_KEY": ""}):
            with self.assertRaises(alio.NotConfigured):
                alio.fetch(CFG)


class RedactTest(unittest.TestCase):
    def test_redact(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import collect
        with mock.patch.dict(os.environ, {"DATA_GO_KR_KEY": "abc+def/123=="}):
            msg = collect.redact("403 for url: https://x/list?serviceKey=abc%2Bdef%2F123%3D%3D&pageNo=1 raw abc+def/123==")
        self.assertNotIn("abc", msg)
        self.assertIn("serviceKey=***", msg)

    def test_http_error_has_no_url(self):
        fake = mock.Mock(status_code=403, text="SERVICE_KEY_IS_NOT_REGISTERED_ERROR")
        with mock.patch("requests.get", return_value=fake):
            with self.assertRaises(RuntimeError) as cm:
                alio._request({"serviceKey": "SECRET123", "pageNo": 1})
        self.assertNotIn("SECRET123", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
