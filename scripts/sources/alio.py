"""공공데이터포털 '공공기관 채용정보' API (잡알리오).

인증키: 환경변수 DATA_GO_KR_KEY
※ 요청 주소·파라미터·응답 항목은 명세를 붙여 줄 때 채운다 (추측 금지).
보건직 통합 공고처럼 제목에 물리치료 단어가 없으면 버리지 않고 '확인 필요' 태그를 붙인다.
"""
from __future__ import annotations

import os

from ._common import NotConfigured, has_pt_keyword, make_job

NAME = "잡알리오"
SPEC: dict = {"url": ""}  # 명세 받은 뒤 채움


def to_job(cfg: dict, *, job_id: str, corp: str, title: str, address: str, career: str = "", employ: str = "",
           pay: str = "", reg: str = "", deadline: str = "", url: str = "", field: str = "") -> dict:
    tags = [] if has_pt_keyword(title, cfg) else ["확인 필요"]
    return make_job(source=NAME, rid=f"alio-{job_id}", corp=corp, title=title, address=address, cfg=cfg,
                    career_text=career, employ_type=employ, pay_text=pay, reg=reg, deadline=deadline, url=url,
                    extra_text=field, extra_tags=tags, window="90d")


def fetch(cfg: dict) -> dict:
    key = os.environ.get("DATA_GO_KR_KEY", "").strip()
    if not key:
        raise NotConfigured("미설정: 인증키 DATA_GO_KR_KEY 없음")
    if not SPEC["url"]:
        raise NotConfigured("미설정: 인증키는 있음, API 명세 필요 (docs/PROMPTS.md 4)")
    raise NotConfigured("미설정: 응답 처리 코드 미완성")
