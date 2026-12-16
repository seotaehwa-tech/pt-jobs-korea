# 전국 물리치료사 구인 현황 앱 제작·배포 가이드 (사람용)

> **v2 안내 (2026-12-16 적용)**: 화면이 기관 유형 × 권역 대시보드 구조로 바뀌었습니다. v2 진행 순서는 `UPDATE_README.md`와 `docs/PROMPTS_v2.md`를 보세요.
> 이 문서의 0~6단계(키 신청 → 배포)는 그대로 유효합니다.

광주·전남을 포함한 전국 물리치료사 구인 공고를 **자동 수집만으로** 1시간마다 갱신하는 사이트를 만드는 순서입니다.
요청 문장은 `docs/PROMPTS.md`, 출처별 가능 여부는 `docs/SOURCES.md`에 있습니다.

## 전체 흐름

1. 자동 출처: 고용24 API · 공공기관 채용정보 API · 네이버 카페글 검색 API · 광주여대 물리치료학과 취업공지
2. GitHub Actions가 1시간마다 `scripts/collect.py` 실행 → 물리치료사 글만 골라 정리·중복 제거
3. `data/jobs.json`(채용 공고), `data/posts.json`(카페·게시판 글), `data/history/`(월별 기록), `data/meta.json`(출처 상태) 저장
4. GitHub Pages가 자동으로 새 데이터를 보여 줌. 열어 둔 화면은 10분마다 다시 읽음
5. 로그인이 필요한 협회 취업센터·회원 전용 카페는 「출처 상태」 탭에 바로가기 링크로만 표시

## 0단계. 키 신청 (1주, 병행)

- [ ] 고용24 OPEN-API 인증키 → GitHub Secret `WORK24_API_KEY`
- [ ] 공공데이터포털 '공공기관 채용정보' 활용신청 → `DATA_GO_KR_KEY`
- [ ] 네이버 클라우드 플랫폼 NAVER API HUB 애플리케이션 등록(검색 API) → `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET`
- [ ] 학과 홈페이지 취업공지 게시판 목록 주소 확인 (RSS가 있으면 RSS 주소도)
- [ ] (선택) 대한물리치료사협회에 취업센터 공고의 공개 피드·데이터 제공 가능 여부 문의
- [ ] 각 API의 명세 페이지(요청 주소·파라미터·응답 예시)를 저장해 두기 → 연결할 때 그대로 붙여 넣음

키는 발급되는 순서대로 하나씩 연결하면 됩니다. 키가 없는 출처는 자동으로 건너뜁니다.

## 1단계. 폴더 열기

압축을 푼 폴더를 바이브코딩 도구에서 열고 PROMPTS.md 「0. 시작」부터 보냅니다.

## 2단계. 만들기 (1~3시간)

PROMPTS.md 1 → 2 → 6 순서로 먼저 진행합니다. 키가 나오는 대로 3·4·5를 진행합니다.
각 단계 뒤 `python -m http.server 8000`으로 화면을 확인합니다.

## 3단계. GitHub에 올리고 자동 수집 켜기 (30분)

1. github.com → **+** → **New repository** → 이름 `pt-jobs-korea`, **Public** → Create
2. 파일 올리기(PROMPTS.md 7 참고). `.github` 폴더가 빠지지 않았는지 확인
3. **Settings → Secrets and variables → Actions → New repository secret**: 받은 키를 이름 그대로 등록
4. **Settings → Actions → General → Workflow permissions → Read and write permissions** → Save
5. **Actions** 탭 → 「1시간마다 구인 공고 모으기」 → **Run workflow** → `data/meta.json`에서 출처별 결과 확인

## 4단계. 공개 (10분)

**기본: GitHub Pages** (1시간마다 데이터가 바뀌어도 추가 비용·한도 걱정이 적음)
1. **Settings → Pages → Source: Deploy from a branch → main / (root)** → Save
2. 1~2분 뒤 `https://<아이디>.github.io/pt-jobs-korea/` 주소로 열림

**선택: Netlify** (통합돌봄 앱과 같은 방식)
- Import from GitHub → Build command 비움, Publish directory `/`.
- 데이터가 1시간마다 바뀌면 배포도 하루 최대 24번 일어나므로, 무료 한도 경고가 오면 GitHub Pages로 바꿉니다.

## 5단계. 시범 운영 (1주)

- 「출처 상태」 탭에서 각 출처가 초록색(성공)인지 확인
- 시도별 건수가 이상하게 적거나 많으면 PROMPTS.md 8로 수정 요청
- 카페 글 중 구인이 아닌 글이 섞이면 config.json `jobWords`를 조정

## 6단계. 공개·연결

- 학과 공지·단체방에 주소와 QR 공유
- 학과 포털(국시·취업·학점관리) 메뉴에 연결
- 1~2개월 뒤 월별 추이·주간 요약 추가

## 운영 점검표 (사람이 공고를 입력하는 일은 없음)

| 주기 | 할 일 |
|---|---|
| 주 1회 | 「출처 상태」 탭에 빨간색(실패)이 없는지 확인 |
| 월 1회 | 오분류 5건 표본 점검 → config.json 키워드 보완 |
| 연 1회 | API 키 만료일 확인 후 Secrets 교체 |
| 학과 홈페이지 개편 시 | 취업공지 주소가 바뀌었는지 확인 → config.json 수정 |

## 원칙

- 원문 본문을 복사하지 않고 요약 항목 + 원문 링크만 보여 줍니다.
- 로그인이 필요한 곳은 자동 수집하지 않고 링크만 겁니다.
- 기존 전국 대시보드(specialkjy-del/evidence-hub)는 라이선스가 없어 코드를 복사하지 않고 화면 아이디어만 참고했습니다.
