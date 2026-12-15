"""네이버 검색 API — 카페글 검색 (검색에 공개된 글만).

인증: 환경변수 NAVER_CLIENT_ID, NAVER_CLIENT_SECRET
※ 요청 주소·헤더·응답 항목은 사용자가 받은 API 문서를 붙여 줄 때 채운다 (추측 금지).
채택 기준(이미 완성): 제목에 jobWords(구인·모집·채용…) 하나 + searchKeywords(물리치료…) 하나가 모두 있어야 함.
저장: 제목·카페 이름·날짜·링크만. 본문 요약·작성자는 저장하지 않는다.
"""
from __future__ import annotations

import os

from ._common import NotConfigured, clean_title, has_job_word, has_pt_keyword, make_post, only_excluded

NAME = "네이버 카페"
SPEC: dict = {"url": ""}  # 명세 받은 뒤 채움


def accept_title(title: str, cfg: dict) -> bool:
    t = clean_title(title)
    return has_job_word(t, cfg) and has_pt_keyword(t, cfg) and not only_excluded(t, cfg)


def to_post(cfg: dict, *, title: str, link: str, cafe_name: str = "", date_text: str = "") -> dict | None:
    if not accept_title(title, cfg):
        return None
    return make_post(source=NAME, id_prefix="naver-cafe", board=cafe_name or "네이버 카페",
                     title=title, url=link, cfg=cfg, date_text=date_text)


def fetch(cfg: dict) -> dict:
    cid = os.environ.get("NAVER_CLIENT_ID", "").strip()
    secret = os.environ.get("NAVER_CLIENT_SECRET", "").strip()
    if not (cid and secret):
        raise NotConfigured("미설정: NAVER_CLIENT_ID / NAVER_CLIENT_SECRET 없음")
    if not SPEC["url"]:
        raise NotConfigured("미설정: 키는 있음, API 문서(요청 주소·헤더) 필요 (docs/PROMPTS.md 5)")
    raise NotConfigured("미설정: 응답 처리 코드 미완성")
