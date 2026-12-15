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
import difflib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from sources import alio, kwu_board, naver_cafe, work24  # noqa: E402
from sources._common import (  # noqa: E402
    NotConfigured, has_pt_keyword, norm_corp, now_kst, only_excluded, org_bracket, region_from_org, squash,
)

# 부르는 순서 = 중복일 때 남기는 우선순위 (CLAUDE.md 4장)
MODULES = [("work24", work24), ("alio", alio), ("naver_cafe", naver_cafe), ("kwu_board", kwu_board)]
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
            norm_corp(k["corp"]) == c and difflib.SequenceMatcher(None, squash(k["title"]), t).ratio() >= 0.8)), None)
        if same:
            for f in ("sigungu", "orgType", "url"):  # 우선 출처의 빈 칸만 채움
                if not same.get(f) and r.get(f):
                    same[f] = r[f]
            if same.get("payMonthly") is None and r.get("payMonthly"):
                same["payMonthly"], same["payText"] = r["payMonthly"], r["payText"]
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
    return n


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

    statuses, jobs, posts, notes = [], [], [], []
    for key, mod in MODULES:
        st = {"name": mod.NAME, "ok": False, "status": "실패", "count": 0, "error": None, "checkedAt": stamp}
        if not cfg.get("sources", {}).get(key, {}).get("enabled", True):
            st.update(status="미설정", error="미설정: config 에서 꺼 둠")
            statuses.append(st)
            continue
        try:
            got = mod.fetch(cfg) or {}
            j, p = got.get("jobs", []), got.get("posts", [])
            jobs += j
            posts += p
            st.update(ok=True, status="성공", count=len(j) + len(p))
        except NotConfigured as e:
            st.update(status="미설정", error=str(e))
        except Exception as e:  # 한 출처가 실패해도 계속
            st["error"] = f"{type(e).__name__}: {e}"[:300]
            # 일시적 실패로 공고가 사라지지 않게, 이 출처의 직전 결과를 그대로 유지
            keep_j = [r for r in prev_jobs if r.get("source") == mod.NAME and not str(r["id"]).startswith("sample")]
            keep_p = [r for r in prev_posts if r.get("source") == mod.NAME and not str(r["id"]).startswith("sample")]
            jobs += keep_j
            posts += keep_p
            if keep_j or keep_p:
                st["error"] += f" (직전 결과 {len(keep_j) + len(keep_p)}건 유지)"
        statuses.append(st)

    # 정리
    before = len(jobs)
    jobs = [r for r in jobs if keep_job(r, cfg)]
    if before - len(jobs):
        notes.append(f"물리치료 관련이 아니어서 제외한 공고 {before - len(jobs)}건")
    posts = [r for r in posts if not only_excluded(r["title"], cfg)]
    filled = fill_region(jobs, posts, cfg)
    unknown = sum(1 for r in posts if not r.get("sido"))
    if filled or unknown:
        notes.append(f"기관명 사전으로 지역 추정 {filled}건, 지역 미상 게시글 {unknown}건")
    jobs, dj = dedupe_jobs(jobs)
    posts, dp = dedupe_posts(posts)
    if dj or dp:
        notes.append(f"중복 합침: 공고 {dj}건, 게시글 {dp}건")
    for r in jobs + posts:
        r["firstSeen"] = seen_at.get(r["id"]) or r.get("firstSeen") or stamp
    for r in jobs:  # 마감 판정 다시 (직전 결과를 유지한 경우 포함)
        if r["deadline"] != "상시" and r["deadline"] < today:
            r["status"] = "마감"

    open_jobs = sorted([r for r in jobs if r["status"] == "모집중"],
                       key=lambda r: (r["firstSeen"], r.get("reg", "")), reverse=True)
    posts.sort(key=lambda r: (r.get("date", ""), r["firstSeen"]), reverse=True)

    any_ok = any(s["ok"] for s in statuses)
    if any_ok or jobs or posts:
        save_json(data_dir / "jobs.json", {"updated": stamp, "rows": open_jobs})
        save_json(data_dir / "posts.json", {"updated": stamp, "rows": posts})
        update_history(jobs, posts, data_dir, now)  # 마감 공고도 history 에는 남김
    else:
        notes.append("성공한 출처가 없어 jobs.json·posts.json 을 바꾸지 않음")

    save_json(data_dir / "meta.json", {
        "lastRun": stamp,
        "sources": statuses,
        "totals": {"jobs": len(open_jobs), "posts": len(posts), "closed": len(jobs) - len(open_jobs)},
        "notes": notes,
    })

    print(f"[{now:%Y-%m-%d %H:%M}] 수집 결과")
    for s in statuses:
        print(f"  - {s['name']}: {s['status']} {s['count']}건" + (f"  ({s['error']})" if s["error"] else ""))
    print(f"  → 모집중 공고 {len(open_jobs)}건, 게시글 {len(posts)}건  저장: {data_dir}")
    for n in notes:
        print(f"  · {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
