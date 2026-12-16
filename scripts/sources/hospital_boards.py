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

import re
import time

from ._common import NotConfigured, has_pt_keyword, short_hash
from .kwu_board import DATE_RE, _get, check_robots, parse_board_html, set_query, to_job

NAME = "병원 채용 사이트"
MIXED_WORDS = ("보건직", "의료기사", "보건의료직", "의료기술직")
# 채용 '결과' 안내 글은 공고가 아니므로 버린다
RESULT_WORDS = ("합격자", "결과 발표", "결과발표", "서류전형 결과", "면접전형 안내", "후보자 등록", "채용 취소", "결과 안내",
                "전형 발표", "일정 공고", "일정공고", "시험 안내", "면접 안내", "부정행위")
# '보건직(방사선사)'처럼 다른 직종만 적힌 통합 공고는 물리치료사 모집이 아님
OTHER_JOBS = ("방사선사", "임상병리사", "작업치료사", "치과위생사", "간호", "약사", "영양사", "의무기록", "응급구조사",
              "언어재활사", "언어치료사")


# keepGeneral=true 병원: 직종이 안 적힌 '직원 채용 공고'(통합 공고)도 '확인 필요'로 남김. 단 아래 직군은 제외
GENERAL_EXCLUDE = ("기술직", "시설", "행정", "사무", "전산", "인턴", "전공의", "레지던트", "전임의", "교수", "의사")


def keep_title(title: str, cfg: dict, keep_general: bool = False) -> tuple[bool, bool]:
    """(남길지, 확인 필요인지)."""
    if any(w in title for w in RESULT_WORDS):
        return False, False
    if has_pt_keyword(title, cfg):
        return True, False
    if any(w in title for w in MIXED_WORDS) and not any(w in title for w in OTHER_JOBS):
        return True, True
    if keep_general and "직원" in title and "채용" in title and not any(w in title for w in GENERAL_EXCLUDE + OTHER_JOBS):
        return True, True
    return False, False


def row_period(row: str, title: str) -> tuple[str | None, bool | None]:
    """목록 한 줄의 '시작일 ~ 마감일'에서 마감일, 줄에 '마감'·'접수마감'이 있으면 마감으로 본다(제목 글자는 빼고)."""
    rest = row.replace(title, " ")
    m = re.search(DATE_RE.pattern + r"[^~\d]{0,20}~\s*" + DATE_RE.pattern, rest)
    end = m.group(2) if m else None
    return end, (True if "마감" in rest else None)


def board_pages(b: dict) -> list[str]:
    """listUrl 과 그 다음 쪽 주소들 (config: pages 최대 9, pageParam 기본 'page')."""
    url = b["listUrl"].strip()
    n = max(1, min(int(b.get("pages", 1) or 1), 9))
    return [url] + [set_query(url, **{b.get("pageParam") or "page": k}) for k in range(2, n + 1)]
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
        items = []
        try:
            check_robots(url)
            for k, page_url in enumerate(board_pages(b)):
                if k:
                    time.sleep(1.2)
                res = _get(page_url)
                res.raise_for_status()
                if not res.encoding or res.encoding.lower() == "iso-8859-1":
                    res.encoding = res.apparent_encoding or "utf-8"
                got = parse_board_html(res.text, url, with_row=True)
                if not got:
                    if k == 0:
                        raise ValueError("글 목록을 찾지 못함 (JS 화면·로그인 필요 가능)")
                    break
                items += got
        except Exception as e:  # 병원 하나가 실패해도 계속
            FAILED.append(f"{b['name']}: {type(e).__name__}: {e}"[:160])
            continue
        for title, link, dtext, row in items:
            keep, _check = keep_title(title, cfg, bool(b.get("keepGeneral")))
            if not keep:
                continue
            t = title if title.lstrip().startswith("[") else f"[{b['name']}] {title}"
            end, closed = row_period(row, title)
            jobs.append(to_job(cfg, t, link or url, dtext, source=NAME,
                               id_prefix=f"hosp-{short_hash(b['name'])[:6]}", window="90d", sido=b.get("sido"),
                               deadline=end, closed=closed))
    if not jobs and FAILED:
        raise RuntimeError(f"모든 병원 실패 ({len(FAILED)}곳): " + " / ".join(FAILED[:3]))
    return {"jobs": jobs, "posts": []}
