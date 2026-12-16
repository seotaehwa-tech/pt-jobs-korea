"""전국 물리치료사 구인 공고 수집기 — 1시간마다 GitHub Actions가 실행 (.github/workflows/collect.yml).

내 컴퓨터에서 시험:
    python scripts/collect.py                       # 실제 data/ 에 저장
    python scripts/collect.py --out tests/out       # 시험용 폴더에 저장 (data/ 는 그대로)
    python scripts/collect.py --config tests/config_test.json --out tests/out

출처 모듈(scripts/sources/*.py)을 차례로 부르고, 정리·중복 제거 후
data/jobs.json, data/posts.json, data/history/YYYY-MM.json, data/meta.json 을 쓴다.
"""
from __future__ import annotations

import argparse
import os
import difflib
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote, quote_plus

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from datetime import datetime, timedelta  # noqa: E402

from sources import (  # noqa: E402
    alio, cleaneye, gj_public, hospital_boards, incruit, kwu_board, naver_cafe, saramin, work24,
)
from sources._common import (  # noqa: E402
    NotConfigured, has_pt_keyword, norm_corp, now_kst, only_excluded, org_bracket, region_from_org, region_group,
    squash,
)

# 부르는 순서 = 중복일 때 남기는 우선순위 (CLAUDE.md v2 4장)
MODULES = [("work24", work24), ("saramin", saramin), ("incruit", incruit), ("alio", alio), ("gj_public", gj_public), ("cleaneye", cleaneye),
           ("hospital_boards", hospital_boards), ("kwu_board", kwu_board), ("naver_cafe", naver_cafe)]
KWU = kwu_board.NAME
WINDOW_DAYS = 90
PRIORITY = {m.NAME: i for i, (_, m) in enumerate(MODULES)}


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ─────────────────────────────── 정리 ───────────────────────────────
def keep_job(r: dict, cfg: dict) -> bool:
    text = f"{r['title']} {r.get('orgType', '')}"
    if only_excluded(r["title"], cfg):
        return False
    return has_pt_keyword(text, cfg) or "확인 필요" in r.get("tags", [])


def dedupe_jobs(rows: list[dict]) -> tuple[list[dict], int]:
    rows = sorted(rows, key=lambda r: (PRIORITY.get(r["source"], 9), r.get("reg", "")))
    kept: list[dict] = []
    for r in rows:
        c, t = norm_corp(r["corp"]), squash(r["title"])
        same = next((k for k in kept if k["id"] == r["id"] or (
            k["source"] != r["source"] and c and norm_corp(k["corp"]) == c
            and difflib.SequenceMatcher(None, squash(k["title"]), t).ratio() >= 0.8)), None)
        if same:
            for f in ("sido", "sigungu", "url"):  # 우선 출처의 빈 칸만 채움
                if not same.get(f) and r.get(f):
                    same[f] = r[f]
            if same.get("payKind", "none") == "none" and r.get("payKind", "none") != "none":
                for f in ("payKind", "payAnnual", "payMonthly", "payText"):
                    same[f] = r.get(f)
            if r["source"] == KWU:
                same["alsoInKwu"] = True  # 학과 취업공지에도 올라온 공고
            continue
        kept.append(r)
    return kept, len(rows) - len(kept)


def _bracket(title: str) -> str:
    """비교용 [기관명] (공백·괄호 제거)."""
    return norm_corp(org_bracket(title))


def fill_region(jobs: list[dict], posts: list[dict], cfg: dict) -> int:
    """주소·제목으로 지역을 못 찾은 글은 config orgRegions(기관명→시도) 사전으로 채움. 그래도 모르면 null(화면: 지역 미상)."""
    n = 0
    for r in posts:
        if not r.get("sido"):
            r["sido"] = region_from_org(org_bracket(r["title"]), cfg)
            n += bool(r["sido"])
    for r in jobs:
        if not r.get("sido"):
            r["sido"] = region_from_org(r.get("corp"), cfg)
            n += bool(r["sido"])
        r["regionGroup"] = region_group(r.get("sido"), cfg)
    return n


_SECRET_PARAM = re.compile(r"((?:service_?key|api_?key|access[-_]?key|client_?secret|key|token)=)[^&\s)]+", re.I)


def redact(text: str) -> str:
    """오류 글 속 주소의 인증키 값을 *** 로 가림 (meta.json 은 누구나 볼 수 있는 공개 파일)."""
    for name in ("DATA_GO_KR_KEY", "WORK24_API_KEY", "SARAMIN_ACCESS_KEY", "NAVER_CLIENT_SECRET", "NAVER_CLIENT_ID"):
        v = os.environ.get(name, "").strip()
        if len(v) >= 4:
            text = text.replace(v, "***").replace(quote_plus(v), "***").replace(quote(v, safe=""), "***")
    return _SECRET_PARAM.sub(r"\1***", text)


def _parse_ts(text):
    try:
        return datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def same_post(a: dict, b: dict) -> bool:
    """같은 글인가? 같은 주소면 같음. 제목이 비슷해도
    - 같은 게시판 안의 글끼리는 합치지 않음 (게시판은 같은 글을 두 번 올리지 않음)
    - 맨 앞 [기관명]이 서로 다르면 합치지 않음 (예: 신촌 세브란스 ≠ 용인세브란스)"""
    if a["id"] == b["id"] or (a["url"] and a["url"] == b["url"]):
        return True
    if a["source"] == b["source"]:
        return False
    ba, bb = _bracket(a["title"]), _bracket(b["title"])
    if ba and bb and ba != bb:
        return False
    return difflib.SequenceMatcher(None, squash(a["title"]), squash(b["title"])).ratio() >= 0.9


def dedupe_posts(rows: list[dict]) -> tuple[list[dict], int]:
    """같은 글이 여러 곳(카페·학과 게시판)에 올라오면 우선순위가 높은 쪽 하나만."""
    rows = sorted(rows, key=lambda r: (PRIORITY.get(r["source"], 9), r.get("date", "")))
    kept: list[dict] = []
    for r in rows:
        if any(same_post(k, r) for k in kept):
            continue
        kept.append(r)
    return kept, len(rows) - len(kept)


def update_history(jobs: list[dict], posts: list[dict], data_dir: Path, now) -> None:
    path = data_dir / "history" / f"{now:%Y-%m}.json"
    hist = load_json(path, {"month": f"{now:%Y-%m}", "jobs": [], "posts": []})
    stamp = now.isoformat()
    for key, rows in (("jobs", jobs), ("posts", posts)):
        by_id = {r["id"]: r for r in hist.get(key, [])}
        for r in rows:
            rec = dict(r)
            rec["lastSeen"] = stamp
            by_id[r["id"]] = rec
        hist[key] = sorted(by_id.values(), key=lambda x: (x.get("firstSeen") or "", x["id"]))
    hist["updated"] = stamp
    save_json(path, hist)


# ─────────────────────────────── 실행 ───────────────────────────────
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="전국 물리치료사 구인 공고 수집")
    ap.add_argument("--config", default=str(ROOT / "config.json"))
    ap.add_argument("--out", help="결과를 data/ 대신 이 폴더에 저장 (시험용)")
    args = ap.parse_args(argv)

    cfg = load_json(Path(args.config), None)
    if not cfg:
        print("config.json 을 읽을 수 없습니다 (쉼표·따옴표 확인).", file=sys.stderr)
        return 1
    data_dir = Path(args.out) if args.out else ROOT / "data"
    if not data_dir.is_absolute():
        data_dir = ROOT / data_dir
    now = now_kst()
    today = now.date().isoformat()
    stamp = now.isoformat()

    prev_jobs = load_json(data_dir / "jobs.json", {}).get("rows", [])
    prev_posts = load_json(data_dir / "posts.json", {}).get("rows", [])
    seen_at = {r["id"]: r.get("firstSeen") for r in prev_jobs + prev_posts if r.get("firstSeen")}
    old_hist = load_json(data_dir / "history" / f"{now:%Y-%m}.json", {})
    for r in old_hist.get("jobs", []) + old_hist.get("posts", []):
        seen_at.setdefault(r["id"], r.get("firstSeen"))
    # 네이버 카페 검색 응답에는 작성일이 없어 date 를 '처음 수집한 날'로 둔다 → 다음 실행에서도 그 날짜 유지
    post_date = {r["id"]: r.get("date") for r in old_hist.get("posts", []) + prev_posts if r.get("date")}

    prev_meta = {m.get("key") or m.get("name"): m for m in load_json(data_dir / "meta.json", {}).get("sources", [])}
    statuses, jobs, posts, notes = [], [], [], []
    for key, mod in MODULES:
        sc = cfg.get("sources", {}).get(key, {})
        every = int(sc.get("everyHours", 1) or 1)
        pm = prev_meta.get(key) or prev_meta.get(mod.NAME) or {}
        last_ok = _parse_ts(pm.get("lastSuccessAt"))
        st = {"key": key, "name": mod.NAME, "ok": False, "status": "실패", "count": 0, "error": None,
              "checkedAt": stamp, "window": sc.get("window", "posts" if key == "naver_cafe" else "current"),
              "everyHours": every, "lastSuccessAt": pm.get("lastSuccessAt"),
              "nextRunAt": (now + timedelta(hours=every)).isoformat()}
        prev_j = [r for r in prev_jobs if r.get("source") == mod.NAME and not str(r["id"]).startswith("sample")]
        prev_p = [r for r in prev_posts if r.get("source") == mod.NAME and not str(r["id"]).startswith("sample")]
        if not sc.get("enabled", True):
            st.update(status="미설정", error="미설정: config 에서 꺼 둠 (enabled=false)", nextRunAt=None)
            statuses.append(st)
            continue
        if every > 1 and last_ok and now - last_ok < timedelta(hours=every) and (prev_j or prev_p):
            # 6시간 주기 출처: 아직 때가 아니면 직전 결과 유지
            jobs += prev_j
            posts += prev_p
            st.update(ok=True, status="성공", count=len(prev_j) + len(prev_p), checkedAt=pm.get("checkedAt", stamp),
                      nextRunAt=(last_ok + timedelta(hours=every)).isoformat(), error=None)
            statuses.append(st)
            continue
        try:
            got = mod.fetch(cfg) or {}
            j, p = got.get("jobs", []), got.get("posts", [])
            jobs += j
            posts += p
            st.update(ok=True, status="성공", count=len(j) + len(p), lastSuccessAt=stamp)
        except NotConfigured as e:
            st.update(status="미설정", error=str(e))
        except Exception as e:  # 한 출처가 실패해도 계속
            st["error"] = redact(f"{type(e).__name__}: {e}")[:300]
            # 일시적 실패로 공고가 사라지지 않게, 이 출처의 직전 결과를 그대로 유지
            jobs += prev_j
            posts += prev_p
            if prev_j or prev_p:
                st["error"] += f" (직전 결과 {len(prev_j) + len(prev_p)}건 유지)"
        statuses.append(st)
    if len(hospital_boards.FAILED) >= 3:
        notes.append(f"병원 채용 사이트 {len(hospital_boards.FAILED)}곳 실패 — 직접 확인 목록(hospitalsLinkOnly)으로 옮길지 검토: "
                     + " / ".join(hospital_boards.FAILED[:5]))

    # 정리
    before = len(jobs)
    jobs = [r for r in jobs if keep_job(r, cfg)]
    if before - len(jobs):
        notes.append(f"물리치료 관련이 아니어서 제외한 공고 {before - len(jobs)}건")
    posts = [r for r in posts if not only_excluded(r["title"], cfg)]
    filled = fill_region(jobs, posts, cfg)
    unknown = sum(1 for r in jobs + posts if not r.get("sido"))
    if unknown:
        notes.append(f"지역 미상 {unknown}건 (주소가 없고 config orgRegions 사전에도 없는 기관)")
    jobs, dj = dedupe_jobs(jobs)
    posts, dp = dedupe_posts(posts)
    if dj or dp:
        notes.append(f"중복 합침: 공고 {dj}건, 게시글 {dp}건")
    for r in jobs + posts:
        r["firstSeen"] = seen_at.get(r["id"]) or r.get("firstSeen") or stamp
    for r in posts:
        r["date"] = post_date.get(r["id"]) or r.get("date")
    for r in jobs:  # 마감 판정 다시 (직전 결과를 유지한 경우 포함)
        if re.match(r"\d{4}-\d{2}-\d{2}$", r.get("deadline") or "") and r["deadline"] < today:
            r["status"] = "마감"
        r.setdefault("window", "current")

    # jobs.json: current = 모집중만, 90d = 등록 90일 이내(마감 포함). 나머지는 history 에만
    since = (now.date() - timedelta(days=WINDOW_DAYS)).isoformat()
    shown = [r for r in jobs if (r["window"] == "90d" and r.get("reg", "") >= since)
             or (r["window"] != "90d" and r["status"] == "모집중")]
    if len(jobs) - len(shown):
        notes.append(f"마감·90일 지난 공고 {len(jobs) - len(shown)}건은 history 에만 보관")
    shown.sort(key=lambda r: (r.get("reg", ""), r["firstSeen"]), reverse=True)
    open_jobs = [r for r in shown if r["status"] == "모집중"]
    posts.sort(key=lambda r: (r.get("date", ""), r["firstSeen"]), reverse=True)

    any_ok = any(s["ok"] for s in statuses)
    if any_ok or jobs or posts:
        save_json(data_dir / "jobs.json", {"updated": stamp, "rows": shown})
        save_json(data_dir / "posts.json", {"updated": stamp, "rows": posts})
        update_history(jobs, posts, data_dir, now)  # 마감 공고도 history 에는 남김
    else:
        notes.append("성공한 출처가 없어 jobs.json·posts.json 을 바꾸지 않음")

    save_json(data_dir / "meta.json", {
        "lastRun": stamp,
        "sources": statuses,
        "totals": {"jobs": len(open_jobs), "posts": len(posts), "closed": len(shown) - len(open_jobs),
                   "kwu": sum(1 for r in shown if r["source"] == KWU)},
        "notes": notes,
    })

    print(f"[{now:%Y-%m-%d %H:%M}] 수집 결과")
    for s in statuses:
        print(f"  - {s['name']}: {s['status']} {s['count']}건" + (f"  ({s['error']})" if s["error"] else ""))
    print(f"  → 공고 {len(shown)}건(모집중 {len(open_jobs)}), 카페 글 {len(posts)}건  저장: {data_dir}")
    for n in notes:
        print(f"  · {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
