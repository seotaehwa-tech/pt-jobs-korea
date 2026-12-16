# v2 단계별 요청 문장 (바이브코딩 도구에 순서대로 붙여 넣기)

준비: 이 업데이트 패키지의 파일을 기존 `pt-jobs-korea` 폴더에 넣습니다(UPDATE_README.md 참고).
한 단계가 끝날 때마다 결과를 확인하고 다음으로 넘어가세요.

---

## 0. 시작 — 바뀌는 점 확인

```text
CLAUDE.md(v2), config.v2-additions.json, docs/SOURCES.md를 읽고, 지금 저장소(v1)와 비교해서 바뀌는 점을 표로 정리해줘.
참고 대시보드 https://specialkjy-del.github.io/evidence-hub/pt-job-dashboard/ 는 화면 구성과 분류 기준만 참고하고 코드는 복사하지 마.
아직 파일은 고치지 마.
```

## 1. 분류 기능(권역·기관 유형·병원 세부·분야·급여)

```text
CLAUDE.md 2장대로 scripts/sources/_common.py에 regionGroup, orgType(7종), hospitalSub, field, payKind/payAnnual 판정 함수를 추가해줘.
config.v2-additions.json의 키를 config.json에 합치되, 기존 orgRegions·kwu_board 주소·linkOnly는 그대로 둬.
tests/test_classify.py에 기관명 예시 30개 이상(전남대학교병원, 광주보훈병원, 호남권역재활병원, ○○요양병원, ○○한방병원, ○○재활병원,
○○관절병원, ○○정형외과의원, ○○주간보호센터, 삼성라이온즈 등)으로 테스트를 만들고 실행 결과를 보여줘.
```

## 2. 광주여대 취업공지를 공고 목록으로 옮기기

```text
kwu_board 결과를 posts.json이 아니라 jobs.json에 넣어줘(source='광주여대 취업공지', window='90d').
제목 맨 앞 [기관명]을 corp로, orgRegions로 지역을 채우고, 1장 분류 함수로 orgType·field도 채워.
collect.py를 실행해서 학과 공지 20건이 jobs.json에 어떤 유형·지역으로 들어갔는지 표로 보여줘.
```

## 3. 화면을 참고 대시보드 구조로 다시 만들기

```text
CLAUDE.md 5장 순서(0~11번 섹션)대로 index.html을 새로 만들어줘. 기존 최근 갱신 표시, 10분 자동 갱신, 출처 상태는 유지.
기관 유형×권역 히트맵, 병원 세부×권역 표, 분야별 막대, 대학병원 90일 목록, 종합병원·공공기관 90일 목록,
광주여대 취업공지 섹션, 전체 공고 목록(필터·급여 정렬), 카페 글, 직접 확인 병원, 출처 상태, 분류 기준 순서야.
표의 칸을 누르면 전체 공고 목록이 그 조건으로 걸러지고 그 위치로 내려가게 해줘. 휴대폰 화면에서 표는 가로 스크롤.
다 되면 로컬에서 확인하는 방법을 알려줘.
```

## 4. 병원 채용 사이트 추가

```text
config.json hospitalBoards에 있는 병원들의 공식 채용 게시판 목록 주소를 찾아서, 병원별로 표로 보여줘
(병원명 / 찾은 주소 / robots.txt 허용 여부 / 로그인 필요 여부 / 화면이 JavaScript로만 그려지는지).
내가 확인하면 그 주소만 listUrl에 넣고, scripts/sources/hospital_boards.py를 CLAUDE.md 4장 규칙대로 만들어줘.
수집이 안 되는 병원은 hospitalsLinkOnly로 옮겨줘.
```

병원을 더 넣고 싶을 때:

```text
hospitalBoards에 ○○병원(지역: ○○)을 추가해줘. 같은 방식으로 주소와 수집 가능 여부를 먼저 확인해줘.
```

## 5. 공공기관 출처 연결

잡알리오(공공기관 채용정보):

```text
공공데이터포털 '공공기관 채용정보' API 명세를 붙여 넣을게. scripts/sources/alio.py를 완성해줘. 인증키는 DATA_GO_KR_KEY,
window=90d, 6시간마다. 제목에 물리치료 단어가 없는 통합 공고(보건직 등)는 tags에 '확인 필요'.
(명세 붙여 넣기)
```

지역 공공일자리(전남광주통합특별시):

```text
공공데이터포털 '전남광주통합특별시_지역 공공일자리 정보'(식별자 15143368) 명세를 붙여 넣을게.
scripts/sources/gj_public.py를 만들고 물리치료 관련 공고만 jobs.json에 넣어줘. 인증키 DATA_GO_KR_KEY, 6시간마다.
(명세 붙여 넣기)
```

클린아이(지방공공기관):

```text
클린아이 잡플러스(지방공공기관 채용)에 공식 OPEN-API가 있는지 공공데이터포털에서 찾아서 알려줘.
있으면 명세 주소를 알려주고, 없으면 linkOnly에 바로가기만 넣어줘. 화면 긁어오기 방식은 쓰지 마.
```

## 6. 자동 실행 정리

```text
.github/workflows/collect.yml에서 Node.js 20 경고가 나와. actions/checkout과 actions/setup-python을 Node 24를 지원하는 최신 버전으로 올려줘.
그리고 collect.py가 출처별 everyHours를 지켜서 6시간 출처는 6시간마다만 실제로 요청하게 해줘(meta.json에 다음 실행 시각 기록).
```

## 7. 마무리 확인

```text
키가 없는 상태에서 collect.py를 실행해서, 출처별 결과와 jobs.json의 기관 유형×권역 집계를 표로 보여줘.
그다음 README.md와 docs/GUIDE.md, docs/SOURCES.md를 v2 내용으로 고치고, 바뀐 파일을 커밋·푸시해줘.
```

## 8. 운영 중

```text
data/jobs.json에서 아래 공고가 잘못 분류됐어. 다시 틀리지 않게 config.json 키워드나 분류 함수를 고치고 테스트에도 추가해줘.
(잘못된 공고 붙여 넣기)
```
