"""고용24 채용정보 OPEN-API (전국).

인증키: 환경변수 WORK24_API_KEY (GitHub Secrets)
※ 요청 주소·파라미터·응답 XML 항목은 사용자가 고용24 명세를 붙여 줄 때 채운다 (CLAUDE.md 4장: 추측 금지).

명세를 받으면 할 일
  1) SPEC 에 요청 주소를 넣는다.
  2) _request() 에서 requests.get(SPEC["url"], params={인증키, 검색어, 페이지...}, timeout=30)
  3) _parse() 에서 xml.etree.ElementTree 로 공고마다 아래 to_job() 호출
"""
from __future__ import annotations

import os

from ._common import NotConfigured, make_job

NAME = "고용24"
SPEC: dict = {"url": ""}  # 명세 받은 뒤 채움


def to_job(cfg: dict, *, job_id: str, corp: str, title: str, address: str, career: str = "", employ: str = "",
           pay: str = "", reg: str = "", deadline: str = "", url: str = "") -> dict:
    """명세의 응답 항목을 이 함수의 인자에 연결만 하면 된다."""
    return make_job(source=NAME, rid=f"work24-{job_id}", corp=corp, title=title, address=address, cfg=cfg,
                    career_text=career, employ_type=employ, pay_text=pay, reg=reg, deadline=deadline, url=url, window="current")


def fetch(cfg: dict) -> dict:
    key = os.environ.get("WORK24_API_KEY", "").strip()
    if not key:
        raise NotConfigured("미설정: 인증키 WORK24_API_KEY 없음")
    if not SPEC["url"]:
        raise NotConfigured("미설정: 인증키는 있음, API 명세 필요 (docs/PROMPTS.md 3)")
    raise NotConfigured("미설정: 응답 처리 코드 미완성")
