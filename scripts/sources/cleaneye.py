"""지방공공기관 채용정보 (클린아이 잡플러스).

공식 OPEN-API가 확인되기 전에는 수집하지 않는다(화면 스크래핑 금지). config sources.cleaneye.enabled=false 이면
collect.py 가 '미설정'으로 기록하고, 화면 9번 섹션(직접 확인)에 링크로 안내한다.
"""
from __future__ import annotations

from ._common import NotConfigured

NAME = "클린아이"
SPEC: dict = {"url": ""}  # 공식 API 확인 후 채움


def fetch(cfg: dict) -> dict:
    raise NotConfigured("미설정: 공식 API 확인 전 — 직접 확인 링크로 안내")
