#!/usr/bin/env python3
"""문화센터 강좌 수집기 — 6개 브랜드 전 지점·전 강좌 (설명은 README.md)

  pip install requests beautifulsoup4
  SITES=AK,HD python3 crawl.py        # 고른 체인만 (기본: 전부)
  STORES=LT-0002 SITES=LT python3 crawl.py   # 지점 하나만 (시험용)
  python3 crawl.py --build            # 수집 없이 class/index.html 만 다시

공개 페이지에는 사실 정보(강좌명·일정·가격·상태)만 싣고, 사진·소개글은 원문 링크로 보낸다.
"""
import json, re, sys, time, datetime as dt, subprocess, os
from pathlib import Path
import requests
from bs4 import BeautifulSoup

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ.get("OUT_DIR", HERE.parent.parent / "class"))
DATA = OUT / "data"
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"}
KST = dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
TODAY = KST.date()
T8 = TODAY.strftime("%Y%m%d")
NOTIFY = True
EM_KEY_FALLBACK = "da2-kc3nlxoywbf2jhnj5byyqj7sia"  # m.cultureclub.emart.com main.*.chunk.js 의 aws_appsync_apiKey
EM_ENDPOINT = "https://wrihg4edszhmvagptse4t4eggi.appsync-api.ap-northeast-2.amazonaws.com/graphql"

def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
def clean(s): return re.sub(r"\s+", " ", s or "").strip()
def yymmdd(s): s = re.sub(r"\D", "", s); return f"{s[2:4]}.{s[4:6]}.{s[6:8]}"
def session(): s = requests.Session(); s.headers.update(UA); return s

# ───────── 개월수 (페이지 JS ageRange 와 같은 규칙) ─────────
def months_born(y, m, d):
    t = TODAY; return (t.year - y) * 12 + (t.month - m) - (1 if t.day < d else 0)
def yr(s): n = int(s); return 2000 + n if n < 100 else n
def age_range(t):
    if re.search(r"전\s*연령|온가족", t): return (0, 999)
    if m := re.search(r"(\d{1,2})\s*[-~]\s*(\d{1,2})\s*개월", t): return (int(m[1]), int(m[2]))
    if m := re.search(r"(\d{1,2})\s*개월\s*[-~]\s*만?\s*(\d{1,2})\s*세", t): return (int(m[1]), int(m[2]) * 12 + 11)
    if m := re.search(r"(\d{1,2})\s*개월\s*이상", t): return (int(m[1]), 999)
    if m := re.search(r"(\d{1,2})\s*개월\s*(이하|미만)", t): return (0, int(m[1]) - (1 if m[2] == "미만" else 0))
    if m := re.search(r"(\d{2,4})\s*[-~]\s*(\d{2,4})\s*년생", t):
        a, b = yr(m[1]), yr(m[2]); return (months_born(max(a, b), 12, 31), months_born(min(a, b), 1, 1))
    if m := re.search(r"(\d{2,4})\s*년생", t):
        a = yr(m[1]); return (months_born(a, 12, 31), months_born(a, 1, 1))
    if m := re.search(r"(?<!\d)(\d{1,2})\s*[-~]\s*(\d{1,2})\s*세", t): return (int(m[1]) * 12, int(m[2]) * 12 + 11)
    if m := re.search(r"(?<!\d)(\d{1,2})\s*세\s*이상", t): return (int(m[1]) * 12, 999)
    if m := re.search(r"(?<!\d)(\d{1,2})\s*세", t): return (int(m[1]) * 12, int(m[1]) * 12 + 11)
    return None

# ───────── 분야 (제목 먼저, 안 걸리면 사이트 분류명) ─────────
CATS = [
    ("move", "운동·댄스", r"발레|댄스|요가|필라테스|줌바|스트레칭|체조|태권|줄넘기|축구|농구|풋살|골프|탁구|수영|클라이밍|피트니스|헬스|운동|근력|힙합|치어|에어로|탱고|살사|기공|태극|트니트니|짐보리|플레이짐|신체|무용|발란스|밸런스|체육|스포츠|검도|주짓수|펜싱|인라인|스케이트|배드민턴|테니스|걷기|러닝|코어|바레|스컬프트|워킹|자세|도리도리|필라|trx|트레이닝|snpe|보디라인|모델"),
    ("art", "미술·만들기", r"미술|드로잉|그림(?!책)|수채화|유화|페인팅|캘리|공예|만들기|클레이|점토|플라워|꽃|도자|가죽|뜨개|퀼트|자수|비즈|목공|캔들|향수|레진|디퓨저|색칠|크래프트|아트|종이접기|레고|포크아트|민화|서예|붓|스케치|일러스트|마크라메|라탄|소품|서양화|동양화|인물화|연필|한국화"),
    ("cook", "요리·베이킹", r"요리|쿠킹|베이킹|제과|제빵|떡|반찬|김치|커피|바리스타|와인|소믈리에|디저트|케이크|쿠키|빵|초콜릿|브런치|도시락|칵테일|티 클래스|다도|이유식|파스타|샐러드|집밥|중식|한식|일식|양식|파이|타르트|스콘|마카롱|실습"),
    ("music", "음악·노래", r"피아노|기타|우쿨렐레|노래|보컬|성악|드럼|바이올린|첼로|플루트|색소폰|오카리나|음악|뮤직|합창|칼림바|난타|하모니카|리듬|오르프|유리드믹스|가야금|장구|트로트|악기|뮤지컬|오케스트라|piano|클라리넷|플룻|플루트|가곡|재즈|jazz"),
    ("learn", "영어·학습", r"영어|잉글|english|일본어|중국어|스페인어|프랑스어|독일어|회화|토익|한자|한글|수학|과학|코딩|로봇|독서|논술|창의|글쓰기|스피치|하브루타|영재|글렌도만|박물관|뮤지엄|세계사|외국어|어학|language|교육|학습|edu"),
    ("play", "놀이·체험", r"놀이|오감|감각|체험|베이비|아가|촉감|플레이|원데이|이벤트|마술|인형극|공연|파티|산타|크리스마스|트리|키즈|baby|kids|family|패밀리|play|탐험|아이꼬야|롤리폴리|퀴니쿠니|옹알|까꿍|그림책|동화"),
    ("life", "교양·재테크", r"인문|철학|재테크|부동산|주식|투자|경제|강연|심리|명리|사주|타로|풍수|사진|스마트폰|유튜브|ai|챗gpt|컴퓨터|여행|미술사|역사|문학|토크|insight|essence|money|커리어|자녀교육|부모|절세|증여|세금|연금|영화|시네마|북토크|태교|임산부|예비"),
    ("beauty", "뷰티·건강", r"메이크업|뷰티|피부|헤어|네일|퍼스널\s?컬러|괄사|윤곽|골격|마사지|건강|힐링|호흡|다이어트|웰니스|명상|바디|스타일링|패션"),
]
CAT_RE = [(k, re.compile(p, re.I)) for k, _, p in CATS]
def category(title, src):
    for text in (title, src or ""):
        for k, r in CAT_RE:
            if r.search(text): return k
    return "etc"
def category_for(title, src, aud):
    c = category(title, src)
    return "play" if c == "etc" and aud in ("k", "f") else c  # 아기 수업은 브랜드명만 있는 경우가 많다
SKIP = re.compile(r"보호자\s*\d?\s*인?\s*추가|추가\s*결제|주차권")
def audience(base, title):
    if base == "a":
        a = age_range(title)
        if a and a[1] <= 156: return "k"   # 성인 분류에 있어도 13세 이하 대상이면 아이 수업
    return base

# ───────── AK플라자: 지점은 세션으로 바뀐다 ─────────
def ak(store):
    S = session()
    S.post("https://culture.akplaza.com/common/change_main_store", data={"store": store["code"]}, timeout=20)
    L = S.post("https://culture.akplaza.com/course/getPeltList_New", data=dict(
        page=1, sort_type="reco_cnt", listSize=3000, search_name="", store=store["code"], main_cd="", sect_cd="",
        yoil="0000000", subject_fg="", month_val=""), timeout=40).json()["list"]
    if any(x.get("STORE") != store["code"] for x in L): raise RuntimeError("AK 지점 전환 실패")
    rows = []
    for x in L:
        if x["END_YMD"] < T8: continue
        t = clean(x["SUBJECT_NM"])
        aud = {"1": "a", "2": "k", "3": "k", "4": "f"}.get(str(x.get("MAIN_CD")), "a")
        rows.append([t, f'{yymmdd(x["START_YMD"])}~{yymmdd(x["END_YMD"])}', x["DAY"], x["LECT_HOUR"],
                     x["LECT_CNT"], x["REGIS_FEE"], "마감" if x["STATUS_TXT"] == "모집종료" else x["STATUS_TXT"], x.get("LECTURER_NM") or "", x["SUBJECT_CD"],
                     x.get("SECT_NM") or "", aud])
    return rows

# ───────── 현대백화점: 서버 렌더 HTML, 지점당 1요청 ─────────
HD_S = None
def hd(store):
    global HD_S
    if HD_S is None:
        HD_S = session(); HD_S.get("https://www.ehyundai.com/newCulture/CT/CT010100_L.do", timeout=20)
    url = (f"https://www.ehyundai.com/newCulture/CT/CT010100_L.do?page=1&stCd={store['code']}&keyword="
           "&pageSize=1000&orderGubn=status&detailSearch=0&promCrsKind=all")
    soup = BeautifulSoup(HD_S.get(url, timeout=90).text, "html.parser")
    tot = soup.select_one(".top_option .num")
    rows = []
    for li in soup.find_all("li"):
        a = li.select_one("a[href*=CT010100_V]")
        if not a or not li.select_one(".price"): continue
        q = dict(re.findall(r"(\w+)=([^&]*)", a["href"]))
        key = f'{q.get("sqCd")}/{q.get("crsSqNo")}/{q.get("crsCd")}'
        st = clean(li.select_one(".state").get_text()) if li.select_one(".state") else ""
        etc = clean(li.select_one(".etc").get_text()) if li.select_one(".etc") else ""
        title = clean(li.select_one("dt").get_text()) if li.select_one("dt") else ""
        infos = [clean(d.get_text(" ")) for d in li.select(".class_info .info")]
        spans = [clean(s.get_text(" ")) for s in li.select(".class_info .info span")]
        sess = re.search(r"(\d+)\s*회", spans[0]) if spans else None
        teacher = spans[1] if len(spans) > 1 else ""
        period = next((s for s in infos if re.search(r"\d{4}\.\d{2}\.\d{2}", s)), "")
        sched = next((s for s in infos if re.search(r"\d\d:\d\d-\d\d:\d\d", s)), "")
        btn = li.select_one("[valtuition]")
        fee = int(btn["valtuition"]) if btn and btn.get("valtuition", "").isdigit() else int(re.sub(r"\D", "", li.select_one(".price").get_text()) or 0)
        dates = re.findall(r"\d{4}\.\d{2}\.\d{2}", period)
        if not dates: continue
        start, end = dates[0], dates[-1]
        if end.replace(".", "") < T8: continue
        day = re.search(r"매주\s*([월화수목금토일,\s]+)", sched)
        day = re.sub(r"\s", "", day[1]) if day else (re.search(r"\((.)\)", period) or [None, ""])[1]
        tm = re.search(r"\d\d:\d\d-\d\d:\d\d", sched)
        aud = "a" if etc == "성인" else "f" if etc == "패밀리" else "k"
        rows.append([title, f"{yymmdd(start)}~{yymmdd(end)}", day, tm[0].replace("-", "~") if tm else "",
                     int(sess[1]) if sess else 1, fee, st, teacher, key, "", aud])
    if tot and (m := re.search(r"\d+", tot.get_text().replace(",", ""))) and int(m[0]) > 1000:
        log("HD", store["n"], "1000건 넘음 — 2페이지 필요", m[0])
    return rows

# ───────── 신세계 아카데미: 10건 고정 페이지, 분류별로 받아야 대상이 나온다 ─────────
SS_ST = {"PR": "접수전", "RT": "접수중", "RC": "마감", "ST": "대기"}
SS_GROUPS = {"001": ("Essence", "a"), "002": ("Insight", "a"), "003": ("Joy", "a"), "004": ("Creative", "a"),
             "005": ("Bespoke", "a"), "006": ("Baby & Kids", "k"), "007": ("Family", "f"), "008": ("S-Stage", "f")}
SS_S = None
def ss(store):
    global SS_S
    SS_S = SS_S or session()
    base = dict(ordKey="", curPage=1, vipUseFlag="", prmStoreCode="", prmYearCode="", prmSmstCode="", prmLectCode="",
                yearCode="", smstCode="", sttlmBtnYn="Y", adminFlag="", autoSeachYn="Y", search="Y", storeCode=store["code"],
                onOffCode="", onlineStoreCode="", lectGrType="", lectGrCode="", schSmstCode="", rcptStat="", dayCode="",
                lectTimeCode="", targetCode="", tchName="", lectName="", srchCndCd="00", srchWrd="")
    rows, seen = [], set()
    for grp, (gname, aud) in SS_GROUPS.items():
        p, pages = 1, 1
        while p <= pages:
            j = SS_S.post("https://sacademy.shinsegae.com/sdotcom/web/HP0010P0/getLectList.do", data=dict(base, lectGrType=grp, curPage=p),
                          headers={"X-Requested-With": "XMLHttpRequest"}, timeout=30).json()
            total = int((j.get("param") or {}).get("totalCount") or 0); pages = -(-total // 10)
            for x in j.get("lectList") or []:
                key = f'{x["yearCode"]}/{x["smstCode"]}/{x["lectCode"]}'
                if key in seen: continue
                seen.add(key)
                end = x["lectPeriod"].split("~")[-1].replace(".", "")
                if end < T8: continue
                per = re.sub(r"20(\d\d)\.", r"\1.", x["lectPeriod"])
                rows.append([clean(x["lectName"]), per, x["dayCodeName"], x["lectHm"], int(x["lectCnt"] or 1), int(x["lectAmt"] or 0),
                             SS_ST.get(x["lectStat"], x["lectStat"]), clean(x["tchName"]), key, gname, aud])
            p += 1; time.sleep(0.3)
    return rows

# ───────── 이마트 문화센터: AppSync GraphQL, 지점당 학기별 1요청 ─────────
EM_Q = """query getClassByFiltering($keyword: String, $filterData: [FilterData], $sortKey: String, $from: Int, $size: Int) {
 getClassByFiltering(keyword: $keyword, filterData: $filterData, sortKey: $sortKey, from: $from, size: $size) {
  total data { classId classTitle classDay classTime { startTime endTime } mainStoreInfo { storeCode }
   subCategory { categoryCode categoryName } classTimes classFee classCapacity occupiedSeat occupiedFullFlag
   classDateInfo { classStartDate classEndDate classClosedDate classRegisterStartDate classRegisterEndDate } } } }"""
EM_KIDS = {"401", "402", "403", "404", "406"}
EM_H = None
def em_key():
    if os.environ.get("EMART_API_KEY"): return os.environ["EMART_API_KEY"]
    base = "https://m.cultureclub.emart.com"; S = session()
    try:
        files = S.get(base + "/asset-manifest.json", timeout=20).json().get("files", {})
        for src in [v for k, v in files.items() if v.endswith(".js") and "main" in k]:
            if m := re.search(r"da2-[a-z0-9]{26}", S.get(requests.compat.urljoin(base, src), timeout=20).text): return m[0]
    except Exception as e: log("EM 키 탐색 실패", type(e).__name__)
    return EM_KEY_FALLBACK
def em_seasons():
    m, y = TODAY.month, TODAY.year
    cur = ("겨울", y if m == 12 else y - 1) if m in (12, 1, 2) else ("봄", y) if m <= 5 else ("여름", y) if m <= 8 else ("가을", y)
    nxt = {"겨울": ("봄", cur[1] + 1), "봄": ("여름", y), "여름": ("가을", y), "가을": ("겨울", y)}[cur[0]]
    return [cur, nxt]
def em_status(c):
    d = c["classDateInfo"]
    if (d.get("classRegisterEndDate") or "")[:8] < T8: return "접수종료"
    if c.get("occupiedFullFlag") or (c.get("occupiedSeat") or 0) >= (c.get("classCapacity") or 1): return "마감"
    if (d.get("classRegisterStartDate") or "")[:8] > T8: return "접수전"
    return "접수중"
def em(store):
    global EM_H
    if EM_H is None: EM_H = {"X-Api-Key": em_key(), "Content-Type": "application/json", **UA}
    rows, seen = [], set()
    for sem, year in em_seasons():
        frm = 0
        while True:
            v = {"keyword": "", "sortKey": "deadline", "from": frm, "size": 1000, "filterData": [
                {"type": "mainStoreInfo.storeCode", "data": [store["code"]]},
                {"type": "semester", "data": [sem]}, {"type": "semesterYear", "data": [str(year)]}]}
            r = requests.post(EM_ENDPOINT, headers=EM_H, json={"query": EM_Q, "variables": v}, timeout=60)
            j = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            if r.status_code != 200 or j.get("errors"):
                raise RuntimeError(f"이마트 응답 {r.status_code}: {json.dumps(j.get('errors') or r.text[:150], ensure_ascii=False)[:200]}")
            g = (j.get("data") or {}).get("getClassByFiltering") or {}
            L = g.get("data") or []
            for c in L:
                if c["classId"] in seen: continue
                seen.add(c["classId"])
                d = c["classDateInfo"]; st = em_status(c)
                if d.get("classClosedDate") or d["classEndDate"] < T8: continue
                if st == "접수종료": st = "마감"   # 접수만 끝났고 수업은 진행 중 — 결제한 강좌 찾기에 필요
                tm = c.get("classTime") or {}
                f = lambda s: f"{s[:2]}:{s[2:4]}" if s else ""
                sub = c.get("subCategory") or {}
                fee = c.get("classFee") or 0
                if sub.get("categoryCode") == "402": fee *= 2   # With Mom: 엄마+아이 2인 결제 (사이트 표시 금액과 같게)
                rows.append([clean(c["classTitle"]), f'{yymmdd(d["classStartDate"])}~{yymmdd(d["classEndDate"])}',
                             ",".join(c.get("classDay") or []), f'{f(tm.get("startTime"))}~{f(tm.get("endTime"))}',
                             c.get("classTimes") or 1, fee, st, "", c["classId"],
                             sub.get("categoryName") or "", "k" if sub.get("categoryCode") in EM_KIDS else "a"])
            frm += len(L)
            if not L or frm >= (g.get("total") or 0): break
            time.sleep(0.3)
        time.sleep(0.3)
    return rows

# ───────── 롯데백화점: Incapsula 쿠키만 받으면 HTML 조각. 기간·자녀연령은 상세에만 → id 별 캐시 ─────────
LT_S = None
LT_ST = {"접수중": "접수중", "대기접수": "대기", "접수마감": "마감", "접수불가": "마감", "접수예정": "접수전",
         "기존회원접수": "접수전", "지점문의": "문의"}
DETAIL_P = HERE / "detail_cache.json"
DETAIL = json.loads(DETAIL_P.read_text()) if DETAIL_P.exists() else {}
DETAIL_MAX = int(os.environ.get("DETAIL_MAX", "150"))   # 한 번 실행에 새로 받을 상세 페이지 수 (천천히 채운다)
DETAIL_USED = [0]
def lt_session():
    global LT_S
    if LT_S is None:
        LT_S = session(); LT_S.get("https://culture.lotteshopping.com/", timeout=20); LT_S.get("https://culture.lotteshopping.com/index.do", timeout=20)
    return LT_S
def lt_detail(cid):
    if cid in DETAIL: return DETAIL[cid]
    if DETAIL_USED[0] >= DETAIL_MAX: return None
    DETAIL_USED[0] += 1
    b, y, s, c = cid.split("/")
    r = lt_session().get(f"https://culture.lotteshopping.com/application/search/view.do?brchCd={b}&yy={y}&lectSmsterCd={s}&lectCd={c}", timeout=30)
    r.encoding = "utf-8"; t = clean(BeautifulSoup(r.text, "html.parser").get_text(" "))
    per = re.search(r"강의기간\s*(\d{4}\.\d\d\.\d\d)\s*~\s*(\d{4}\.\d\d\.\d\d)", t)
    age = re.search(r"자녀연령\s*([\d~\-]+\s*(?:개월|세)[^\s]*)", t)
    when = re.search(r"강의시간\s*\(([월화수목금토일,\s]+)\)\s*(\d\d:\d\d~\d\d:\d\d)", t)
    cnt = re.search(r"강의횟수/정원\s*(\d+)\s*회", t)
    time.sleep(0.4)
    if not per: return None
    DETAIL[cid] = [f"{yymmdd(per[1])}~{yymmdd(per[2])}", age[1] if age else "",
                   re.sub(r"\s", "", when[1]) if when else "", when[2] if when else "", int(cnt[1]) if cnt else 0]
    return DETAIL[cid]
def lt(store):
    S = lt_session(); rows, seen = [], set()
    for lr, aud in (("02", "k"), ("03", "k"), ("01", "a")):   # 아이 수업 상세를 먼저 채우려고 아이부터
        form = dict(type="branch", brchCd=store["code"], lrclsCtegryCd=lr, mdclsCtegryCd="", smclsCtegryCd="", yyList="", lectClCdList="",
                    lectStatCdList="01,02,03,04,05,06,08", stDaywCdList="", timeTypeList="", amtTypeList="", stAmt="", endAmt="",
                    childBday="", mvgDsplyUseYn="", lectStDtm="", lectEndDtm="", q="", orderSet="C", pageIndex=1, initIndex=1,
                    listCnt=3000, favourite="", tcCdNo="")
        r = S.post("https://culture.lotteshopping.com/search/list.ajax", data=form, headers={"X-Requested-With": "XMLHttpRequest"}, timeout=60)
        r.encoding = "utf-8"
        for card in BeautifulSoup(r.text, "html.parser").select(".card_list_v"):
            a = card.select_one("a[href*='view.do']")
            if not a: continue
            q = dict(re.findall(r"(\w+)=([^&]*)", a["href"]))
            cid = f'{q.get("brchCd")}/{q.get("yy")}/{q.get("lectSmsterCd")}/{q.get("lectCd")}'
            if q.get("brchCd") != store["code"] or cid in seen: continue   # 공동모객(다른 지점 강좌)은 그 지점에서 받는다
            seen.add(cid)
            labels = [clean(p.get_text()) for p in card.select(".label")]
            st = LT_ST.get(labels[0] if labels else "", labels[0] if labels else "")
            if st == "강의종료": continue
            title = clean(card.select_one(".tit").get_text()) if card.select_one(".tit") else ""
            types = [clean(p.get_text()) for p in card.select(".type")]
            tm = clean(card.select_one(".time").get_text()) if card.select_one(".time") else ""
            m = re.match(r"(.*?)\s*(\d\d:\d\d~\d\d:\d\d)?\s*,\s*총\s*(\d+)\s*회", tm)
            day, hm, n = (re.sub(r"[^월화수목금토일,]", "", m[1].replace(" ", ",")).strip(","), m[2] or "", int(m[3])) if m else ("", "", 1)
            fee = int(re.sub(r"\D", "", card.select_one(".price").get_text()) or 0) if card.select_one(".price") else 0
            d = lt_detail(cid)
            per = d[0] if d else ""
            if per and "20" + per.split("~")[1].replace(".", "") < T8: continue
            if d and d[1] and not age_range(title): title = f"{title} ({d[1]})"
            if d and len(d) > 2 and not day: day, hm, n = d[2], d[3], d[4] or n   # '세부 일정 선택' 강좌
            rows.append([title, per, day, hm, n, fee, st, types[1] if len(types) > 1 else "", cid, "", aud])
        time.sleep(0.5)
    DETAIL_P.write_text(json.dumps(DETAIL, ensure_ascii=False, separators=(",", ":")))  # 중간에 끊겨도 받은 상세는 남게
    return rows

# ───────── 롯데마트: 20개 고정 페이지, 종료일은 개강일·회차·요일로 계산 ─────────
LM_S = None
def lm_status(t):
    if "바로신청" in t or "마감임박" in t: return "접수중"
    if "대기" in t: return "대기"
    if "예정" in t or "준비" in t: return "접수전"
    if "문의" in t or "현장" in t: return "문의"
    return "마감"
def lm(store):
    global LM_S
    if LM_S is None: LM_S = session(); LM_S.get("https://culture.lottemart.com/cu/common/main.do", timeout=20)
    base = dict(currPageNo=1, search_list_type="", search_str_cd=store["code"], search_order_gbn="", search_reg_status="", is_category_open="N",
                search_child_age="", from_fg="", cls_cd="", fam_no="", wish_typ="", search_term_cd="", search_cls_fg="", search_fee_min="",
                search_fee_max="", search_day_fg="", search_cls_time="", search_cls_target="", search_birth_date="", search_cls_nm="",
                search_cat_cd="", search_opt_cd="", search_tit_cd="")
    rows, seen, p, pages = [], set(), 1, 1
    while p <= pages:
        r = LM_S.post("https://culture.lottemart.com/cu/gus/course/courseinfo/searchList.do", data=dict(base, currPageNo=p),
                      headers={"X-Requested-With": "XMLHttpRequest"}, timeout=40)
        r.encoding = "utf-8"
        trs = BeautifulSoup(r.text, "html.parser").find_all("tr")
        if not trs: break
        if pi := trs[-1].get("pageinfo"): pages = int(pi.split("|")[1])
        for tr in trs:
            a = tr.select_one("a[onclick*=fn_clsView]")
            if not a: continue
            cid = re.search(r"fn_clsView\('(\d+)'", a["onclick"])[1]
            if cid in seen: continue
            seen.add(cid)
            if sp := a.find("span"): sp.extract()
            title = clean(a.get_text())
            cat = clean(a.find_next("p").get_text()) if a.find_next("p") else ""
            lis = [clean(li.get_text(" ")) for li in tr.select(".table-tit-list li")]
            txt = " ".join(lis)
            teacher = (re.search(r"강사명\s*:\s*(.*?)\s*/", txt) or [None, ""])[1]
            start = re.search(r"개강일\s*:\s*(\d{4})\.(\d\d)\.(\d\d)", txt)
            dt_ = re.search(r"\(([월화수목금토일,\s]+)\)\s*(\d\d:\d\d~\d\d:\d\d)?", txt)
            n = int((re.search(r"(\d+)\s*회", txt) or [None, 1])[1])
            prices = [int(re.sub(r"\D", "", s.get_text()) or 0) for s in tr.select(".table-tit-list .price-info span")]
            fee = prices[-1] if prices else int((re.findall(r"([\d,]{3,})\s*원", txt) or ["0"])[-1].replace(",", ""))
            stt = tr.select(".td-status")
            st = lm_status(clean(stt[-1].get_text(" ")) if stt else "")
            if not start: continue
            days = re.sub(r"\s", "", dt_[1]) if dt_ else ""
            s0 = dt.date(int(start[1]), int(start[2]), int(start[3]))
            per_wk = max(1, len([d for d in days.split(",") if d]))
            e0 = s0 + dt.timedelta(days=7 * ((n - 1) // per_wk))
            if e0 < TODAY: continue
            aud = "a" if cat.startswith("성인") else "k"
            rows.append([title, f"{s0:%y.%m.%d}~{e0:%y.%m.%d}", days, dt_[2] if dt_ and dt_[2] else "", n, fee, st, teacher, cid,
                         cat.split(">")[-1].strip(), aud])
        p += 1; time.sleep(0.3)
    return rows

FETCH = {"AK": ak, "HD": hd, "SS": ss, "EM": em, "LT": lt, "LM": lm}
CHAIN_NAMES = {"AK": "AK플라자", "HD": "현대백화점", "SS": "신세계", "EM": "이마트", "LT": "롯데백화점", "LM": "롯데마트"}

# ───────── 실행 ─────────
# 깃허브 액션(AK·HD)과 맥(나머지)이 따로 돌아서, 상태·실행 기록은 체인별 파일로 나눈다 (푸시 충돌 방지)
#   tools/culture/state/{체인}.json  강좌별 [신청가능 여부, 새로 열림 표시 끝날]
#   tools/culture/runs/{체인}.json   {run_at, ok_at, counts, errors}
OK = re.compile(r"신청가능|접수중|마감임박|중간신청")
STATE_D, RUNS_D = HERE / "state", HERE / "runs"
def jload(p, d):
    try: return json.loads(p.read_text())
    except Exception: return d
def main():
    stores = json.loads((HERE / "stores.json").read_text())
    only = [x.strip() for x in os.environ.get("SITES", ",".join(FETCH)).split(",") if x.strip() in FETCH]
    pick = [x for x in os.environ.get("STORES", "").split(",") if x]   # 시험용: STORES=LT-0002,LM-322
    STATE_D.mkdir(exist_ok=True); RUNS_D.mkdir(exist_ok=True); DATA.mkdir(parents=True, exist_ok=True)
    run_at = KST.strftime("%Y-%m-%d %H:%M"); newly, errors = [], {}
    for chain in only:
        sp, rp = STATE_D / f"{chain}.json", RUNS_D / f"{chain}.json"
        state, run = jload(sp, {}), jload(rp, {})
        run.update(run_at=run_at, counts={}, errors={})
        mine = [s for s in stores if s["c"] == chain and (not pick or s["id"] in pick)]
        for s in mine:
            fp = DATA / f'{s["id"]}.json'
            prev = jload(fp, None)
            try:
                rows = FETCH[chain](s)
                if prev and len(prev) >= 20 and len(rows) < len(prev) * 0.3:
                    raise RuntimeError(f"{len(prev)}개 → {len(rows)}개로 급감, 직전 데이터 유지")
            except Exception as e:
                log(s["id"], s["n"], "실패:", e); run["errors"][s["id"]] = f"{type(e).__name__}: {e}"[:300]; continue
            fresh = prev is None  # 처음 받는 지점은 전부 '새로 열림'으로 찍지 않는다
            out = []
            for t, per, day, tm, n, fee, st, tch, cid, src, aud in rows:
                if SKIP.search(t): continue
                aud = audience(aud, t)
                ok = bool(OK.search(str(st))); key = f'{s["id"]}:{cid}'
                was = state.get(key)
                became = (not fresh) and ok and not (was and was[0])
                until = (TODAY + dt.timedelta(days=2)).isoformat() if became else (was[1] if was else "")
                if became: newly.append(f'{s["n"]} {t}')
                state[key] = [1 if ok else 0, until]
                out.append([t, per, day, tm, int(n or 1), int(fee or 0), st, tch, cid, category_for(t, src, aud), aud,
                            1 if ok and until >= TODAY.isoformat() else 0])
            fp.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
            run["counts"][s["id"]] = len(out)
            log(s["id"], s["n"], len(out), "개")
        if run["counts"]: run["ok_at"] = run_at
        # 끝난 강좌 기록 정리
        live = set()
        for s in stores:
            if s["c"] == chain and (fp := DATA / f'{s["id"]}.json').exists():
                live.update(f'{s["id"]}:{r[8]}' for r in jload(fp, []))
        sp.write_text(json.dumps({k: v for k, v in state.items() if k in live}, ensure_ascii=False, separators=(",", ":")))
        rp.write_text(json.dumps(run, ensure_ascii=False, indent=1))
        errors.update(run["errors"])
    if DETAIL_USED[0]: DETAIL_P.write_text(json.dumps(DETAIL, ensure_ascii=False, separators=(",", ":")))
    build(stores)
    log("완료. 새로 신청 가능:", len(newly), "오류:", len(errors))
    if NOTIFY and newly and sys.platform == "darwin":
        msg = f"{len(newly)}개 새로 신청 가능 — " + ", ".join(newly[:3])
        subprocess.run(["osascript", "-e", 'on run argv\ndisplay notification (item 1 of argv) with title "문화센터"\nend run', msg])
    if errors: sys.exit(1)  # 페이지는 갱신됨. 워크플로를 빨간불로 만들어 알림 메일이 오게 한다

def build(stores=None):
    """지점 파일들을 훑어 지점 목록·개수를 index.html 에 넣는다 (강좌 자체는 data/*.json 에서 따로 불러온다).
    git pull 로 다른 쪽(액션·맥) 결과를 받은 뒤 python3 crawl.py --build 로 다시 만들 수 있다."""
    stores = stores or json.loads((HERE / "stores.json").read_text())
    meta = {p.stem: r["ok_at"] for p in sorted(RUNS_D.glob("*.json")) if (r := jload(p, {})).get("ok_at")}
    idx, total = [], 0
    for s in stores:
        n = len(jload(DATA / f'{s["id"]}.json', [])); total += n
        if not n: continue
        idx.append({k: s[k] for k in ("id", "c", "code", "n", "sido", "sgg", "lat", "lng") if k in s} | {"cnt": n})
    d = {"updated": max(meta.values()) if meta else "", "site_updated": meta, "v": KST.strftime("%m%d%H%M"), "total": total,
         "cats": [[k, l] for k, l, _ in CATS] + [["etc", "기타"]], "stores": idx}
    auth = jload(HERE / "auth.json", {})   # 카카오 로그인(Supabase). anon 은 공개 키라 페이지에 넣어도 된다
    if auth.get("url") and auth.get("anon"):
        d["sb"] = {"url": auth["url"], "anon": auth["anon"]}
        d["login"] = bool(auth.get("login"))          # 카카오 로그인 (콘솔 설정 끝나면 true)
        d["wishCount"] = bool(auth.get("wish_count"))  # "N명이 찜했어요" (wish_count_setup.sql 실행 후)
    tpl = (HERE / "template.html").read_text()
    (OUT / "index.html").write_text(tpl.replace("/*__DATA__*/null", json.dumps(d, ensure_ascii=False, separators=(",", ":"))))

if __name__ == "__main__":
    build() if "--build" in sys.argv else main()
