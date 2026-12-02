# 문화센터 유아 강좌 찾기 (`/class/`)

`crawl.py`가 4개 문화센터의 유아 강좌를 모아 `template.html`에 넣어 `class/index.html`을 만든다.
`.github/workflows/culture.yml`이 매일 06:40 KST에 돌리고 변경분을 커밋한다 → GitHub Pages 반영.

- 공개 모드(기본): 강좌명·일정·가격·접수상태만 싣고 사진·소개글은 원문 링크로 보낸다.
- 개인용 로컬 실행(사진·소개 포함): `PUBLIC=0 OUT_DIR=/tmp/class python3 tools/culture/crawl.py`
- 한 곳이 실패하면 그곳은 직전 데이터를 유지하고 워크플로가 실패로 끝난다(깃허브 알림 메일).
- 이마트 API 키: `asset-manifest.json` → `main.*.chunk.js`에서 자동 탐색. 실패하면 `EMART_API_KEY` 환경변수.
- 지점·범위 설정은 `crawl.py` 맨 위.

| 곳 | 방식 |
|---|---|
| AK 분당 | `POST culture.akplaza.com/course/getPeltList_New` (JSON) |
| 현대 판교 | `GET ehyundai.com/newCulture/CT/CT010100_L.do` (HTML) |
| 신세계 사우스시티 | `POST sacademy.shinsegae.com/sdotcom/web/HP0010P0/getLectList.do` (JSON) |
| 이마트 분당 | AppSync GraphQL `getClassByFiltering` |

모두 비공식 내부 API라 사이트 개편 시 깨질 수 있다.

## 신세계·이마트는 맥에서

GitHub Actions(해외 IP)에서 신세계 아카데미는 접속 타임아웃, 이마트 문화센터는 403으로 막힌다(2026-12-02 시험).
그래서 워크플로는 `SITES=AK,HD`만 돌고, 신세계·이마트는 맥에서 `mac_update.sh`로 갱신해 푸시한다.
페이지 상단에 신세계 데이터 날짜가 다르면 "(단, 신세계 12/01 기준)"처럼 표시된다.

```bash
git clone https://github.com/zenith605-2/zenithworks ~/zenithworks
pip3 install requests beautifulsoup4
~/zenithworks/tools/culture/mac_update.sh   # 한 번 테스트
```

`~/Library/LaunchAgents/app.zenithworks.culture-ss.plist`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>app.zenithworks.culture-ss</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>-lc</string><string>~/zenithworks/tools/culture/mac_update.sh</string></array>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>7</integer><key>Minute</key><integer>10</integer></dict>
  <key>StandardOutPath</key><string>/tmp/culture-ss.log</string>
  <key>StandardErrorPath</key><string>/tmp/culture-ss.log</string>
</dict></plist>
```

`launchctl load ~/Library/LaunchAgents/app.zenithworks.culture-ss.plist`
