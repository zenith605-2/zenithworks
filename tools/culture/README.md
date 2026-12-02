# 문화센터 유아 강좌 찾기 (`/class/`)

`crawl.py`가 4개 문화센터의 유아 강좌를 모아 `template.html`에 넣어 `class/index.html`을 만든다.
`.github/workflows/culture.yml`이 매일 06:40 KST에 돌리고 변경분을 커밋한다 → GitHub Pages 반영.

- 공개 모드(기본): 강좌명·일정·가격·접수상태만 싣고 사진·소개글은 원문 링크로 보낸다.
- 개인용 로컬 실행(사진·소개 포함): `PUBLIC=0 OUT_DIR=/tmp/class python3 tools/culture/crawl.py`
- 한 곳이 실패하면 그곳은 직전 데이터를 유지하고 워크플로가 실패로 끝난다(깃허브 알림 메일).
- 이마트 API 키: 사이트 JS에서 자동 탐색. 실패하면 저장소 Secrets에 `EMART_API_KEY` 추가.
- 지점·범위 설정은 `crawl.py` 맨 위.

| 곳 | 방식 |
|---|---|
| AK 분당 | `POST culture.akplaza.com/course/getPeltList_New` (JSON) |
| 현대 판교 | `GET ehyundai.com/newCulture/CT/CT010100_L.do` (HTML) |
| 신세계 사우스시티 | `POST sacademy.shinsegae.com/sdotcom/web/HP0010P0/getLectList.do` (JSON) |
| 이마트 분당 | AppSync GraphQL `getClassByFiltering` |

모두 비공식 내부 API라 사이트 개편 시 깨질 수 있다.
