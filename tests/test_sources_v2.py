"""지역 공공일자리(gj_public)·네이버 카페(naver_cafe) — 가짜 응답으로 시험 (실제 공고 아님)."""
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from sources import gj_public, hospital_boards, naver_cafe  # noqa: E402
from sources._common import NotConfigured  # noqa: E402

CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


class Res:
    def __init__(self, status=200, text="", data=None):
        self.status_code, self.text, self._data = status, text, data
        self.content = text.encode("utf-8")

    def json(self):
        if self._data is None:
            raise ValueError
        return self._data


def xml_list(items):
    rows = "".join("<item>" + "".join(f"<{k}>{v}</{k}>" for k, v in it.items()) + "</item>" for it in items)
    return (f"<response><header><resultCode>00</resultCode><resultMsg>NORMAL</resultMsg></header>"
            f"<body><totalCount>{len(items)}</totalCount><items>{rows}</items></body></response>")


LIST_PT = [{"jobKey": "101", "jobTitle": "[화순군보건소] 물리치료사 기간제 채용", "jobWriter": "홍길동",
            "jobCategoryNm": "화순군", "jobInsertDt": "2026-12-10"}]
LIST_CONTENT = [{"jobKey": "101", "jobTitle": "[화순군보건소] 물리치료사 기간제 채용", "jobCategoryNm": "화순군",
                 "jobInsertDt": "2026-12-10"},
                {"jobKey": "202", "jobTitle": "2027년 보건소 기간제근로자 채용 공고", "jobCategoryNm": "광주광역시 북구",
                 "jobInsertDt": "2026-12-12"}]
DETAIL = {"101": {"jobKey": "101", "jobStartDt": "2026-12-10", "jobEndDt": "2026-12-24", "jobStatus": "접수중",
                  "jobLink": "https://example.go.kr/101", "jobManager": "홍길동", "jobManagerTel": "061-000-0000",
                  "jobContent": "본문"},
          "202": {"jobKey": "202", "jobEndDt": "2026-12-01", "jobStatus": "마감", "jobLink": "https://example.go.kr/202"}}


def gj_get(url, params=None, **kw):
    if url.endswith("getGovjobInfo"):
        return Res(text=xml_list([DETAIL[params["jobKey"]]]))
    if params.get("jobContent"):
        return Res(text=xml_list(LIST_CONTENT))
    if params.get("jobTitle") == "물리치료사":
        return Res(text=xml_list(LIST_PT))
    return Res(text=xml_list([]))


class GjPublicTest(unittest.TestCase):
    def test_no_key(self):
        with mock.patch.dict(os.environ, {"DATA_GO_KR_KEY": ""}):
            with self.assertRaises(NotConfigured):
                gj_public.fetch(CFG)

    def test_fetch(self):
        with mock.patch.dict(os.environ, {"DATA_GO_KR_KEY": "k"}), mock.patch("requests.get", side_effect=gj_get), \
                mock.patch("time.sleep"):
            jobs = gj_public.fetch(CFG)["jobs"]
        by = {j["id"]: j for j in jobs}
        self.assertEqual(set(by), {"gjpub-101", "gjpub-202"})
        a, b = by["gjpub-101"], by["gjpub-202"]
        self.assertEqual(a["deadline"], "2026-12-24")
        self.assertEqual(a["url"], "https://example.go.kr/101")
        self.assertEqual(a["sido"], "전남")
        self.assertEqual(a["orgType"], "공공기관")
        self.assertNotIn("확인 필요", a["tags"])
        self.assertIn("확인 필요", b["tags"])       # 내용에만 '물리치료' → 통합 공고
        self.assertEqual(b["sido"], "광주")
        self.assertEqual(b["status"], "마감")
        text = json.dumps(jobs, ensure_ascii=False)
        for secret in ("홍길동", "061-000-0000", "본문"):
            self.assertNotIn(secret, text)         # 작성자·연락처·본문 저장 금지

    def test_gateway_error(self):
        err = ("<OpenAPI_ServiceResponse><cmmMsgHeader><returnAuthMsg>SERVICE_KEY_IS_NOT_REGISTERED_ERROR"
               "</returnAuthMsg></cmmMsgHeader></OpenAPI_ServiceResponse>")
        with mock.patch.dict(os.environ, {"DATA_GO_KR_KEY": "secretkey"}), \
                mock.patch("requests.get", return_value=Res(text=err)), mock.patch("time.sleep"):
            with self.assertRaises(RuntimeError) as cm:
                gj_public.fetch(CFG)
        self.assertIn("SERVICE_KEY_IS_NOT_REGISTERED", str(cm.exception))
        self.assertNotIn("secretkey", str(cm.exception))


NAVER_ITEMS = [
    {"title": "<b>물리치료사</b> <b>구인</b> 합니다 (광주 북구 정형외과)", "link": "https://cafe.naver.com/a/1",
     "description": "연락처 010-1234-5678", "cafename": "물치사모임", "cafeurl": "https://cafe.naver.com/a"},
    {"title": "물리치료 받을 곳 추천해 주세요", "link": "https://cafe.naver.com/a/2", "description": "",
     "cafename": "맘카페", "cafeurl": "https://cafe.naver.com/b"},
    {"title": "언어치료사 모집", "link": "https://cafe.naver.com/a/3", "description": "", "cafename": "x",
     "cafeurl": ""},
]


class NaverCafeTest(unittest.TestCase):
    def test_no_key(self):
        with mock.patch.dict(os.environ, {"NAVER_CLIENT_ID": "", "NAVER_CLIENT_SECRET": ""}):
            with self.assertRaises(NotConfigured):
                naver_cafe.fetch(CFG)

    def test_fetch(self):
        calls = []

        def get(url, params=None, headers=None, **kw):
            calls.append((url, params, headers))
            return Res(data={"total": 3, "items": NAVER_ITEMS})

        with mock.patch.dict(os.environ, {"NAVER_CLIENT_ID": "id", "NAVER_CLIENT_SECRET": "sec"}), \
                mock.patch("requests.get", side_effect=get), mock.patch("time.sleep"):
            posts = naver_cafe.fetch(CFG)["posts"]
        self.assertEqual(len(posts), 1)              # 같은 글은 검색어 4개에서 나와도 1건
        p = posts[0]
        self.assertEqual(p["title"], "물리치료사 구인 합니다 (광주 북구 정형외과)")
        self.assertEqual(p["board"], "물치사모임")
        self.assertEqual(p["sido"], "광주")
        self.assertNotIn("010-1234-5678", json.dumps(posts, ensure_ascii=False))
        url, params, headers = calls[0]
        self.assertEqual(url, "https://naverapihub.apigw.ntruss.com/search/v1/cafearticle")
        self.assertEqual(headers, {"X-NCP-APIGW-API-KEY-ID": "id", "X-NCP-APIGW-API-KEY": "sec"})
        self.assertEqual(params["display"], 100)

    def test_http_error_no_secret(self):
        with mock.patch.dict(os.environ, {"NAVER_CLIENT_ID": "id", "NAVER_CLIENT_SECRET": "sec"}), \
                mock.patch("requests.get", return_value=Res(401, data={"errorCode": "SE01"})), \
                mock.patch("time.sleep"):
            with self.assertRaises(RuntimeError) as cm:
                naver_cafe.fetch(CFG)
        self.assertIn("401", str(cm.exception))
        self.assertNotIn("sec", str(cm.exception).replace("Secret", ""))


class KeyHintTest(unittest.TestCase):
    def test_hints(self):
        from sources._common import data_go_kr_key
        with mock.patch.dict(os.environ, {"DATA_GO_KR_KEY": "공공데이터포털 마이페이지 → 활용"}):
            k, h = data_go_kr_key()
            self.assertIn("한글", h)
            self.assertNotIn("마이페이지", h)
        with mock.patch.dict(os.environ, {"DATA_GO_KR_KEY": "abc%2Bdef%3D%3D"}):
            k, h = data_go_kr_key()
            self.assertEqual(k, "abc+def==")      # Encoding 키 → Decoding 키
            self.assertIn("정상", h)


class HospitalBoardTest(unittest.TestCase):
    def test_keep_title(self):
        k = hospital_boards.keep_title
        self.assertEqual(k("[광주보훈병원] 계약직 보건직(물리치료사) 직원 채용", CFG), (True, False))
        self.assertEqual(k("[광주보훈병원] 계약직 보건직(물리치료사) 직원 채용 최종 합격자 발표", CFG), (False, False))
        self.assertEqual(k("[광주보훈병원] 계약직 보건직(방사선사), 기능직(간호조무사) 직원 채용 공고", CFG), (False, False))
        self.assertEqual(k("[OO병원] 보건직 직원 채용 공고", CFG), (True, True))
        self.assertEqual(k("[광주보훈병원] 업무지원직(급식_취사원) 직원 채용", CFG), (False, False))

    def test_keep_general(self):
        k = hospital_boards.keep_title
        t = "서울대학교병원 블라인드 직원채용 (대체근로자) 공고 (장애인 특별우대)"
        self.assertEqual(k(t, CFG), (False, False))
        self.assertEqual(k(t, CFG, True), (True, True))
        self.assertEqual(k("2026년도 기술직 경력 직원 채용 공고", CFG, True), (False, False))
        self.assertEqual(k("하반기 직원 채용 1차 서류전형 합격자 발표", CFG, True), (False, False))

    def test_row_period(self):
        rp = hospital_boards.row_period
        self.assertEqual(rp("1622 임상교수요원 공개채용 모집기간 : 2026-12-16 ~ 2026-12-30 진행상황 : 공고", "임상교수요원 공개채용"),
                         ("2026-12-30", None))
        self.assertEqual(rp("1620 필기시험 안내 모집기간 : 2026-12-13 ~ 2026-12-13 진행상황 : 마감", "필기시험 안내"),
                         ("2026-12-13", True))
        self.assertEqual(rp("1851 제목 [광주보훈병원] 채용 공고 등록일 2026.12.15", "[광주보훈병원] 채용 공고"), (None, None))

    def test_pages(self):
        b = {"listUrl": "https://x.or.kr/l.do?mi=1&bbsId=2", "pages": 3, "pageParam": "currPage"}
        self.assertEqual(hospital_boards.board_pages(b),
                         ["https://x.or.kr/l.do?mi=1&bbsId=2", "https://x.or.kr/l.do?mi=1&bbsId=2&currPage=2",
                          "https://x.or.kr/l.do?mi=1&bbsId=2&currPage=3"])


if __name__ == "__main__":
    unittest.main()
