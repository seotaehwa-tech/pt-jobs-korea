"""네이버 API HUB — 카페글 검색 (검색에 공개된 글만).

인증: 환경변수 NAVER_CLIENT_ID, NAVER_CLIENT_SECRET (NAVER API HUB의 Client ID / Client Secret)
명세 확인: 2026-12-16, https://api.ncloud-docs.com/docs/naver-api-hub-search-cafearticle 공식 문서를 직접 열어 확인.
  요청  : GET https://naverapihub.apigw.ntruss.com/search/v1/cafearticle
          헤더 X-NCP-APIGW-API-KEY-ID: {Client ID}, X-NCP-APIGW-API-KEY: {Client Secret}
          쿼리 query(필, UTF-8) display(1~100) start(1~1000) sort(sim|date) format(json|xml)
  응답  : {lastBuildDate, total, start, display, items:[{title, link, description, cafename, cafeurl}]}
          title·description 의 검색어 부분은 <b> 태그로 감싸져 옴. 하루 호출 한도 25,000회.
채택 기준: 제목에 jobWords(구인·모집·채용…) 하나 + searchKeywords(물리치료…) 하나가 모두 있어야 함.
저장: 제목·카페 이름·링크만. 본문 요약(description)·작성자는 저장하지 않는다.
응답에 글 작성일이 없으므로 date 는 '처음 수집한 날'로 두고, 이후 실행에서도 바꾸지 않는다(collect.py).
"""
from __future__ import annotations

import os
import time

from ._common import NotConfigured, clean_title, has_job_word, has_pt_keyword, make_post, only_excluded

NAME = "네이버 카페"
SPEC: dict = {"url": "https://naverapihub.apigw.ntruss.com/search/v1/cafearticle"}


def accept_title(title: str, cfg: dict) -> bool:
    t = clean_title(title)
    return has_job_word(t, cfg) and has_pt_keyword(t, cfg) and not only_excluded(t, cfg)


def to_post(cfg: dict, *, title: str, link: str, cafe_name: str = "", date_text: str = "") -> dict | None:
    if not accept_title(title, cfg):
        return None
    return make_post(source=NAME, id_prefix="naver-cafe", board=clean_title(cafe_name) or "네이버 카페",
                     title=title, url=link, cfg=cfg, date_text=date_text)


def _search(cid: str, secret: str, query: str, display: int) -> list[dict]:
    import requests

    res = requests.get(SPEC["url"], params={"query": query, "display": display, "start": 1, "sort": "date",
                                            "format": "json"},
                       headers={"X-NCP-APIGW-API-KEY-ID": cid, "X-NCP-APIGW-API-KEY": secret}, timeout=20)
    if res.status_code >= 400:
        try:
            body = res.json()
            code = body.get("errorCode") or (body.get("error") or {}).get("errorCode") or ""
        except ValueError:
            code = ""
        hint = " (Client ID·Secret 확인 또는 검색 API 이용 신청 필요)" if res.status_code in (401, 403) else ""
        raise RuntimeError(f"HTTP {res.status_code} {code}{hint}".strip())
    return res.json().get("items") or []


def fetch(cfg: dict) -> dict:
    cid = os.environ.get("NAVER_CLIENT_ID", "").strip()
    secret = os.environ.get("NAVER_CLIENT_SECRET", "").strip()
    if not (cid and secret):
        raise NotConfigured("미설정: NAVER_CLIENT_ID / NAVER_CLIENT_SECRET 없음")
    sc = cfg.get("sources", {}).get("naver_cafe", {})
    queries = sc.get("queries") or ["물리치료사 구인"]
    display = max(1, min(int(sc.get("display", 100)), 100))
    posts, seen = [], set()
    for i, q in enumerate(queries):
        if i:
            time.sleep(0.5)
        for it in _search(cid, secret, q, display):
            p = to_post(cfg, title=it.get("title", ""), link=it.get("link", ""), cafe_name=it.get("cafename", ""))
            if p and p["id"] not in seen:
                seen.add(p["id"])
                posts.append(p)
    return {"jobs": [], "posts": posts}
