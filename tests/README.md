# 시험 자료

학과 게시판 수집기를 가짜 게시판(HTML·RSS)으로 시험합니다. 실제 `data/`는 바뀌지 않습니다.

```bash
cd tests/fixtures/site && python -m http.server 8799 --bind 127.0.0.1 &
cd ../../..
python scripts/collect.py --config tests/config_test.json --out tests/out       # 목록 HTML
python scripts/collect.py --config tests/config_test_rss.json --out tests/out   # RSS
```

기대 결과: HTML 5건 중 4건(언어치료사만 모집 1건 제외), RSS 2건.
