#!/usr/bin/env python3
"""문화센터 유아 강좌 크롤러 — AK 분당 · 현대 판교 · 신세계 사우스시티 · 이마트(분당 외)

매일 실행하면 data.json, state.json, index.html 을 이 폴더에 갱신합니다.
  pip install requests beautifulsoup4
  python3 crawl.py            # 전체 수집 + index.html 생성
  python3 crawl.py --no-desc  # 상세 페이지(소개글) 생략, 빠르게
"""
import json, re, sys, time, datetime as dt, subprocess, os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import requests
from bs4 import BeautifulSoup

# ───────── 설정 ─────────
KEEP_MONTHS = (24, 60)          # 이 개월수 범위와 겹치는 강좌만 저장 (페이지에서 다시 걸러짐)
AK_STORE = "03"                 # 분당
HD_STORE = "480"                # 판교
HD_KEYWORDS = ["025", "026"]    # 엄마랑 아가랑, 어린이 패밀리
SS_STORE = "16"                 # 신세계 사우스시티(구 경기점)
SS_GROUPS = ["006", "007"]      # Baby & Kids, Family
EM_STORES = ["250"]             # 이마트 분당. 성남 966, 수지 720, 광교 991 추가 가능
EM_KEY_FALLBACK = "da2-kc3nlxoywbf2jhnj5byyqj7sia"  # m.cultureclub.emart.com main.*.chunk.js 의 aws_appsync_apiKey
EM_ENDPOINT = "https://wrihg4edszhmvagptse4t4eggi.appsync-api.ap-northeast-2.amazonaws.com/graphql"
NOTIFY = True                   # 새로 신청 가능해진 강좌가 있으면 macOS 알림
DESC_LEN = 70
# 공개 페이지에는 사실 정보(강좌명·일정·가격·상태)만 싣고, 사진·소개글은 원문 링크로 보낸다.
# 개인용으로 로컬에서 볼 때는 PUBLIC=0 python3 crawl.py
PUBLIC = os.environ.get("PUBLIC", "1") != "0"

HERE = Path(__file__).resolve().parent                     # tools/culture (템플릿·상태 파일)
OUT = Path(os.environ.get("OUT_DIR", HERE.parent.parent / "class"))  # 배포되는 페이지 폴더
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"}
TODAY = dt.date.today()
WITH_DESC = "--no-desc" not in sys.argv and os.environ.get("PUBLIC", "1") == "0"
S = requests.Session(); S.headers.update(UA)

def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
def clean(s): return re.sub(r"\s+", " ", s or "").strip()
def yymmdd(s): s = s.replace(".", "").replace("-", ""); return f"{s[2:4]}.{s[4:6]}.{s[6:8]}"

# ───────── 개월수 파싱 (index.html 과 같은 규칙) ─────────
def months_born(y, m, d):
    t = TODAY
    return (t.year - y) * 12 + (t.month - m) - (1 if t.day < d else 0)
def yr(s): n = int(s); return 2000 + n if n < 100 else n
def age_range(t):
    if re.search(r"전\s*연령|온가족", t): return (0, 999)
    if m := re.search(r"(\d{1,2})\s*[-~]\s*(\d{1,2})\s*개월", t): return (int(m[1]), int(m[2]))
    if m := re.search(r"(\d{1,2})\s*개월\s*이상", t): return (int(m[1]), 999)
    if m := re.search(r"(\d{2,4})\s*[-~]\s*(\d{2,4})\s*년생", t):
        a, b = yr(m[1]), yr(m[2]); return (months_born(max(a, b), 12, 31), months_born(min(a, b), 1, 1))
    if m := re.search(r"(\d{2,4})\s*년생", t):
        a = yr(m[1]); return (months_born(a, 12, 31), months_born(a, 1, 1))
    if m := re.search(r"만?\s*(\d)\s*[-~]\s*(\d)\s*세", t): return (int(m[1]) * 12, int(m[2]) * 12 + 11)
    if m := re.search(r"(\d)\s*세\s*이상", t): return (int(m[1]) * 12, 999)
    if m := re.search(r"(\d)\s*세", t): return (int(m[1]) * 12, int(m[1]) * 12 + 11)
    return None
def keep(title):
    a = age_range(title)
    return bool(a) and a[0] <= KEEP_MONTHS[1] and a[1] >= KEEP_MONTHS[0]

def page_text(url, **kw):
    r = S.get(url, timeout=20, **kw); r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    for x in soup(["script", "style", "header", "footer", "nav"]): x.decompose()
    return soup, clean(soup.get_text(" "))

def after(text, markers, stops, n=DESC_LEN):
    for mk in markers:
        i = text.find(mk)
        if i >= 0:
            s = text[i + len(mk):i + len(mk) + 400]
            for st in stops: s = s.split(st)[0]
            return s.strip(" :")[:n]
    return ""

def with_desc(rows, fn):
    if not WITH_DESC: return rows
    with ThreadPoolExecutor(6) as ex: list(ex.map(fn, rows))
    return rows

# ───────── AK플라자 ─────────
def ak():
    r = S.post("https://culture.akplaza.com/course/getPeltList_New", data=dict(
        page=1, sort_type="reco_cnt", listSize=3000, search_name="", store=AK_STORE,
        main_cd="", sect_cd="", yoil="0000000", subject_fg="", month_val=""), timeout=30)
    rows = []
    for x in r.json()["list"]:
        if x["STATUS_TXT"] == "모집종료" or x["END_YMD"] < TODAY.strftime("%Y%m%d"): continue
        t = clean(x["SUBJECT_NM"])
        if not keep(t): continue
        rows.append([t, f'{yymmdd(x["START_YMD"])}~{yymmdd(x["END_YMD"])}', x["DAY"], x["LECT_HOUR"],
                     x["LECT_CNT"], x["REGIS_FEE"], x["STATUS_TXT"], x.get("LECTURER_NM") or "", x["SUBJECT_CD"], "", ""])
    def d(row):
        try:
            _, t = page_text(f"https://culture.akplaza.com/course/detail?store={AK_STORE}&sSubject_cd={row[8]}&expired=F")
            row[10] = after(t, ["강의개요"], ["커리큘럼", "* 재료비", "※"])
        except Exception as e: log("AK desc", row[8], e)
    return with_desc(rows, d)

# ───────── 현대백화점 ─────────
def hd():
    rows, seen = [], set()
    S.get("https://www.ehyundai.com/newCulture/CT/CT010100_L.do", timeout=20)
    for kw in HD_KEYWORDS:
        for p in range(1, 15):
            url = (f"https://www.ehyundai.com/newCulture/CT/CT010100_L.do?page={p}&stCd={HD_STORE}&keyword={kw}"
                   "&pageSize=36&orderGubn=status&detailSearch=0&promCrsKind=all")
            soup = BeautifulSoup(S.get(url, timeout=20).text, "html.parser")
            cards = [li for li in soup.find_all("li") if li.find("img") and not li.find("li")
                     and len(re.findall(r"\[[^\]]+점\]", li.get_text())) == 1 and "원" in li.get_text()]
            if not cards: break
            for li in cards:
                leaves = [clean(s) for s in li.find_all(string=True) if clean(s)]
                oc = next((str(a.get("onclick") or "") + str(a.get("href") or "") for a in li.find_all(["a", "button"])
                           if "CT010100_V" in str(a.get("onclick") or "") + str(a.get("href") or "")), "")
                nums = re.findall(r"\d+", oc.split("CT010100_V", 1)[-1])
                if len(nums) < 4: continue
                key = "/".join(nums[1:4])
                if key in seen: continue
                seen.add(key)
                status, title = leaves[0], leaves[2] if len(leaves) > 2 else ""
                bi = next((i for i, s in enumerate(leaves) if re.match(r"\[[^\]]+점\]", s)), 3)
                sess = re.search(r"(\d+)회", leaves[bi]) if bi < len(leaves) else None
                teacher = leaves[bi + 1] if bi + 1 < len(leaves) else ""
                period = next((s for s in leaves if re.search(r"\d{4}\.\d{2}\.\d{2}", s)), "")
                sched = next((s for s in leaves if re.search(r"\d\d:\d\d-\d\d:\d\d", s)), "")
                fee = re.search(r"([\d,]+)\s*원", clean(li.get_text(" ")))
                if not keep(title): continue
                day = (re.search(r"매주\s*(\S)", sched) or re.search(r"\((.)\)", period))
                img = li.find("img").get("src", "")
                img = img.replace("https://imgprism.ehyundai.com/derivedImage/fileValue/", "")
                per = re.sub(r"\(.\)|\s", "", period); per = re.sub(r"20(\d\d)\.", r"\1.", per)
                if "~" not in per: per = f"{per}~{per}"
                tm = re.search(r"\d\d:\d\d-\d\d:\d\d", sched)
                rows.append([title, per, day[1] if day else "", tm[0].replace("-", "~") if tm else "",
                             int(sess[1]) if sess else 1, int(fee[1].replace(",", "")) if fee else 0,
                             status, teacher, key, img, ""])
    def d(row):
        a, b, c = row[8].split("/")
        try:
            _, t = page_text(f"https://www.ehyundai.com/newCulture/CT/CT010100_V.do?stCd={HD_STORE}&sqCd={a}&crsSqNo={b}&crsCd={c}")
            row[10] = after(t, ["강좌 소개", "강좌소개", "강좌개요", "강의 개요", "강의 목표", "회원 준비물 1 "],
                            ["강의 내용,", "강사명,", "수강 후기", "추천 소감"])
        except Exception as e: log("HD desc", row[8], e)
    return with_desc(rows, d)

# ───────── 신세계 아카데미 ─────────
SS_ST = {"PR": "접수전", "RT": "접수중", "RC": "마감", "ST": "대기"}
def ss():
    base = dict(ordKey="", curPage=1, vipUseFlag="", prmStoreCode="", prmYearCode="", prmSmstCode="", prmLectCode="",
                yearCode="", smstCode="", sttlmBtnYn="Y", adminFlag="", autoSeachYn="Y", search="Y", storeCode=SS_STORE,
                onOffCode="", onlineStoreCode="", lectGrType="", lectGrCode="", schSmstCode="", rcptStat="", dayCode="",
                lectTimeCode="", targetCode="", tchName="", lectName="", srchCndCd="00", srchWrd="")
    rows, seen = [], set()
    for grp in SS_GROUPS:
        for smst in ["S1", "S2", "S3", "S4"]:
            for p in range(1, 60):
                q = dict(base, lectGrType=grp, schSmstCode=smst, curPage=p)
                j = S.post("https://sacademy.shinsegae.com/sdotcom/web/HP0010P0/getLectList.do", data=q,
                           headers={"X-Requested-With": "XMLHttpRequest"}, timeout=20).json()
                L = j.get("lectList") or []
                if not L: break
                for x in L:
                    key = f'{x["yearCode"]}/{x["smstCode"]}/{x["lectCode"]}'
                    if key in seen: continue
                    seen.add(key)
                    t = clean(x["lectName"])
                    end = x["lectPeriod"].split("~")[-1].replace(".", "")
                    if end < TODAY.strftime("%Y%m%d") or not keep(t): continue
                    per = re.sub(r"20(\d\d)\.", r"\1.", x["lectPeriod"])
                    rows.append([t, per, x["dayCodeName"], x["lectHm"], int(x["lectCnt"]), int(x["lectAmt"]),
                                 SS_ST.get(x["lectStat"], x["lectStat"]), clean(x["tchName"]), key, "", ""])
    def d(row):
        y, s, l = row[8].split("/")
        try:
            soup, t = page_text(f"https://sacademy.shinsegae.com/sdotcom/web/HP0010P0/HP0010P1.do?yearCode={y}&smstCode={s}&storeCode={SS_STORE}&lectCode={l}")
            row[10] = after(t, ["강좌소개"], ["수강 신청 및 취소", "첫시간 안내", "커리큘럼", "*"])
            im = next((i.get("src") for i in soup.find_all("img")
                       if "uploads/images" in (i.get("src") or "") and "shinsegaeacademy20" not in i.get("src")), "")
            row[9] = re.sub(r"^.*?/uploads/images/", "", im)
        except Exception as e: log("SS desc", row[8], e)
    return with_desc(rows, d)

# ───────── 이마트 문화센터 ─────────
EM_Q = """query getClassByFiltering($keyword: String, $filterData: [FilterData], $sortKey: String, $from: Int, $size: Int) {
 getClassByFiltering(keyword: $keyword, filterData: $filterData, sortKey: $sortKey, from: $from, size: $size) {
  total data { classId classTitle classDay classTime { startTime endTime } mainStoreInfo { storeName storeCode }
   classTimes classFee classCapacity occupiedSeat occupiedFullFlag
   classDateInfo { classStartDate classEndDate classClosedDate classRegisterStartDate classRegisterEndDate }
   mainImage { key } classDetailInfo { classDetailInfoContent } } } }"""
def em_key():
    if os.environ.get("EMART_API_KEY"): return os.environ["EMART_API_KEY"]
    base = "https://m.cultureclub.emart.com"
    cands, notes = [], []
    try:  # CRA 빌드: asset-manifest.json 이 main.*.chunk.js 를 가리킨다 (키는 거기 있음)
        r = S.get(base + "/asset-manifest.json", timeout=20); notes.append(f"manifest {r.status_code}")
        files = r.json().get("files", {})
        cands += [v for k, v in files.items() if v.endswith(".js") and "main" in k] + [v for v in files.values() if v.endswith(".js")]
    except Exception as e: notes.append(f"manifest {type(e).__name__}")
    try:
        h = S.get(base + "/lecture", timeout=20); notes.append(f"html {h.status_code}/{len(h.text)}")
        cands += re.findall(r'src="(/static/js/[^"]+\.js)"', h.text)
    except Exception as e: notes.append(f"html {type(e).__name__}")
    for src in dict.fromkeys(cands):
        try:
            js = S.get(requests.compat.urljoin(base, src), timeout=20).text
            if m := re.search(r"da2-[a-z0-9]{26}", js): return m[0]
        except Exception: continue
    # 사이트가 해외 IP를 막아 자동 탐색이 안 될 때: 사이트 JS에 공개돼 있는 클라이언트 키(2026-12 확인값)
    log("EM 키 자동 탐색 실패 (" + ", ".join(notes) + ") → 저장된 키 사용")
    return EM_KEY_FALLBACK

def em_seasons():
    m, y = TODAY.month, TODAY.year
    order = [("겨울", y if m == 12 else y - 1) if m in (12, 1, 2) else ("봄", y) if m <= 5 else ("여름", y) if m <= 8 else ("가을", y)]
    nxt = {"겨울": ("봄", order[0][1] + 1), "봄": ("여름", y), "여름": ("가을", y), "가을": ("겨울", y)}[order[0][0]]
    return order + [nxt]
def em_status(c):
    d, t = c["classDateInfo"], TODAY.strftime("%Y%m%d")
    if (d.get("classRegisterEndDate") or "")[:8] < t: return "접수종료"
    if c.get("occupiedFullFlag") or (c.get("occupiedSeat") or 0) >= (c.get("classCapacity") or 1): return "마감"
    if (d.get("classRegisterStartDate") or "")[:8] > t: return "접수전"
    return "접수중"
def em():
    key = em_key(); h = {"X-Api-Key": key, "Content-Type": "application/json"}
    rows, seen = [], set()
    for sem, year in em_seasons():
        frm = 0
        while True:
            v = dict(keyword="", sortKey="deadline", **{"from": frm}, size=500, filterData=[
                {"type": "mainStoreInfo.storeCode", "data": EM_STORES},
                {"type": "semester", "data": [sem]}, {"type": "semesterYear", "data": [str(year)]}])
            resp = S.post(EM_ENDPOINT, headers=h, json={"query": EM_Q, "variables": v}, timeout=30)
            try: j = resp.json()
            except Exception: raise RuntimeError(f"이마트 응답 {resp.status_code}: {resp.text[:150]}")
            if resp.status_code != 200 or j.get("errors"):
                raise RuntimeError(f"이마트 응답 {resp.status_code}: {json.dumps(j.get('errors') or j, ensure_ascii=False)[:200]}")
            g = (j.get("data") or {}).get("getClassByFiltering") or {}
            log("EM", sem, year, "total", g.get("total"))
            L = g.get("data") or []
            for c in L:
                if c["classId"] in seen: continue
                seen.add(c["classId"])
                d = c["classDateInfo"]; t = clean(c["classTitle"]); st = em_status(c)
                if d.get("classClosedDate") or d["classEndDate"] < TODAY.strftime("%Y%m%d") or st == "접수종료" or not keep(t): continue
                tm = c.get("classTime") or {}
                f = lambda s: f"{s[:2]}:{s[2:4]}" if s else ""
                store = (c.get("mainStoreInfo") or {}).get("storeName", "")
                rows.append([t if len(EM_STORES) == 1 else f"[{store}] {t}",
                             f'{yymmdd(d["classStartDate"])}~{yymmdd(d["classEndDate"])}', ",".join(c.get("classDay") or []),
                             f'{f(tm.get("startTime"))}~{f(tm.get("endTime"))}', c.get("classTimes") or 1, c.get("classFee") or 0,
                             st, "", c["classId"], (c.get("mainImage") or {}).get("key", ""),
                             clean((c.get("classDetailInfo") or {}).get("classDetailInfoContent"))[:DESC_LEN]])
            frm += len(L)
            if not L or frm >= (g.get("total") or 0): break
    return rows

# ───────── 실행 ─────────
OK = re.compile(r"신청가능|접수중|마감임박|중간신청")
def main():
    kst = dt.datetime.utcnow() + dt.timedelta(hours=9)
    data = {"updated": kst.strftime("%Y-%m-%d %H:%M")}
    failed = []; report = {"run_at": None, "counts": {}, "errors": {}}
    prev = json.loads((HERE / "data.json").read_text()) if (HERE / "data.json").exists() else {}
    only = [x.strip() for x in os.environ.get("SITES", "AK,HD,SS,EM").split(",") if x.strip()]
    for k, fn in [("AK", ak), ("HD", hd), ("SS", ss), ("EM", em)]:
        if k not in only:
            data[k] = prev.get(k, []); report["counts"][k] = f"skip({len(data[k])})"
            if prev.get("site_updated", {}).get(k): data.setdefault("site_updated", {})[k] = prev["site_updated"][k]
            continue
        try:
            rows = fn(); log(k, len(rows), "개"); report["counts"][k] = len(rows)
            if len(prev.get(k, [])) >= 10 and len(rows) < len(prev[k]) * 0.3:
                raise RuntimeError(f"{len(prev[k])}개 → {len(rows)}개로 급감, 수집 이상으로 보고 직전 데이터 유지")
            data[k] = rows
            data.setdefault("site_updated", {})[k] = data["updated"]
        except Exception as e:
            log(k, "실패:", e); failed.append(k); report["errors"][k] = f"{type(e).__name__}: {e}"[:300]
            data[k] = prev.get(k, [])  # 실패한 곳은 직전 데이터 유지
            if prev.get("site_updated", {}).get(k): data.setdefault("site_updated", {})[k] = prev["site_updated"][k]
    # 새로 생겼거나 신청 가능으로 바뀐 강좌 표시
    sp = HERE / "state.json"
    state = json.loads(sp.read_text()) if sp.exists() else {}
    newly_ok = []
    for k in ("AK", "HD", "SS", "EM"):
        fresh = not any(s.startswith(k + ":") for s in state)  # 이 사이트 첫 수집이면 전부 '새로 열림'으로 찍지 않는다
        for r in data[k]:
            key = f"{k}:{r[8]}"; ok = bool(OK.search(str(r[6])))
            prev = state.get(key) or {}
            became_ok = (not fresh) and ok and not prev.get("ok", False)
            new_until = (TODAY + dt.timedelta(days=2)).isoformat() if became_ok else prev.get("new_until", "")
            if became_ok: newly_ok.append(r[0])
            state[key] = {"ok": ok, "first": prev.get("first", TODAY.isoformat()), "new_until": new_until}
            del r[11:]
            r.append(1 if ok and new_until >= TODAY.isoformat() else 0)
    sp.write_text(json.dumps(state, ensure_ascii=False, indent=0))
    if PUBLIC:
        for k in ("AK", "HD", "SS", "EM"):
            for r in data[k]: r[9] = ""; r[10] = ""
    (HERE / "data.json").write_text(json.dumps(data, ensure_ascii=False))
    # 이상 감지: 한 곳이 0개거나 전날보다 절반 이하로 줄면 실패로 표시(워크플로가 알 수 있게)
    warn = [k for k in ("AK", "HD", "SS", "EM") if not data[k]]
    tpl = (HERE / "template.html").read_text()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "index.html").write_text(tpl.replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False)))
    if warn: log("경고: 데이터가 비어 있는 곳", warn)
    report["run_at"] = data["updated"]; report["empty"] = warn
    (HERE / "last_run.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
    if failed or warn:
        sys.exit(1)  # 페이지는 이미 갱신됨. 워크플로를 빨간불로 만들어 깃허브 알림 메일이 오게 한다
    log("index.html 갱신 완료. 새로 신청 가능:", len(newly_ok))
    if NOTIFY and newly_ok and sys.platform == "darwin":
        msg = f"{len(newly_ok)}개 새로 신청 가능 — " + ", ".join(newly_ok[:3])
        subprocess.run(["osascript", "-e", 'on run argv\ndisplay notification (item 1 of argv) with title "문화센터"\nend run', msg])

if __name__ == "__main__":
    main()
