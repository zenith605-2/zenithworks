# 인수인계: 우리 동네 문화센터 강좌 찾기 (`zenithworks.app/class/`)

마지막 갱신: 2026-12-02 (맥 Claude Code). 설정·파일 설명은 같은 폴더 `README.md`.

## 한 줄 요약

6개 브랜드(AK·현대·신세계·이마트·롯데백화점·롯데마트) 201개 지점의 전 강좌를 모아,
아이 엄마가 폰으로 "우리 아이 ○개월 · 우리 동네"로 찾는 정적 페이지. 홈플러스는 10/27 문화센터 운영 종료라 없음.

## 지금 상태 (12/02)

| 항목 | 상태 |
|---|---|
| 페이지 | 아래 탭 3개(지점 찾기·찜한 강좌·마이 페이지). 지점 찾기: 아이/엄마 탭, 개월수, [지점 고르기](🗺️ 내 근처 + 시·도 › 시·군·구, 직접 눌러야 선택), 고른 지점 칩, 요일 월~일·시간 6칸, 카드마다 ♡ 찜·비교(최대 4개 표). 분야 칩은 SHOW_CATS=false 로 숨김. 찜: 등록했어요·글로 복사. 마이: 로그인(준비 중)·내 캘린더·등록한/지난 강좌·설정(아이 생년월). 저장은 전부 localStorage |
| AK 4 · 현대 15 | GitHub Actions 매일 06:40 |
| 신세계 12 · 이마트 79 · 롯데마트 60 | 맥 launchd `app.zenithworks.culture-ss` 매일 07:10 (`mac_update.sh`, 30분쯤) |
| 롯데백화점 31 | ⚠️ **12/02 상세 1500건 받은 뒤 웹 방화벽이 맥 IP 를 통째로 막음** (사이트 메인도 차단 화면). mac_update.sh 에서 뺐음, 데이터는 12/02 것 유지. 풀렸는지 브라우저로 확인한 뒤 DETAIL_MAX 기본 150 으로 다시 넣기 |
| 롯데백화점 기간 | 상세 페이지에만 있어 `detail_cache.json` 에 하루 1500개씩 채움(아이 수업 먼저). 다 차기 전엔 "기간은 상세에서" |
| 지점 좌표 | `stores.json` 에 고정 (OpenStreetMap). 몇 곳은 도로명 주소를 손으로 넣음 |

## 다음에 확인할 것

1. 12/03 아침 커밋 로그에 `(AK·현대)` 06:40 과 `(mac)` 07:10~08:00 둘 다 있는지, `tools/culture/runs/*.json` 의 errors 가 비었는지
2. 롯데백화점 Incapsula 가 매일 상세 1500건에 막히는지 (`runs/LT.json`). 막히면 `DETAIL_MAX` 를 줄인다
3. 학기 전환기(2월 말) — 이마트 `em_seasons`, 롯데마트 학기, 신세계 S1~S4

## "N명이 찜했어요" (12/02 코드만, 설정 대기)

- 로그인 없이 기기별 임의 번호(localStorage cc-dev)로 `culture_wish_set` / 합계는 `culture_wish_counts` (wish_count_setup.sql, 표 직접 접근 불가·기기당 300개)
- `auth.json`: `anon` 을 채우면 켜짐 (`wish_count: true`). 카카오 로그인은 `login: false` 로 따로 꺼 둠
- 남은 설정: Supabase SQL Editor 에서 wish_count_setup.sql 실행, anon 공개 키를 auth.json 에 넣고 build·푸시
- 리뷰·커뮤니티는 보류 (사용자 12/02: 악의적 글 걱정, 커뮤니티는 사람 모인 뒤)

## 카카오 로그인 (12/02 코드만, 설정 대기 — 사용자 "나중에 다시 물어봐줘", 다음 작업 때 먼저 묻기)

- 찜(관심)과 등록한 강좌(실제 결제)는 별개. 등록은 마이 페이지 "＋ 결제한 강좌 추가"(고른 지점 강좌 검색)로만, 결제 인증은 하지 않기로 함(사용자 12/02)
- 등록한 강좌·지난 강좌·내 캘린더만 로그인 필요. 찜·검색·설정은 로그인 없이 (localStorage)
- Supabase Rido 조직 `chgodrjjalsrgyxuwjyq`, 표 `culture_regs` (`auth_setup.sql`, RLS 본인 것만)
- `auth.json` 의 `anon` 이 비어 있으면 페이지는 "준비 중". 채우면 build 때 페이지에 들어간다 (anon 은 공개 키)
- 남은 설정: 카카오 개발자 앱(카카오 로그인 ON, Redirect `https://chgodrjjalsrgyxuwjyq.supabase.co/auth/v1/callback`, Client Secret),
  Supabase Auth > Kakao(REST 키·Secret, 이메일 없는 사용자 허용), URL Configuration 에 `https://zenithworks.app/class/**`, SQL 실행, anon 키 넣기

## 지켜야 할 결정 사항

- **공개 모드**: 강좌명·일정·가격·접수상태만 게시. 사진·소개글은 저장하지 않고 원문 상세 링크로 보낸다
  (크롤링 DB 재게시 법적 위험 — DB제작자 권리·부정경쟁 (파)목. 바꾸려면 사용자와 상의). 하단 "공식 서비스 아님" 고지 유지
- 전국 확장은 사용자 요청(12/02)으로 진행함. 위 공개 모드는 그대로.
- 지점 하나가 실패하거나 직전보다 30% 미만이면 그 지점은 직전 데이터 유지 + 실패 처리
- 아이혜택(ihyetaek.com)에는 넣지 않는다 (그쪽은 "공식 API만"). 링크만 가능
- 요청은 하루 1회, 요청 사이 0.3~0.5초 쉼. 과도한 호출 금지
- 카카오 지오코딩은 사용자 REST 키가 있을 때만 (`KAKAO_REST_KEY`). 아이혜택의 JS 키를 REST 로 돌려 쓰지 않는다

## 다음 후보 (사용자 확정 아님)

- "대기 → 신청가능" 전환 알림 (지금은 '새로 열림' 2일 표시와 맥 알림만)
- 아이혜택 홈에 "문화센터 강좌 찾기 →" 링크 카드
- 홈플러스 문화센터 재개 여부 가끔 확인 (`mschool.homeplus.co.kr` 공지)
