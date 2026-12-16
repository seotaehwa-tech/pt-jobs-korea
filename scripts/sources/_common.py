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
# v2 기관 유형 7종 (CLAUDE.md 2-2, 이 순서로 판정 — 먼저 걸리는 것으로 확정)
ORG_TYPES = ["대학병원급", "공공기관", "3차·종합병원급", "요양·복지시설", "병원급", "의원급", "기타(센터·기업)"]
ETC = "기타(센터·기업)"
REGION_GROUPS = {"수도권": ["서울", "경기", "인천"], "충청권": ["대전", "세종", "충북", "충남"],
                 "호남제주권": ["광주", "전북", "전남", "제주"], "영남강원권": ["부산", "대구", "울산", "경북", "경남", "강원"]}
FIELDS = ["신경계", "노인·요양재활", "근골격계(도수)", "일반·기타"]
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


# ─────────────────────────────── 분류 (v2, CLAUDE.md 2장) ───────────────────────────────
def _hit(text: str, words) -> bool:
    t = squash(text)
    return any(squash(w) and squash(w) in t for w in words or [])


def region_group(sido: str | None, cfg: dict) -> str | None:
    """시도 → 권역 4개. 시도를 모르면 None."""
    for g, members in (cfg.get("regionGroups") or REGION_GROUPS).items():
        if sido in members:
            return g
    return None


def _org_type_of(name: str, cfg: dict, source: str = "") -> str:
    kw = cfg.get("orgTypeKeywords", {})
    n = squash(name)
    if n:
        univ = _hit(n, kw.get("대학병원급")) or _hit(n, cfg.get("universityHospitals"))
        if univ and not _hit(n, kw.get("대학병원급_제외")):
            return "대학병원급"
    if source in cfg.get("publicSources", []) or (n and _hit(n, kw.get("공공기관"))):
        return "공공기관"
    if not n:
        return ETC
    if _hit(n, kw.get("3차·종합병원급")) or _hit(n, cfg.get("generalHospitals")):
        return "3차·종합병원급"
    for t in ("요양·복지시설", "병원급", "의원급"):
        if _hit(n, kw.get(t)):
            return t
    return ETC


def classify_org(corp: str, title: str, cfg: dict, source: str = "") -> str:
    """기관명으로 7종 판정. 기관명으로 '기타'가 나오면 제목으로 한 번 더 본다."""
    t = _org_type_of(corp, cfg, source)
    if t == ETC and title:
        t2 = _org_type_of(title, cfg, source)
        if t2 != ETC:
            return t2
    return t


def hospital_sub(org_type: str, corp: str, title: str, cfg: dict) -> str | None:
    """병원급만: 요양병원 → 한방병원 → 회복기 재활 → 수술 전문(관절·척추) → 일반 병원."""
    if org_type != "병원급":
        return None
    kw = cfg.get("hospitalSubKeywords", {})
    order = cfg.get("hospitalSubOrder") or ["요양병원", "한방병원", "회복기 재활 전문병원", "수술 전문병원(관절·척추)", "일반 병원"]
    name = corp or title
    for sub in order:
        if _hit(name, kw.get(sub)):
            return sub
    return order[-1]


def classify_field(org_type: str, sub: str | None, corp: str, title: str, cfg: dict) -> str:
    """분야 4종: 신경계 / 노인·요양재활 / 근골격계(도수) / 일반·기타."""
    kw = cfg.get("fieldKeywords", {})
    text = f"{corp} {title}"
    if _hit(text, kw.get("신경계")) or sub == "회복기 재활 전문병원" or (org_type == "병원급" and _hit(corp, ["재활의학과"])):
        return "신경계"
    if _hit(text, kw.get("노인·요양재활")) or sub == "요양병원" or org_type == "요양·복지시설":
        return "노인·요양재활"
    if (_hit(text, kw.get("근골격계(도수)")) or sub in ("한방병원", "수술 전문병원(관절·척추)")
            or (org_type == "의원급" and _hit(corp, ["재활의학과"]))):
        return "근골격계(도수)"
    return "일반·기타"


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
_UNIT_WORDS = ("시급", "일급", "일당", "건당", "시간당", "회당", "방문당")


def _amount_manwon(t: str) -> float | None:
    """글자 속 첫 금액을 '만원' 단위로. 예) 280만 → 280, 3,600만원 → 3600, 3000000원 → 300, 0.4억 → 4000."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*(억|만원|만|천원|원)?", t)
    if not m:
        return None
    num, unit = float(m.group(1)), m.group(2) or ""
    if unit == "억":
        return num * 10_000
    if unit in ("만원", "만"):
        return num
    if unit == "천원":
        return num / 10
    if unit == "원" or num >= 100_000:
        return num / 10_000
    return num  # 단위 없는 280 → 280만원으로 봄


def pay_info(text: str | None) -> dict:
    """급여 글자 → payKind(annual/monthly/unit/none), payAnnual, payMonthly, payText (CLAUDE.md 2-5).
    1,000만원 이상 = 연봉, 100~999만원 = 월급(×12), 시급·일당·건당 또는 100만원 미만 = unit, 없으면 none."""
    raw = (text or "").strip()
    out = {"payKind": "none", "payAnnual": None, "payMonthly": None, "payText": raw or "급여 미기재"}
    t = squash(raw).replace(",", "")
    if not t:
        return out
    v = _amount_manwon(t)
    if any(w in t for w in _UNIT_WORDS):
        out["payKind"] = "unit"
        return out
    if v is None or v <= 0:
        return out
    if v >= 1000:
        out.update(payKind="annual", payAnnual=int(round(v * 10_000)))
    elif v >= 100:
        out.update(payKind="monthly", payMonthly=int(round(v * 10_000)), payAnnual=int(round(v * 10_000 * 12)))
    else:
        out["payKind"] = "unit"
    return out


def parse_pay(text: str | None) -> tuple[int | None, str]:
    """(v1 호환) 월급 원 단위 또는 None, 표시 글자."""
    p = pay_info(text)
    return p["payMonthly"], p["payText"]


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
             deadline: str = "", url: str = "", extra_text: str = "", extra_tags: list[str] | None = None,
             window: str = "current", sido: str | None = None, deadline_default: str = "상시",
             closed: bool = False) -> dict:
    """채용 공고형 한 건 (CLAUDE.md 3-1, v2 필드 포함). firstSeen 은 collect.py 가 채운다."""
    today = today_kst()
    p_sido, sigungu = parse_region(address, cfg)
    sido = sido or p_sido
    pay = pay_info(pay_text)
    dl = parse_date(deadline, today, default=deadline_default)
    full = " ".join([title, career_text, employ_type, pay_text, extra_text])
    career = classify_career(full, cfg)
    if not employ_type:
        employ_type = next((w for w in ("정규직", "계약직", "기간제", "파트타임", "시간제", "인턴") if w in full), "")
    tags = find_tags(full, cfg)
    for t in extra_tags or []:
        if t not in tags:
            tags.append(t)
    corp = (corp or "").strip()
    org = classify_org(corp, title, cfg, source)
    sub = hospital_sub(org, corp, title, cfg)
    is_date = bool(re.match(r"\d{4}-\d{2}-\d{2}$", dl))
    return {
        "id": rid,
        "source": source,
        "corp": corp,
        "title": clean_title(title)[:80],
        "sido": sido,
        "sigungu": sigungu,
        "regionGroup": region_group(sido, cfg),
        "orgType": org,
        "hospitalSub": sub,
        "field": classify_field(org, sub, corp, title, cfg),
        "career": career,
        "employType": employ_type,
        **pay,
        "tags": tags,
        "reg": parse_date(reg, today, default=today.isoformat()),
        "deadline": dl,
        "status": "마감" if closed or (is_date and dl < today.isoformat()) else "모집중",
        "window": window,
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


def data_go_kr_key() -> tuple[str, str]:
    """공공데이터포털 인증키와, 403 이 났을 때 붙일 쉬운 설명.

    Encoding 키(%2B 등이 섞인 값)를 넣었으면 Decoding 형태로 바꿔 쓴다(requests 가 다시 인코딩하므로).
    설명에는 키 값을 넣지 않는다 — meta.json 은 공개 파일.
    """
    import os
    from urllib.parse import unquote

    key = os.environ.get("DATA_GO_KR_KEY", "").strip()
    if "%" in key:
        key = unquote(key)
    if not key:
        return "", ""
    if not key.isascii() or " " in key:
        hint = " (등록된 값에 한글·띄어쓰기가 있음 — 영문·숫자로 된 인증키 값만 넣어야 함)"
    else:
        hint = " (키 형식은 정상 — 활용신청 승인·반영 대기 중이거나 다른 서비스의 키)"
    return key, hint

