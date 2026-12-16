"""공공데이터포털 '전남광주통합특별시_지역 공공일자리 정보' (식별자 15143368).

인증키: 환경변수 DATA_GO_KR_KEY (alio 와 같은 키, 활용신청은 따로)
※ 요청 주소·파라미터·응답 항목은 명세를 확인한 뒤 채운다 (CLAUDE.md 4장: 추측 금지).
공공 출처이므로 기관 유형은 '공공기관', window="90d". 제목에 물리치료 단어가 없으면 '확인 필요' 태그.
"""
from __future__ import annotations

import os

from ._common import NotConfigured, has_pt_keyword, make_job

NAME = "지역 공공일자리"
SPEC: dict = {"url": ""}  # 명세 확인 후 채움


def to_job(cfg: dict, *, job_id: str, corp: str, title: str, address: str, career: str = "", employ: str = "",
           pay: str = "", reg: str = "", deadline: str = "", url: str = "") -> dict:
    tags = [] if has_pt_keyword(title, cfg) else ["확인 필요"]
    return make_job(source=NAME, rid=f"gjpub-{job_id}", corp=corp, title=title, address=address, cfg=cfg,
                    career_text=career, employ_type=employ, pay_text=pay, reg=reg, deadline=deadline, url=url,
                    extra_tags=tags, window="90d")


def fetch(cfg: dict) -> dict:
    if not os.environ.get("DATA_GO_KR_KEY", "").strip():
        raise NotConfigured("미설정: 인증키 DATA_GO_KR_KEY 없음")
    if not SPEC["url"]:
        raise NotConfigured("미설정: 인증키는 있음, API 명세 필요 (docs/PROMPTS_v2.md 5)")
    raise NotConfigured("미설정: 응답 처리 코드 미완성")
