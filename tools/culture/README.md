# 우리 동네 문화센터 강좌 찾기 (`/class/`)

6개 브랜드(AK플라자·현대백화점·신세계·이마트·롯데백화점·롯데마트) 전 지점 강좌를 모아,
아이 개월수·동네(시·도 › 시·군·구, 또는 내 위치에서 가까운 순)·분야·요일로 찾는 정적 페이지.
홈플러스는 2026-10-27 문화센터 운영을 종료해서 없다.

## 파일

```
tools/culture/crawl.py          수집기. SITES=AK,HD 처럼 체인 고름, STORES=LT-0002 로 지점 하나만(시험용), --build 는 페이지만 다시
tools/culture/stores.json       지점 목록 (id·체인·코드·이름·시도·시군구·좌표). 매일 수집과 무관, 지점이 바뀔 때만 고친다
tools/culture/geocode_stores.py stores.json 의 좌표·시군구 채우기 (OpenStreetMap, 1초 1건; KAKAO_REST_KEY 있으면 카카오)
tools/culture/template.html     페이지. /*__DATA__*/null 자리에 지점 목록·분야·갱신 시각이 들어간다
tools/culture/state/{체인}.json  강좌별 [신청가능, 새로 열림 끝날] → '새로 열림' 2일 표시
tools/culture/runs/{체인}.json   마지막 실행 (run_at, ok_at, 지점별 개수, 오류). 디버깅은 여기부터
tools/culture/detail_cache.json 롯데백화점 상세(기간·자녀연령·분반 일정) 캐시. 새 강좌만 하루 DETAIL_MAX(1500)개씩 채운다
class/index.html                생성된 페이지
class/data/{지점id}.json         지점별 강좌. 페이지가 고른 지점 것만 불러온다
```

강좌 한 줄: `[강좌명, "26.12.03~27.02.11", 요일, "16:40~17:20", 회차, 수강료, 상태, 강사, id, 분야, 대상(k아이/f가족/a어른), 새로열림]`
- 롯데백화점은 상세를 아직 못 받은 강좌의 기간이 `""` (페이지에 "기간은 상세에서").
- 롯데마트 종료일은 목록에 없어서 개강일 + 회차·요일로 계산한 값.
- 개월수는 강좌명에서 파싱 (페이지 JS `ageRange` = 파이썬 `age_range`, 둘 다 고쳐야 함).
- 분야는 `CATS` 키워드(제목 먼저, 다음에 사이트 분류명). 아이 수업이 아무 데도 안 걸리면 '놀이·체험'.

## 어디서 도나

| 체인 | 지점 | 어디서 | 방식 |
|---|---|---|---|
| AK플라자 | 4 | GitHub Actions 06:40 | `change_main_store` 로 세션 지점 바꾼 뒤 `getPeltList_New` (store 파라미터는 무시됨) |
| 현대백화점 | 15 | GitHub Actions 06:40 | `CT010100_L.do?keyword=&pageSize=1000` HTML. 드롭다운에 없는 5곳(210·240·400·430·460)도 포함 |
| 신세계 | 12 | 맥 07:10 | `getLectList.do` 10건 고정, lectGrType 별(006 아이·007 가족) |
| 이마트 | 79 | 맥 07:10 | AppSync GraphQL, 지점당 size 1000 (트레이더스·스타필드 포함) |
| 롯데백화점 | 31 | 맥 07:10 | `/` → `/index.do` 로 Incapsula 쿠키 받고 `search/list.ajax` (대상 01·02·03 별) |
| 롯데마트 | 60 | 맥 07:10 | `courseinfo/searchList.do` 20건 고정 페이지 |

맥 쪽은 요청이 3천 번쯤이라 40분가량 걸린다. 모두 비공식 내부 API라 사이트 개편 시 깨질 수 있다.
지점 하나가 실패하거나 직전보다 30% 미만으로 줄면 그 지점은 직전 데이터를 유지하고 실패로 끝난다.

## 맥 설정

```bash
pip3 install requests beautifulsoup4
~/Game_Project/zenithworks/tools/culture/mac_update.sh   # 한 번 테스트
```

`~/Library/LaunchAgents/app.zenithworks.culture-ss.plist` (등록됨, 매일 07:10, 로그 /tmp/culture-ss.log)

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>app.zenithworks.culture-ss</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>-lc</string><string>/Users/zenith/Game_Project/zenithworks/tools/culture/mac_update.sh</string></array>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>7</integer><key>Minute</key><integer>10</integer></dict>
  <key>StandardOutPath</key><string>/tmp/culture-ss.log</string>
  <key>StandardErrorPath</key><string>/tmp/culture-ss.log</string>
</dict></plist>
```

맥 자동 갱신은 작업 폴더가 아니라 복사본 `~/Game_Project/.culture-bot` 에서 돌고 거기서만 push 한다 (작업 폴더의 안 올린 커밋이 섞여 올라가지 않게).
액션과 맥은 서로 다른 파일만 쓰고, 겹치는 `class/index.html` 은 푸시 직전에 `git pull --rebase -X theirs` 후 `crawl.py --build` 로 다시 만든다.
