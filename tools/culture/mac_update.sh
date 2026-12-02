#!/bin/bash
# 신세계 아카데미·이마트·롯데백화점·롯데마트는 맥에서 갱신한다 (해외 IP 차단·Incapsula).
# launchd 로 매일 07:10 실행 (README 참고). 깃허브 워크플로(06:40, AK·현대) 뒤에 돈다. 전부 도는 데 40분쯤.
set -e
cd "$(dirname "$0")/../.."
git pull -q --rebase
SITES=SS,EM,LT,LM python3 -W ignore tools/culture/crawl.py || echo "일부 수집 실패 — 실패한 지점은 직전 데이터 유지 (tools/culture/runs/*.json 확인)"
git add class tools/culture/state tools/culture/runs tools/culture/detail_cache.json
git diff --cached --quiet && exit 0
git commit -qm "신세계·이마트·롯데 강좌 갱신 $(date +%F) (mac)"
for i in 1 2 3; do
  git pull -q --rebase -X theirs
  python3 -W ignore tools/culture/crawl.py --build
  git add class/index.html
  git diff --cached --quiet || git commit -qm "문화센터 목록 다시 만듦 (mac)"
  git push -q && exit 0
  sleep 20
done
exit 1
