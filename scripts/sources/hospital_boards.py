"""병원 채용 사이트 (config.json hospitalBoards) — 키 없이, 6시간마다.

규칙 (CLAUDE.md 4장)
  1) 교수님이 공식 주소로 확인한 listUrl 만 읽는다. 비어 있으면 건너뜀.
  2) robots.txt 가 막으면 수집하지 않음 → hospitalsLinkOnly 로 옮길 대상으로 보고.
  3) 목록에서 제목·등록일·마감일·링크만 읽는다. 물리치료 단어가 없으면 버리되,
     '보건직'처럼 직종이 묶인 공고는 '확인 필요' 태그를 달아 남긴다.
  4) JS로만 그려지거나 로그인이 필요한 페이지(글을 못 찾음)는 실패로 보고 → hospitalsLinkOnly.
  5) 병원마다 파서를 만들지 않고 학과 게시판과 같은 공통 파서(표 <tr> / 목록 <li>)를 쓴다.
     parser 힌트(table / list / generic)는 모두 이 공통 파서로 처리된다.
  병원 사이 1초 이상 쉰다. 3곳 이상 실패하면 meta.json 메모로 알린다.
"""
from __future__ import annotations

import time

from ._common import NotConfigured, has_pt_keyword, short_hash
from .kwu_board import _get, check_robots, parse_board_html, to_job

NAME = "병원 채용 사이트"
MIXED_WORDS = ("보건직", "의료기사", "보건의료직", "의료기술직")
FAILED: list[str] = []  # collect.py 가 meta 메모에 씀


def fetch(cfg: dict) -> dict:
    boards = [b for b in cfg.get("hospitalBoards", []) if (b.get("listUrl") or "").strip()]
    if not boards:
        raise NotConfigured("미설정: hospitalBoards 의 listUrl(공식 채용 게시판 주소) 확인 필요")
    FAILED.clear()
    jobs = []
    for i, b in enumerate(boards):
        if i:
            time.sleep(1.2)
        url = b["listUrl"].strip()
        try:
            check_robots(url)
            res = _get(url)
            res.raise_for_status()
            if not res.encoding or res.encoding.lower() == "iso-8859-1":
                res.encoding = res.apparent_encoding or "utf-8"
            items = parse_board_html(res.text, url)
            if not items:
                raise ValueError("글 목록을 찾지 못함 (JS 화면·로그인 필요 가능)")
        except Exception as e:  # 병원 하나가 실패해도 계속
            FAILED.append(f"{b['name']}: {type(e).__name__}: {e}"[:160])
            continue
        for title, link, dtext in items[:30]:
            if not has_pt_keyword(title, cfg) and not any(w in title for w in MIXED_WORDS):
                continue
            t = title if title.lstrip().startswith("[") else f"[{b['name']}] {title}"
            jobs.append(to_job(cfg, t, link or url, dtext, source=NAME,
                               id_prefix=f"hosp-{short_hash(b['name'])[:6]}", window="90d", sido=b.get("sido")))
    if not jobs and FAILED:
        raise RuntimeError(f"모든 병원 실패 ({len(FAILED)}곳): " + " / ".join(FAILED[:3]))
    return {"jobs": jobs, "posts": []}
