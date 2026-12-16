"""잡알리오 — 공공데이터포털 '재정경제부_공공기관 채용정보 조회서비스' (식별자 15125273).

인증키: 환경변수 DATA_GO_KR_KEY (공공데이터포털 마이페이지의 '일반 인증키(Decoding)')
명세 확인: 2026-12-16, https://www.data.go.kr/data/15125273/openapi.do 의 공식 Swagger 명세를 직접 열어 확인.
  호출 주소  : https://apis.data.go.kr/1051000/recruitment/list  (채용공시 목록조회, GET)
  요청 변수  : serviceKey(필), resultType=json, pageNo, numOfRows,
               pbancBgngYmd / pbancEndYmd (채용공시 '시작일' 기준 조회 기간, YYYY-MM-DD) 등
  응답       : {resultCode, resultMsg, totalCount, result:[ {…항목…} ]}  (resultCode 0/200 = 정상, 3 = 데이터 없음)
  쓰는 항목  : recrutPblntSn(일련번호) instNm(기관명) recrutPbancTtl(공고제목) workRgnNmLst(근무지역명)
               hireTypeNmLst(고용유형명) recrutSeNm(채용구분명: 신입/경력) ncsCdNmLst(NCS명)
               aplyQlfcCn(신청자격) prefCn·prefCondCn(우대) pbancBgngYmd·pbancEndYmd(YYYYMMDD)
               ongoingYn(진행여부 Y/N) srcUrl(출처URL)

고르는 규칙
  - 제목·NCS명·신청자격·우대 글에 물리치료 단어가 있으면 채택. 제목에는 없으면(통합 공고) '확인 필요' 태그.
  - 물리치료 단어는 없지만 NCS명에 '보건'·'의료'가 있고 기관이 병원·의료원·재활원·보훈이면 '보건직' 통합 공고로 보고 '확인 필요'로 채택.
  - 최근 90일(공고 시작일 기준) 공고를 마감 포함으로 가져온다(window="90d").
"""
from __future__ import annotations

import os
import re
import time
from datetime import timedelta

from ._common import USER_AGENT, NotConfigured, has_pt_keyword, make_job, today_kst

NAME = "잡알리오"
SPEC: dict = {"url": "https://apis.data.go.kr/1051000/recruitment/list"}
ROWS = 100       # 한 번에 받을 건수
MAX_PAGES = 40   # 6시간마다 최대 40번 호출 (최대 4,000건)
MEDICAL_ORG = re.compile(r"병원|의료원|재활원|보훈|의료")
HEALTH_NCS = re.compile(r"보건|의료")


def to_job(cfg: dict, *, job_id: str, corp: str, title: str, address: str, career: str = "", employ: str = "",
           pay: str = "", reg: str = "", deadline: str = "", url: str = "", field: str = "",
           closed: bool = False, check: bool = False) -> dict:
    tags = ["확인 필요"] if check or not has_pt_keyword(title, cfg) else []
    return make_job(source=NAME, rid=f"alio-{job_id}", corp=corp, title=title, address=address, cfg=cfg,
                    career_text=career, employ_type=employ, pay_text=pay, reg=reg, deadline=deadline, url=url,
                    extra_text=field, extra_tags=tags, window="90d", closed=closed)


def pick(item: dict, cfg: dict) -> dict | None:
    """응답 항목 하나 → 공고 한 건(물리치료 관련이 아니면 None)."""
    it = item.get("item", item) if isinstance(item, dict) else {}
    title = (it.get("recrutPbancTtl") or "").strip()
    corp = (it.get("instNm") or "").strip()
    ncs = it.get("ncsCdNmLst") or ""
    detail = " ".join(str(it.get(k) or "") for k in ("aplyQlfcCn", "prefCn", "prefCondCn"))
    if not title:
        return None
    if has_pt_keyword(f"{title} {ncs} {detail}", cfg):
        check = False
    elif HEALTH_NCS.search(ncs) and MEDICAL_ORG.search(corp):
        check = True  # '보건직' 통합 공고 — 물리치료사 모집 여부는 원문 확인
    else:
        return None
    region = (it.get("workRgnNmLst") or "").split(",")[0].strip()
    return to_job(cfg, job_id=str(it.get("recrutPblntSn") or ""), corp=corp, title=title, address=region,
                  career=it.get("recrutSeNm") or "", employ=(it.get("hireTypeNmLst") or "").split(",")[0].strip(),
                  reg=str(it.get("pbancBgngYmd") or ""), deadline=str(it.get("pbancEndYmd") or ""),
                  url=it.get("srcUrl") or "", field=ncs, closed=(it.get("ongoingYn") == "N"), check=check)


def _request(params: dict) -> dict:
    import requests

    res = requests.get(SPEC["url"], params=params, headers={"User-Agent": USER_AGENT}, timeout=30)
    if res.status_code >= 400:
        # 오류 글에 요청 주소(인증키 포함)를 넣지 않는다 — meta.json 은 공개 파일
        hint = " (인증키 값이 틀렸거나 활용신청 승인 전)" if res.status_code in (401, 403) else ""
        raise RuntimeError(f"HTTP {res.status_code}{hint}")
    try:
        data = res.json()
    except ValueError:
        # 인증 오류 등은 XML·글자로 올 수 있음
        raise RuntimeError(f"JSON 이 아닌 응답: {res.text[:200]}")
    code = data.get("resultCode")
    if code in (3, "3"):
        return {"result": [], "totalCount": 0}
    if code not in (0, 200, "0", "200"):
        raise RuntimeError(f"API 오류 {code}: {data.get('resultMsg')}")
    return data


def fetch(cfg: dict) -> dict:
    key = os.environ.get("DATA_GO_KR_KEY", "").strip()
    if not key:
        raise NotConfigured("미설정: 인증키 DATA_GO_KR_KEY 없음")
    today = today_kst()
    base = {"serviceKey": key, "resultType": "json", "numOfRows": ROWS,
            "pbancBgngYmd": (today - timedelta(days=90)).isoformat(), "pbancEndYmd": today.isoformat()}
    jobs, seen, total = [], 0, None
    for page in range(1, MAX_PAGES + 1):
        if page > 1:
            time.sleep(1)
        data = _request({**base, "pageNo": page})
        items = data.get("result") or []
        total = data.get("totalCount", total)
        seen += len(items)
        for item in items:
            j = pick(item, cfg)
            if j and j["id"] != "alio-":
                jobs.append(j)
        if not items or (total is not None and seen >= int(total)):
            break
    return {"jobs": jobs, "posts": []}
