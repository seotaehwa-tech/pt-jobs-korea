"""화면 확인용 가짜 공고 만들기 (실제 공고 아님).  python tests/make_sample_v2.py tests/out/site"""
import json
import random
import shutil
import sys
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from sources._common import make_job, today_kst  # noqa: E402

cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "tests/out/site")
random.seed(7)
T = today_kst()
ORGS = [("전남대학교병원", "광주 동구"), ("서울대학교병원", "서울 종로구"), ("경북대학교병원", "대구 중구"), ("충남대학교병원", "대전 중구"),
        ("국립재활원", "서울 강북구"), ("광주광역시 북구보건소", "광주 북구"), ("성남시의료원", "경기 성남시"), ("호남권역재활병원", "광주 광산구"),
        ("광주기독병원", "광주 남구"), ("OO종합병원", "부산 해운대구"), ("행복요양원", "전남 순천시"), ("푸른주간보호센터", "충북 청주시"),
        ("효사랑요양병원", "전남 목포시"), ("자생한방병원", "서울 강남구"), ("새날재활병원", "광주 서구"), ("바른세상관절병원", "경기 성남시"),
        ("우리들척추병원", "서울 강남구"), ("의료법인 OO병원", "경남 창원시"), ("미래정형외과의원", "광주 광산구"), ("튼튼재활의학과의원", "인천 남동구"),
        ("바른마취통증의학과의원", "세종 한솔동"), ("경희한의원", "제주 제주시"), ("바디밸런스 재활운동센터", "서울 마포구"), ("OO필라테스", "강원 춘천시")]
PAYS = ["월 280만원", "월 300만원", "연봉 3,600만원", "연봉 4,000만원", "시급 15,000원", "방문 건당 25,000원", "", "면접 후 결정", "월 250만원"]
rows = []
for i in range(80):
    corp, addr = random.choice(ORGS)
    src, win = random.choice([("고용24", "current"), ("고용24", "current"), ("잡알리오", "90d"), ("병원 채용 사이트", "90d")])
    reg = T - timedelta(days=random.randint(0, 80))
    dl = reg + timedelta(days=random.randint(5, 40))
    j = make_job(source=src, rid=f"sample-{i}", corp=corp, title=random.choice(["물리치료사 채용", "물리치료사 신입 모집", "도수치료 물리치료사", "재활치료실 물리치료사(경력)", "보건직(물리치료) 채용"]),
                 address=addr, cfg=cfg, pay_text=random.choice(PAYS), reg=reg.isoformat(), deadline=dl.isoformat(), url="https://example.com/",
                 window=win, employ_type=random.choice(["정규직", "계약직", ""]))
    j["firstSeen"] = (T - timedelta(days=random.randint(0, 3))).isoformat() + "T09:00:00+09:00"
    if win == "current" and j["status"] == "마감":
        continue
    rows.append(j)
real = ROOT / "data"
kwu = [r for r in json.loads((real / "jobs.json").read_text(encoding="utf-8")).get("rows", []) if r["source"] == "광주여대 취업공지"]
if kwu:
    rows[0]["alsoInKwu"] = True
out.mkdir(parents=True, exist_ok=True)
for f in ("index.html", "config.json", "manifest.webmanifest"):
    shutil.copy(ROOT / f, out / f)
shutil.copytree(ROOT / "assets", out / "assets", dirs_exist_ok=True)
(out / "data").mkdir(exist_ok=True)
(out / "data/jobs.json").write_text(json.dumps({"updated": T.isoformat(), "note": "화면 확인용 가짜 공고입니다", "rows": rows + kwu}, ensure_ascii=False), encoding="utf-8")
shutil.copy(real / "meta.json", out / "data/meta.json")
(out / "data/posts.json").write_text(json.dumps({"rows": [{"id": "s-p1", "source": "네이버 카페", "board": "물치사 모임", "title": "[광주 북구] 정형외과 물리치료사 구합니다", "sido": "광주", "date": T.isoformat(), "firstSeen": None, "url": "https://example.com/"}]}, ensure_ascii=False), encoding="utf-8")
print(len(rows), "sample +", len(kwu), "kwu →", out)
