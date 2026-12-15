# 단계별 요청 문장 (바이브코딩 도구에 그대로 붙여 넣기)

폴더를 Claude Code(또는 다른 AI 코딩 도구)에서 연 뒤, 아래 문장을 **순서대로 하나씩** 보내세요.
도구가 `CLAUDE.md`를 읽고 그 규칙대로 만듭니다.

---

## 0. 시작

```text
CLAUDE.md, docs/GUIDE.md, docs/SOURCES.md를 읽고 이 프로젝트에서 무엇을 만들지 5줄로 요약해줘. 아직 파일은 만들지 마.
```

## 1. 화면 만들기

```text
CLAUDE.md 5장 요구사항대로 index.html을 만들어줘. data/jobs.json, data/posts.json, data/meta.json, config.json의
예시 데이터로 동작해야 해. 다 만들면 내 컴퓨터에서 미리 보는 방법을 알려줘.
```

확인: 터미널에서 `python -m http.server 8000` → 브라우저 `http://localhost:8000`.
휴대폰 화면은 개발자도구(F12) → 휴대폰 모양 아이콘.

## 2. 수집 프로그램 뼈대 + 학과 게시판

```text
CLAUDE.md 4장대로 scripts/collect.py와 scripts/sources/ 아래 모듈 4개(work24, alio, naver_cafe, kwu_board)를 만들어줘.
지금은 kwu_board만 실제로 동작하게 하고, 나머지 3개는 키나 명세가 없으면 건너뛰고 meta.json에 '미설정'으로 기록해.
학과 게시판 주소는 이거야: (광주여대 물리치료학과 취업공지 게시판 목록 주소 붙여 넣기)
robots.txt도 먼저 확인해서 알려줘. 실행해서 data/posts.json에 몇 건이 들어오는지 보여줘.
```

## 3. 고용24 연결 (인증키·명세를 받은 뒤)

```text
고용24 채용정보 OPEN-API 명세를 붙여 넣을게. scripts/sources/work24.py를 이 명세대로 완성해줘.
전국, 키워드는 config.json searchKeywords, 인증키는 환경변수 WORK24_API_KEY.
(요청 주소, 파라미터 표, 응답 XML 예시 붙여 넣기)
```

시험 실행:

```text
WORK24_API_KEY를 임시로 설정해서 collect.py를 한 번 돌리는 명령을 알려주고, 시도별 건수를 요약해줘.
```

## 4. 공공기관 채용정보(잡알리오) 연결

```text
공공데이터포털 '공공기관 채용정보' API 명세를 붙여 넣을게. scripts/sources/alio.py를 완성해줘.
인증키는 DATA_GO_KR_KEY. 제목에 물리치료 단어가 없는 통합 공고(보건직 등)는 tags에 '확인 필요'를 넣어.
(명세 붙여 넣기)
```

## 5. 네이버 카페 구인 글 연결

```text
네이버 검색 API 카페글 검색으로 scripts/sources/naver_cafe.py를 완성해줘. 인증은 NAVER_CLIENT_ID, NAVER_CLIENT_SECRET.
검색어는 config.json sources.naver_cafe.queries, 최신순(sort=date). 제목에 jobWords 중 하나와 searchKeywords 중 하나가
모두 있을 때만 posts.json에 넣고, 제목의 <b> 태그는 지워줘. 본문·작성자는 저장하지 마.
(내가 받은 API 문서의 요청 주소·헤더 예시 붙여 넣기)
```

## 6. 운영 설명서

```text
코딩을 모르는 조교가 읽을 README.md를 만들어줘. 사이트 주소, 출처 상태 확인법(출처 상태 탭, Actions 탭),
키 만료·교체법(Secrets), 키워드 고치는 법(config.json), 오분류 신고 받는 법을 넣어줘.
```

## 7. GitHub에 올리고 배포

```text
이 폴더를 GitHub 저장소 pt-jobs-korea(Public)에 올리고, GitHub Pages로 공개하는 방법을 단계별로 알려줘.
git이 어렵다면 GitHub 웹 화면에서 끌어다 올리는 방법으로.
```

## 8. 운영 중 개선

```text
data/jobs.json에서 아래 공고가 잘못 분류됐어. 다시 틀리지 않게 config.json 키워드나 수집 코드를 고쳐줘.
(잘못된 공고 붙여 넣기)
```

```text
data/history에 2개월치가 쌓였어. '월별 추이' 탭을 추가해서 시도별 월별 공고 수와 월급 중앙값을 보여줘.
```

```text
매주 월요일 오전 '이번 주 신규 공고 TOP 20(광주·전남 / 전국)' 페이지 weekly.html을 자동으로 만들어줘.
```
