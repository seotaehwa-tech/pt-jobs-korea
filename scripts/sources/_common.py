"""출처 모듈이 함께 쓰는 정리 도구 (지역·기관 유형·경력·급여·마감일 판정).

각 출처 모듈은 공고를 make_job(), 게시글을 make_post()로 만들어 돌려주면
CLAUDE.md 3장 형식이 자동으로 맞춰진다.
"""
from __future__ import annotations

import hashlib
import html
import re
from datetime import date, datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
ORG_TYPES = ["대학·종합병원", "재활·요양병원", "정형외과·의원", "한방", "보건소·공공", "통합돌봄", "스포츠·센터"]
# HTTP 머리글은 영문만 가능 → 사이트 이름을 영문으로 밝힘
USER_AGENT = "pt-jobs-korea/1.0 (Nationwide physical therapist job board; Kwangju Women's University PT dept.)"


class NotConfigured(Exception):
    """키·주소·명세가 없어 이 출처를 건너뛸 때 (meta.json 에 '미설정'으로 기록)."""


# ─────────────────────────────── 기본 도구 ───────────────────────────────
def now_kst() -> datetime:
    return datetime.now(KST).replace(microsecond=0)


def today_kst() -> date:
    return now_kst().date()


def squash(text: str | None) -> str:
    return re.sub(r"\s+", "", text or "")


def clean_title(text: str | None) -> str:
    """검색 결과의 <b> 태그·HTML 기호 제거."""
    t = re.sub(r"<[^>]+>", "", text or "")
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def norm_corp(name: str | None) -> str:
    """기관명 비교용: 괄호와 그 안 내용, ㈜·법인 표기, 공백 제거."""
    s = re.sub(r"[\(\[（【].*?[\)\]）】]", "", name or "")
    for w in ("㈜", "주식회사", "의료법인", "재단법인", "사회복지법인"):
        s = s.replace(w, "")
    return squash(s).lower()


def short_hash(*parts: str) -> str:
    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:12]


def is_placeholder(value: str | None) -> bool:
    return not value or not value.strip() or value.strip().startswith("여기에")


# ─────────────────────────────── 지역 ───────────────────────────────
_SIGUNGU = re.compile(r"^[가-힣]{1,6}(시|군|구)$")


def parse_region(text: str | None, cfg: dict) -> tuple[str | None, str]:
    """주소나 제목 → (시도 짧은 이름, 시군구). 모르면 (None, "").

    예) "서울특별시 노원구 ..." → ("서울", "노원구")
        "경기도 광주시 ..."     → ("경기", "광주시")   ※ 광주광역시와 구별
        "전남광주통합특별시 북구" → ("광주", "북구")
        "[전남 순천] ..."       → ("전남", "")
    """
    if not text:
        return None, ""
    t = re.sub(r"[\[\]\(\)/,·|<>]", " ", text)
    tokens = t.split()

    merged = cfg.get("mergedSido", {})
    mname = merged.get("name", "")
    if mname and mname in t:
        rest = t.split(mname, 1)[1].split()
        nxt = rest[0] if rest else ""
        if nxt in merged.get("gwangjuDistricts", []):
            return "광주", nxt
        return "전남", nxt if _SIGUNGU.match(nxt) else ""

    alias_to_sido = {}
    for sido, words in cfg.get("sidoAliases", {}).items():
        for w in words:
            alias_to_sido[w] = sido
    for i, tok in enumerate(tokens):
        sido = alias_to_sido.get(tok)
        if not sido:
            # "서울시", "부산시" 같은 표기
            if tok.endswith("시") and tok[:-1] in alias_to_sido and tok[:-1] in ("서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종"):
                # 단, "경기 광주시"처럼 앞에 시도가 이미 있으면 시군구로 처리됨(아래 next 토큰 로직)
                sido = alias_to_sido[tok[:-1]]
            else:
                continue
        nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
        return sido, nxt if _SIGUNGU.match(nxt) else ""
    # 붙여 쓴 주소 (예: "광주광역시광산구")
    st = squash(text)
    for alias in sorted(alias_to_sido, key=len, reverse=True):
        if len(alias) >= 4 and st.startswith(alias):
            m = re.match(r"([가-힣]{1,6}?(시|군|구))", st[len(alias):])
            return alias_to_sido[alias], m.group(1) if m else ""
    return None, ""


# ─────────────────────────────── 분류 ───────────────────────────────
def classify_org(corp: str, title: str, cfg: dict) -> str:
    """기관명(없으면 제목)에서 '가장 긴 키워드'가 맞은 유형. 예) 튼튼한의원 → 한방 ('한의원' > '의원')."""
    kw = cfg.get("orgTypeKeywords", {})
    for target in (squash(corp), squash(corp + title)):
        best, best_len = "", 0
        for t in ORG_TYPES:
            for k in kw.get(t, []):
                k = squash(k)
                if k and k in target and len(k) > best_len:
                    best, best_len = t, len(k)
        if best:
            return best
    return ""


def classify_career(text: str, cfg: dict) -> str:
    t = squash(text)
    if any(squash(k) in t for k in cfg.get("newGradKeywords", [])):
        return "신입가능"
    if "경력" in t:
        return "경력"
    return "미기재"


def find_tags(text: str, cfg: dict) -> list[str]:
    t = squash(text)
    return [tag for tag, words in cfg.get("tagKeywords", {}).items() if any(squash(w) in t for w in words)]


def has_pt_keyword(text: str, cfg: dict) -> bool:
    t = squash(text)
    return any(squash(k) in t for k in cfg.get("searchKeywords", []))


def only_excluded(text: str, cfg: dict) -> bool:
    """작업치료사·언어치료사 등'만' 모집하는 글이면 True."""
    t = squash(text)
    return any(squash(k) in t for k in cfg.get("excludeOnly", [])) and not has_pt_keyword(text, cfg)


def has_job_word(text: str, cfg: dict) -> bool:
    t = squash(text)
    return any(squash(k) in t for k in cfg.get("jobWords", []))


# ─────────────────────────────── 급여·날짜 ───────────────────────────────
def parse_pay(text: str | None) -> tuple[int | None, str]:
    """급여 글자 → (월급 원 단위 또는 None, 화면 표시 글자). 연봉은 ÷12, 시급·일급·건당은 None."""
    raw = (text or "").strip()
    if not raw:
        return None, "급여 미기재"
    t = squash(raw).replace(",", "")
    if any(k in t for k in ("시급", "일급", "건당", "시간당", "일당")):
        return None, raw
    m = re.search(r"(\d+(?:\.\d+)?)(억|만원|만|천원|원)?", t)
    if not m:
        return None, raw
    num, unit = float(m.group(1)), m.group(2) or ""
    if unit == "억":
        won = num * 100_000_000
    elif unit in ("만원", "만"):
        won = num * 10_000
    elif unit == "천원":
        won = num * 1_000
    elif unit == "원" or num >= 100_000:
        won = num
    else:
        won = num * 10_000  # 단위 없는 260 → 260만원
    annual = "연봉" in t or t.startswith("연") or "/년" in t or (won >= 15_000_000 and "월" not in t)
    monthly = won / 12 if annual else won
    if not 500_000 <= monthly <= 30_000_000:
        return None, raw
    return int(round(monthly, -3)), raw


def parse_date(text: str | None, today: date | None = None, *, default: str = "상시") -> str:
    """'2026.12.31', '20261231', '12/31', '상시', '채용시까지' → 'YYYY-MM-DD' 또는 default."""
    today = today or today_kst()
    t = (text or "").strip()
    if not t or any(k in t for k in ("상시", "채용시", "채용 시", "마감시", "충원")):
        return default
    m = re.search(r"(\d{4})\s*[-./년]\s*(\d{1,2})\s*[-./월]\s*(\d{1,2})", t)
    if m:
        y, mo, d = map(int, m.groups())
    elif (m := re.search(r"(?<!\d)(\d{4})(\d{2})(\d{2})(?!\d)", t)):
        y, mo, d = map(int, m.groups())
    elif (m := re.search(r"(?<!\d)(\d{2})[.\-/](\d{1,2})[.\-/](\d{1,2})(?!\d)", t)):
        y, mo, d = 2000 + int(m.group(1)), int(m.group(2)), int(m.group(3))
    elif (m := re.search(r"(\d{1,2})\s*[-./월]\s*(\d{1,2})", t)):
        mo, d = map(int, m.groups())
        y = today.year if (mo, d) >= (today.month, today.day) or today.month - mo <= 2 else today.year + 1
    else:
        return default
    try:
        return date(y, mo, d).isoformat()
    except ValueError:
        return default


# ─────────────────────────────── 행 만들기 ───────────────────────────────
def make_job(*, source: str, rid: str, corp: str, title: str, address: str, cfg: dict,
             career_text: str = "", employ_type: str = "", pay_text: str = "", reg: str = "",
             deadline: str = "", url: str = "", extra_text: str = "", extra_tags: list[str] | None = None) -> dict:
    """채용 공고형 한 건 (CLAUDE.md 3-1). firstSeen 은 collect.py 가 채운다."""
    today = today_kst()
    sido, sigungu = parse_region(address, cfg)
    pay, pay_label = parse_pay(pay_text)
    dl = parse_date(deadline, today)
    full = " ".join([title, career_text, employ_type, pay_text, extra_text])
    career = classify_career(full, cfg)
    if not employ_type:
        employ_type = next((w for w in ("정규직", "계약직", "기간제", "파트타임", "시간제", "인턴") if w in full), "")
    tags = find_tags(full, cfg)
    for t in extra_tags or []:
        if t not in tags:
            tags.append(t)
    return {
        "id": rid,
        "source": source,
        "corp": (corp or "").strip(),
        "title": clean_title(title)[:80],
        "sido": sido,
        "sigungu": sigungu,
        "orgType": classify_org(corp, title, cfg),
        "career": career,
        "employType": employ_type,
        "payMonthly": pay,
        "payText": pay_label,
        "tags": tags,
        "reg": parse_date(reg, today, default=today.isoformat()),
        "deadline": dl,
        "status": "마감" if dl != "상시" and dl < today.isoformat() else "모집중",
        "firstSeen": None,
        "url": (url or "").strip(),
    }


def make_post(*, source: str, id_prefix: str, board: str, title: str, url: str, cfg: dict, date_text: str = "") -> dict:
    """게시글형 한 건 (CLAUDE.md 3-2). 제목·출처·날짜·링크만 — 본문·작성자 저장 금지."""
    title = clean_title(title)
    sido, _ = parse_region(title, cfg)
    return {
        "id": f"{id_prefix}-{short_hash(url or '', title)}",
        "source": source,
        "board": board,
        "title": title[:100],
        "sido": sido,
        "date": parse_date(date_text, default=today_kst().isoformat()),
        "firstSeen": None,
        "url": (url or "").strip(),
    }


# ─────────────────────────────── 기관명 → 지역 사전 ───────────────────────────────
def org_bracket(title: str | None) -> str:
    """제목 맨 앞 [기관명]. 예) "[연세대학교 용인세브란스병원] 계약직 …" → "연세대학교 용인세브란스병원" """
    m = re.match(r"\s*[\[【]([^\]】]+)[\]】]", title or "")
    return m.group(1).strip() if m else ""


def region_from_org(name: str | None, cfg: dict) -> str | None:
    """config.json orgRegions 사전에서 기관명으로 시도 찾기. 띄어쓰기 무시, 가장 긴 이름이 맞은 것 우선.
    예) "연세대학교 용인세브란스병원" → '용인세브란스'(경기). 사전에 없으면 None(= 지역 미상)."""
    target = squash(name)
    if not target:
        return None
    best, best_len = None, 0
    for key, sido in cfg.get("orgRegions", {}).items():
        k = squash(key)
        if k and k in target and len(k) > best_len:
            best, best_len = sido, len(k)
    return best
