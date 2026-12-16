"""사람인 채용공고 — 사람인 공식 오픈 API(승인 필요).

인증키: 환경변수 SARAMIN_ACCESS_KEY (사람인 오픈 API 이용 신청·승인 후 발급)
※ 요청 주소·파라미터·응답 항목은 승인 후 받은 공식 문서를 확인한 뒤 채운다 (CLAUDE.md 4장: 추측 금지).
※ 사람인 화면(웹페이지)을 읽어 오는 방식은 쓰지 않는다(이용약관).
"""
from __future__ import annotations

import os

from ._common import NotConfigured, make_job

NAME = "사람인"
SPEC: dict = {"url": ""}  # 공식 문서 확인 후 채움


def to_job(cfg: dict, *, job_id: str, corp: str, title: str, address: str, career: str = "", employ: str = "",
           pay: str = "", reg: str = "", deadline: str = "", url: str = "") -> dict:
    return make_job(source=NAME, rid=f"saramin-{job_id}", corp=corp, title=title, address=address, cfg=cfg,
                    career_text=career, employ_type=employ, pay_text=pay, reg=reg, deadline=deadline, url=url,
                    window="current")


def fetch(cfg: dict) -> dict:
    if not os.environ.get("SARAMIN_ACCESS_KEY", "").strip():
        raise NotConfigured("미설정: 인증키 SARAMIN_ACCESS_KEY 없음 (사람인 오픈 API 승인 필요)")
    if not SPEC["url"]:
        raise NotConfigured("미설정: 키는 있음, 공식 API 문서 확인 필요")
    raise NotConfigured("미설정: 응답 처리 코드 미완성")
