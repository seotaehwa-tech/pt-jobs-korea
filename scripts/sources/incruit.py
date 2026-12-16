"""인크루트 채용공고.

공개된 공식 OPEN-API가 확인되기 전에는 수집하지 않는다(화면 스크래핑 금지, 이용약관).
config sources.incruit.enabled=false 이면 collect.py 가 '미설정'으로 기록한다.
인크루트와 제휴·API 제공이 확정되면 문서를 받아 사람인 모듈과 같은 방식으로 연결한다.
"""
from __future__ import annotations

from ._common import NotConfigured

NAME = "인크루트"


def fetch(cfg: dict) -> dict:
    raise NotConfigured("미설정: 공식 API 확인 전 — 수집하지 않음")
