"""공공데이터포털 '전남광주통합특별시_지역 공공일자리 정보' (식별자 15143368).

인증키: 환경변수 DATA_GO_KR_KEY (잡알리오와 같은 키, 활용신청은 따로)
명세 확인: 2026-12-16, https://www.data.go.kr/data/15143368/openapi.do 의 공식 Swagger 명세를 직접 열어 확인.
  기본 주소 : https://apis.data.go.kr/6460000/jnGovjobInfo   (응답 XML)
  목록조회  : GET /getGovjobList  serviceKey(필) startPage pageSize jobTitle(제목 검색) jobArea(지역구분) jobContent(내용 검색)
              → header{resultCode,resultMsg} body{totalCount, items{item{jobKey, jobTitle, jobWriter, jobCategoryNm, jobInsertDt, jobReadCnt}}}
  상세조회  : GET /getGovjobInfo  serviceKey(필) jobKey(필)
              → item{jobKey, jobTitle, jobCategoryNm, jobContent, jobInsertDt, jobStartDt, jobEndDt, jobManager, jobManagerTel, jobLink, jobStatus}

고르는 규칙 (물리치료 관련 공고만)
  1) 제목 검색(jobTitle)으로 config searchKeywords(물리치료사·물리치료·재활치료사·도수치료)를 각각 찾는다 → 채택.
  2) 내용 검색(jobContent)으로 '물리치료'를 찾는다 → 제목에 없으면 통합 공고로 보고 '확인 필요' 태그.
  3) 채택한 공고만 상세조회로 접수 시작·종료일, 접수상태, 홈페이지 링크를 받는다.
저장하지 않는 것: 본문(jobContent), 작성자(jobWriter·jobManager), 연락처(jobManagerTel) — CLAUDE.md 6장.
"""
from __future__ import annotations

import os
import time
import xml.etree.ElementTree as ET

from ._common import USER_AGENT, NotConfigured, has_pt_keyword, make_job, org_bracket, parse_region

NAME = "지역 공공일자리"
BASE = "https://apis.data.go.kr/6460000/jnGovjobInfo"
SPEC: dict = {"url": BASE + "/getGovjobList", "detail": BASE + "/getGovjobInfo"}
PAGE_SIZE = 100
CONTENT_QUERY = "물리치료"


def _xml(url: str, params: dict) -> ET.Element:
    import requests

    res = requests.get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=30)
    if res.status_code >= 400:
        # 오류 글에 요청 주소(인증키 포함)를 넣지 않는다 — meta.json 은 공개 파일
        hint = " (인증키 값이 틀렸거나 활용신청 승인 전)" if res.status_code in (401, 403) else ""
        raise RuntimeError(f"HTTP {res.status_code}{hint}")
    try:
        root = ET.fromstring(res.content)
    except ET.ParseError:
        raise RuntimeError(f"XML 이 아닌 응답: {res.text[:120]}")
    if root.tag == "OpenAPI_ServiceResponse":  # 공공데이터포털 게이트웨이 오류(인증 등)
        msg = root.findtext(".//returnAuthMsg") or root.findtext(".//errMsg") or "게이트웨이 오류"
        raise RuntimeError(f"API 오류: {msg}")
    if root.find("body") is None:
        raise RuntimeError(f"API 오류 {root.findtext('header/resultCode')}: {root.findtext('header/resultMsg')}")
    return root


def _items(root: ET.Element) -> list[dict]:
    return [{c.tag: (c.text or "").strip() for c in it} for it in root.iter("item")]


def search(key: str, **query) -> list[dict]:
    """목록조회 한 검색어의 모든 쪽."""
    out, page = [], 1
    while page <= 10:
        root = _xml(SPEC["url"], {"serviceKey": key, "startPage": page, "pageSize": PAGE_SIZE, **query})
        items = _items(root)
        out += items
        total = int(root.findtext("body/totalCount") or 0)
        if not items or len(out) >= total:
            break
        page += 1
        time.sleep(1)
    return out


def to_job(cfg: dict, listed: dict, detail: dict, check: bool) -> dict:
    title = listed.get("jobTitle") or detail.get("jobTitle") or ""
    area = detail.get("jobCategoryNm") or listed.get("jobCategoryNm") or ""
    sido, _ = parse_region(f"{area} {title}", cfg)
    status = detail.get("jobStatus") or ""
    return make_job(source=NAME, rid=f"gjpub-{listed.get('jobKey')}", corp=org_bracket(title), title=title,
                    address=area, cfg=cfg, reg=listed.get("jobInsertDt") or detail.get("jobInsertDt") or "",
                    deadline=detail.get("jobEndDt") or "", url=detail.get("jobLink") or "",
                    extra_tags=["확인 필요"] if check or not has_pt_keyword(title, cfg) else [],
                    window="90d", sido=sido or "전남", deadline_default="확인 필요", closed="마감" in status)


def fetch(cfg: dict) -> dict:
    key = os.environ.get("DATA_GO_KR_KEY", "").strip()
    if not key:
        raise NotConfigured("미설정: 인증키 DATA_GO_KR_KEY 없음")
    found: dict[str, tuple[dict, bool]] = {}
    for kw in cfg.get("searchKeywords", []):
        for it in search(key, jobTitle=kw):
            found.setdefault(it.get("jobKey"), (it, False))
        time.sleep(1)
    for it in search(key, jobContent=CONTENT_QUERY):
        found.setdefault(it.get("jobKey"), (it, True))
    jobs = []
    for job_key, (listed, check) in found.items():
        if not job_key:
            continue
        time.sleep(1)
        root = _xml(SPEC["detail"], {"serviceKey": key, "jobKey": job_key})
        detail = (_items(root) or [{}])[0]
        jobs.append(to_job(cfg, listed, detail, check))
    return {"jobs": jobs, "posts": []}
