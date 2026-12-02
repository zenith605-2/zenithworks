# 인수인계: 문화센터 유아 강좌 찾기 (`zenithworks.app/class/`)

작성: 2026-12-02, claude.ai 세션 → 맥의 Claude Code로 이어받기.
이 문서만 읽고 바로 이어서 작업할 수 있게 정리했다. 설정 방법 자체는 같은 폴더의 `README.md`.

## 한 줄 요약

AK플라자 분당·현대 판교·신세계 사우스시티·이마트 분당 문화센터의 유아 강좌를 모아,
아이 개월수로 걸러 보는 정적 페이지. PR #1로 master에 머지됨(커밋 92f43b3).
**남은 핵심 작업은 맥에서 신세계·이마트 갱신을 돌리는 것.**

## 지금 상태

| 항목 | 상태 |
|---|---|
| `class/index.html` 페이지 + 홈 카드·메뉴 링크 | ✅ master 머지 완료, 라이브 200·데이터 확인(12/02) |
| AK 분당, 현대 판교 | ✅ GitHub Actions `.github/workflows/culture.yml`, 매일 06:40 KST (`SITES=AK,HD`) |
| 신세계 사우스시티, 이마트 분당 | ✅ 맥 launchd `app.zenithworks.culture-ss` 매일 07:10. 클론 위치는 `~/Game_Project/zenithworks` (12/02 첫 실행 SS 172·EM 147) |
| 신세계·이마트 수집 코드의 실서버 실행 | ✅ 12/02 맥에서 오류 없이 통과. 남은 확인: 12/03 아침 커밋 로그에 culture-bot·(mac) 둘 다 있는지 |

## 첫 번째로 할 일 (순서대로)

1. 라이브 확인: https://zenithworks.app/class/ 가 열리고 강좌 카드가 나오는지
2. 맥 준비
   ```bash
   git clone https://github.com/zenith605-2/zenithworks ~/zenithworks
   pip3 install requests beautifulsoup4
   ```
3. 신세계·이마트 수동 1회 실행 후 결과 확인
   ```bash
   ~/zenithworks/tools/culture/mac_update.sh
   cat ~/zenithworks/tools/culture/last_run.json   # counts / errors 확인
   ```
   - 정상 기대치: SS 수십~100여 개, EM 수십~100여 개 (KEEP_MONTHS 24~60개월 기준)
   - errors 가 있으면 해당 함수(`ss()`, `em()`)를 고친다. 아래 '사이트별 메모' 참고
4. launchd 등록: `README.md`의 plist 그대로 (`app.zenithworks.culture-ss`, 매일 07:10)
5. 다음 날 아침 커밋 로그에 `culture-bot`(06:40, AK·현대)과 `(mac)`(07:10, 신세계·이마트) 둘 다 찍히는지 확인

## 구조

```
.github/workflows/culture.yml   매일 06:40 KST, SITES=AK,HD, 실패 시 빨간불(메일), 변경분 자동 커밋
tools/culture/crawl.py          수집기. SITES / PUBLIC / OUT_DIR 환경변수
tools/culture/template.html     페이지 템플릿. /*__DATA__*/null 자리에 JSON 주입
tools/culture/data.json         직전 데이터 (실패·스킵한 곳은 이걸 유지)
tools/culture/state.json        강좌별 신청가능 여부 이력 → "새로 열림" 표시(2일간)
tools/culture/last_run.json     마지막 실행 결과(개수·오류). 디버깅은 여기부터
tools/culture/mac_update.sh     맥용: git pull → SITES=SS,EM 수집 → commit/push
class/index.html                생성 결과(배포됨)
```

데이터 행 형식(사이트 공통):
`[강좌명, "26.12.03~27.02.11", 요일, "16:40~17:20", 회차, 수강료, 상태, 강사, id, 이미지경로, 소개, isNew]`

- 개월수는 저장하지 않고 페이지 JS(`ageRange`)가 강좌명에서 파싱한다. 파이썬 `age_range()`와 규칙이 같아야 한다.
  - `24-40개월`, `36개월이상`, `21~23년생`/`2020~22년생`(오늘 기준 개월로 환산), `만4-5세`, `4세 이상`, `전 연령`
  - "○세"는 만 나이로 간주

## 사이트별 메모 (조사 결과)

| 곳 | 엔드포인트 | 핵심 |
|---|---|---|
| AK 분당 | `POST https://culture.akplaza.com/course/getPeltList_New` | form: `store=03, listSize=3000, page=1, month_val=''` 등. 쿠키 불필요 JSON. 상세 `GET /course/detail?store=03&sSubject_cd={id}&expired=F` |
| 현대 판교 | `GET https://www.ehyundai.com/newCulture/CT/CT010100_L.do?page=N&stCd=480&keyword=025\|026&pageSize=36&orderGubn=status&detailSearch=0&promCrsKind=all` | 서버렌더 HTML 파싱(가장 깨지기 쉬움). 025=엄마랑 아가랑, 026=어린이 패밀리. 카드 `li`의 onclick `CT010100_V` 뒤 숫자 4개 = stCd, sqCd, crsSqNo, crsCd |
| 신세계 사우스시티 | `POST https://sacademy.shinsegae.com/sdotcom/web/HP0010P0/getLectList.do` | **모든 파라미터를 빈 값까지 다 보내야** JSON이 옴(일부만 보내면 `{}`). storeCode=16(구 경기점), lectGrType=006(Baby&Kids)/007(Family), schSmstCode=S1~S4(학기). 페이지당 10개 고정, curPage 반복. 강좌명에 "21~23년생" 식 출생연도 표기가 많음 |
| 이마트 분당 | AppSync GraphQL `https://wrihg4edszhmvagptse4t4eggi.appsync-api.ap-northeast-2.amazonaws.com/graphql` | 헤더 `X-Api-Key`. 키는 `asset-manifest.json` → `main.*.chunk.js`의 `da2-...` (실패 시 코드의 `EM_KEY_FALLBACK`). 쿼리 `getClassByFiltering`, filterData `mainStoreInfo.storeCode=["250"]`, `semester=["겨울"]`, `semesterYear=["2026"]`. 이미지 `https://d24y2yfxh2iebm.cloudfront.net/resized/thumbnail/{mainImage.key}`, 상세 `https://m.cultureclub.emart.com/class/{classId}`. 접수상태는 직접 계산(`em_status`) |

### 해외 IP 차단 (2026-12-02 Actions에서 직접 시험)
- 신세계: 접속 타임아웃
- 이마트: 웹사이트 403 + **GraphQL도 `WAFForbiddenException` 403**
- AK·현대: 정상
- → 그래서 신세계·이마트는 맥. 오라클 무료 서울 VM을 self-hosted runner로 쓰는 안도 있었지만 사용자가 맥으로 결정.

## 지켜야 할 결정 사항

- **공개 모드(PUBLIC=1, 기본)**: 강좌명·일정·가격·접수상태만 게시. 사진·소개글은 저장하지 않고 원문 상세 링크로 보낸다.
  크롤링 DB를 통째로 재게시하는 것의 법적 위험(DB제작자 권리·부정경쟁 (파)목, 야놀자-여기어때 민사 10억, 네이버-다윈프로퍼티 2025)을 줄이기 위한 선택. 바꾸려면 사용자와 상의.
- 페이지 하단 "공식 서비스 아님" 고지 유지.
- 수집 결과가 직전 대비 30% 미만이면 이상으로 보고 직전 데이터 유지 + 실패 처리 (`crawl.py` main). 실제로 이마트가 오류 없이 0개를 준 적이 있음.
- 아이혜택(ihyetaek.com, welfare-radar 저장소)에는 넣지 않는다. 그쪽 원칙이 "공식 API만, 크롤링 없음". 필요하면 아이혜택에서 `/class/`로 링크만.
- 요청은 하루 1~2회, 천천히. 과도한 호출 금지.

## 다음 후보 (사용자 확정 아님)

- 아이혜택 홈/메뉴에 "문화센터 강좌 찾기 →" 링크 카드
- 이마트 지점 확장: 성남 966, 수지 720, 광교 991 (`EM_STORES`). 맥 실행이라 부담 적음
- 전국 확장은 규모(5만~8만 강좌 추정)상 SQLite + 검색형 웹앱으로 구조 변경이 필요 — 그 전에 위 법적 검토
- 원래 사용자 니즈: 만 3세 딸 기준 주말 수업, "대기 → 신청가능" 전환 알림(현재는 페이지의 '새로 열림' 표시만)

## 주의

- `crawl.py`의 `dt.datetime.utcnow()` 경고는 무해(3.12 deprecation). 고쳐도 됨.
- 현대 상세 페이지는 다른 지점 후기까지 섞여 나옴(공개 모드에선 상세 수집 안 함).
- 학기 전환기(2월 말, 5월 말 등)에 신세계 S1~S4 / 이마트 semester 계산이 맞는지 확인 필요.
