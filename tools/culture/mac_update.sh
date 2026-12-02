#!/bin/bash
# 신세계 아카데미·이마트 문화센터는 해외(GitHub Actions) IP 접속을 막아서 맥에서 갱신한다.
# launchd로 매일 07:10에 실행 (README 참고). 깃허브 워크플로(06:40) 뒤에 돈다.
set -e
cd "$(dirname "$0")/../.."
git pull -q --rebase
SITES=SS,EM PUBLIC=1 python3 tools/culture/crawl.py || echo "일부 수집 실패 — 직전 데이터 유지 (last_run.json 확인)"
git add class/index.html tools/culture/data.json tools/culture/state.json tools/culture/last_run.json
git diff --cached --quiet && exit 0
git commit -qm "신세계·이마트 강좌 갱신 $(date +%F) (mac)"
git pull -q --rebase && git push -q
