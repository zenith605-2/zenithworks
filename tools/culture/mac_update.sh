#!/bin/bash
# 신세계 아카데미·이마트·롯데마트는 맥에서 갱신한다 (해외 IP 차단·Incapsula).
# launchd 로 매일 07:10 실행 (README 참고). 깃허브 워크플로(06:40, AK·현대) 뒤에 돈다. 30분쯤.
#
# 작업하는 폴더(~/Game_Project/zenithworks)에는 아직 푸시 안 한 커밋이 있을 수 있어서,
# 자동 갱신은 따로 떨어진 복사본(BOT)에서 돌고 거기서만 push 한다. (사용자: 푸시는 요청할 때만, 12/02)
set -e
REPO_URL=https://github.com/zenith605-2/zenithworks.git
BOT="$HOME/Game_Project/.culture-bot"
if [ ! -d "$BOT/.git" ]; then git clone -q "$REPO_URL" "$BOT"; fi
cd "$BOT"
git fetch -q origin && git reset -q --hard origin/master   # 복사본은 늘 원격과 같게 (손으로 고치지 않는 폴더)
# 롯데백화점(LT)은 12/02 상세 1500건 뒤 웹 방화벽이 이 IP 를 막아서 빼 둠. 풀린 걸 확인하고 다시 넣는다(DETAIL_MAX 기본 150).
# 깃허브 예약 실행(AK·HD)은 건너뛰는 날이 있어서(12/03 안 돌았음), 오늘 기록이 없으면 여기서 같이 받는다.
SITES=SS,EM,LM
for c in AK HD; do grep -q "\"run_at\": \"$(date +%F)" "tools/culture/runs/$c.json" || SITES="$SITES,$c"; done
SITES=$SITES python3 -W ignore tools/culture/crawl.py || echo "일부 수집 실패 — 실패한 지점은 직전 데이터 유지 (tools/culture/runs/*.json 확인)"
git add class tools/culture/state tools/culture/runs tools/culture/detail_cache.json
git diff --cached --quiet && exit 0
git commit -qm "신세계·이마트·롯데마트 강좌 갱신 $(date +%F) (mac)"
for i in 1 2 3; do
  git pull -q --rebase -X theirs origin master
  python3 -W ignore tools/culture/crawl.py --build
  git add class/index.html
  git diff --cached --quiet || git commit -qm "문화센터 목록 다시 만듦 (mac)"
  git push -q origin HEAD:master && exit 0
  sleep 20
done
exit 1
