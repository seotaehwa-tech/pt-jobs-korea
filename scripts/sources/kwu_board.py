"""광주여대 물리치료학과 홈페이지 취업공지 게시판 (키 없이 동작).

config.json sources.kwu_board
  url  : 게시판 '목록' 페이지 주소
  rss  : 게시판 RSS 주소 (있으면 RSS 우선)
  requireKeyword : true 면 제목에 물리치료 단어가 있는 글만 (기본 false — 학과 취업공지는 모두 관련 글)
  limit : 최신 몇 건까지 (기본 30)
  pages : 목록 몇 쪽까지 읽을지 (기본 1쪽 = 10건. 학과 서버 부담을 줄이려 3쪽 이하 권장)

광주여대 학과 홈페이지(pt.kwu.ac.kr) 게시판 구조 — 2026-12-15 확인
  목록: /mod/board/list.do?MID=PT_B07040101&page=N  (한 쪽 10건, 표 <tr> 한 줄 = 글 1건)
  제목: <td class="subject"><a href="/mod/board/view.do?MID=...&DOC_NO=...">  날짜: <td class="date">YYYY-MM-DD
  robots.txt: 없음(404) → 자동 확인 제한 없음

지키는 것 (CLAUDE.md 4·6장)
  - 요청 전에 robots.txt 확인. 막혀 있으면 수집하지 않고 오류로 기록 → linkOnly 로 옮길 것
  - User-Agent 에 사이트 이름을 밝힘
  - 한 번 실행에 목록 1페이지(또는 RSS 1개)만 요청 → 1시간에 1번
  - 제목·날짜·링크만 저장 (본문·작성자 저장 안 함)

v2: 글을 jobs.json 공고로 넣는다 (source="광주여대 취업공지", window="90d", CLAUDE.md 3-1)
  corp = 제목 맨 앞 [기관명], 지역 = config orgRegions 사전, 마감일 = 제목의 "~12/31" 등, 없으면 "확인 필요".
  제목에 물리치료 단어가 없는 글(예: 트레이너 채용)은 버리지 않고 '확인 필요' 태그.
  id 는 v1 게시글 id 와 같게 만들어 '처음 본 시각'이 이어진다.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse
from urllib.robotparser import RobotFileParser

from ._common import (USER_AGENT, NotConfigured, clean_title, has_pt_keyword, is_placeholder, make_job, org_bracket,
                      region_from_org, short_hash)

NAME = "광주여대 취업공지"
DEADLINE_RE = re.compile(r"(?:~|마감\s*:?\s*)\s*(\d{4}[-./]\d{1,2}[-./]\d{1,2}|\d{1,2}[./]\d{1,2}|\d{1,2}월\s*\d{1,2}일)")
DATE_RE = re.compile(r"(?<!\d)(\d{4}[-./]\d{1,2}[-./]\d{1,2}|\d{2}[-./]\d{1,2}[-./]\d{1,2})(?!\d)")


def _get(url: str) -> "requests.Response":  # noqa: F821
    import requests

    res = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=20)
    return res


def set_query(url: str, **params) -> str:
    """주소의 ?뒤 값을 바꾸거나(값 있음) 지움(None)."""
    p = urlparse(url)
    q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if k not in params]
    q += [(k, str(v)) for k, v in params.items() if v is not None]
    return urlunparse(p._replace(query=urlencode(q)))


def check_robots(url: str) -> None:
    """robots.txt 가 이 주소를 막으면 PermissionError."""
    p = urlparse(url)
    robots_url = f"{p.scheme}://{p.netloc}/robots.txt"
    try:
        res = _get(robots_url)
    except Exception:
        return  # robots.txt 를 못 읽으면(없음) 일반 규칙상 허용
    if res.status_code >= 400:
        return
    rp = RobotFileParser()
    rp.parse(res.text.splitlines())
    if not rp.can_fetch(USER_AGENT, url):
        raise PermissionError(f"robots.txt 가 자동 확인을 막고 있음 ({robots_url}) → config linkOnly 로 옮기세요")


# ─────────────────────────────── RSS ───────────────────────────────
def parse_rss(text: str) -> list[tuple[str, str, str]]:
    root = ET.fromstring(text.encode("utf-8") if isinstance(text, str) else text)
    out = []
    for item in root.iter():
        tag = item.tag.split("}")[-1]
        if tag not in ("item", "entry"):
            continue
        get = lambda name: next((c for c in item if c.tag.split("}")[-1] == name), None)  # noqa: E731
        t, link = get("title"), get("link")
        href = (link.text or link.get("href", "")) if link is not None else ""
        d = get("pubDate") or get("published") or get("updated") or get("date")
        dtext = (d.text or "") if d is not None else ""
        try:
            dtext = parsedate_to_datetime(dtext).date().isoformat()
        except (TypeError, ValueError):
            pass
        if t is not None and (t.text or "").strip():
            out.append((t.text.strip(), href.strip(), dtext))
    return out


# ─────────────────────────────── 목록 HTML ───────────────────────────────
class _BoardParser(HTMLParser):
    """표(<tr>) 또는 목록(<li>) 한 줄마다 [링크 글자, 주소]와 줄 전체 글자를 모은다."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows: list[dict] = []
        self._row: dict | None = None
        self._a: dict | None = None
        self._depth = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("tr", "li"):
            self._row = {"links": [], "text": []}
            self._depth += 1
        elif tag == "a" and self._row is not None:
            self._a = {"href": a.get("href") or "", "onclick": a.get("onclick") or "", "text": []}

    def handle_endtag(self, tag):
        if tag == "a" and self._a is not None and self._row is not None:
            self._a["text"] = " ".join("".join(self._a["text"]).split())
            self._row["links"].append(self._a)
            self._a = None
        elif tag in ("tr", "li") and self._row is not None:
            self._row["text"] = " ".join(" ".join(self._row["text"]).split())
            self.rows.append(self._row)
            self._row = None
            self._depth -= 1

    def handle_data(self, data):
        if self._row is not None:
            self._row["text"].append(data)
        if self._a is not None:
            self._a["text"].append(data)


def parse_board_html(text: str, base_url: str, with_row: bool = False) -> list[tuple]:
    """(제목, 링크, 날짜) 목록. with_row=True 면 줄 전체 글자도 붙여 (제목, 링크, 날짜, 줄 글자)."""
    p = _BoardParser()
    p.feed(text)
    out, seen = [], set()
    for row in p.rows:
        m = DATE_RE.search(row["text"])
        if not m or not row["links"]:
            continue
        best = max(row["links"], key=lambda x: len(x["text"]))
        title = best["text"]
        if len(title) < 4:
            continue
        href = best["href"]
        if not href or href.startswith("javascript") or href == "#":
            href = ""  # 자바스크립트 이동식 게시판: 목록 주소로 대신 연결
        # 글 주소의 page=1 같은 쪽 번호는 지움 → 글이 2쪽으로 밀려도 같은 글로 인식
        url = set_query(urljoin(base_url, href), page=None) if href else base_url
        key = (title, url)
        if key in seen:
            continue
        seen.add(key)
        out.append((title, url, m.group(1), row["text"]) if with_row else (title, url, m.group(1)))
    return out


# ─────────────────────────────── 실행 ───────────────────────────────
def fetch(cfg: dict) -> dict:
    sc = cfg.get("sources", {}).get("kwu_board", {})
    if not sc.get("enabled", True):
        raise NotConfigured("미설정: config 에서 꺼 둠 (enabled=false)")
    rss, url = (sc.get("rss") or "").strip(), (sc.get("url") or "").strip()
    if is_placeholder(rss) and is_placeholder(url):
        raise NotConfigured("미설정: config.json sources.kwu_board.url")
    board = sc.get("name", "학과 취업공지")
    limit = int(sc.get("limit", 30))

    use_rss = not is_placeholder(rss)
    check_robots(rss if use_rss else url)
    pages = 1 if use_rss else max(1, min(int(sc.get("pages", 1)), 5))
    items = []
    for n in range(1, pages + 1):
        target = rss if use_rss else (url if n == 1 else set_query(url, page=n))
        res = _get(target)
        res.raise_for_status()
        if not res.encoding or res.encoding.lower() == "iso-8859-1":
            res.encoding = res.apparent_encoding or "utf-8"
        got = parse_rss(res.text) if use_rss else parse_board_html(res.text, url)
        items += [x for x in got if x not in items]
        if not got:
            break
    if not items:
        raise ValueError("게시판에서 글 목록을 찾지 못함 — 게시판 모양이 바뀌었거나 주소가 목록 페이지가 아님")

    jobs = []
    for title, link, dtext in items[:limit]:
        if sc.get("requireKeyword") and not has_pt_keyword(title, cfg):
            continue
        jobs.append(to_job(cfg, title, link or url, dtext, window=sc.get("window", "90d")))
    return {"jobs": jobs, "posts": []}


def to_job(cfg: dict, title: str, link: str, dtext: str, *, source: str = NAME, id_prefix: str = "kwu",
           window: str = "90d", sido: str | None = None, deadline: str | None = None,
           closed: bool | None = None) -> dict:
    """게시판 글 한 줄 → 공고 한 건. 병원 채용 게시판(hospital_boards)도 같이 쓴다."""
    full = clean_title(title)
    corp = org_bracket(full)
    rest = re.sub(r"^\s*[\[【][^\]】]+[\]】]\s*", "", full) if corp else full
    m = DEADLINE_RE.search(full)
    tags = [] if has_pt_keyword(full, cfg) else ["확인 필요"]
    return make_job(source=source, rid=f"{id_prefix}-{short_hash(link or '', full)}", corp=corp, title=rest or full,
                    address="", cfg=cfg, reg=dtext, deadline=deadline or (m.group(1) if m else ""), url=link,
                    extra_tags=tags,
                    window=window, sido=sido or region_from_org(corp, cfg), deadline_default="확인 필요",
                    closed=closed if closed is not None else "마감" in re.sub(r"마감\s*[:~]?\s*\d.*", "", full))
