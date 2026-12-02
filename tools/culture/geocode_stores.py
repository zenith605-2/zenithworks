#!/usr/bin/env python3
"""stores.json 지점 → 좌표·시도·시군구 채우기.

지점이 바뀔 때만 손으로 돌린다. 매일 수집과는 무관하다.
  python3 geocode_stores.py            # 좌표 없는 지점만 (OpenStreetMap Nominatim, 1초 1건)
  KAKAO_REST_KEY=... python3 geocode_stores.py   # 카카오 REST 키가 있으면 카카오 우선
못 찾은 지점은 stores.json 에 "addr" 를 손으로 넣고 다시 돌린다.
"""
import json, os, re, sys, time
from pathlib import Path
import requests

HERE = Path(__file__).resolve().parent
P = HERE / "stores.json"
UA = {"User-Agent": "zenithworks-class-geocoder/1.0 (static site build)", "Accept-Language": "ko"}
SIDO_SHORT = {"서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구", "인천광역시": "인천", "광주광역시": "광주",
              "대전광역시": "대전", "울산광역시": "울산", "세종특별자치시": "세종", "경기도": "경기", "강원특별자치도": "강원",
              "강원도": "강원", "충청북도": "충북", "충청남도": "충남", "전북특별자치도": "전북", "전라북도": "전북",
              "전라남도": "전남", "경상북도": "경북", "경상남도": "경남", "제주특별자치도": "제주"}
SIDOS = set(SIDO_SHORT) | set(SIDO_SHORT.values())

def kakao(q):
    k = os.environ.get("KAKAO_REST_KEY")
    if not k: return None
    for kind in ("keyword", "address"):
        r = requests.get(f"https://dapi.kakao.com/v2/local/search/{kind}.json", params={"query": q, "size": 1},
                         headers={"Authorization": f"KakaoAK {k}"}, timeout=15)
        docs = r.json().get("documents") or []
        if docs:
            d = docs[0]; a = d.get("address") or {}
            parts = (a.get("address_name") or d.get("address_name") or "").split()
            sido = SIDO_SHORT.get(parts[0], parts[0]) if parts else ""
            sgg = " ".join(p for p in parts[1:3] if re.search(r"(시|군|구)$", p))
            return float(d["y"]), float(d["x"]), sido, sgg
    return None

def nominatim(q):
    time.sleep(1.1)  # 사용 정책: 초당 1건
    r = requests.get("https://nominatim.openstreetmap.org/search", params={"q": q, "format": "jsonv2", "addressdetails": 1,
                     "countrycodes": "kr", "limit": 1}, headers=UA, timeout=20)
    L = r.json() if r.status_code == 200 else []
    if not L: return None
    d = L[0]; a = d.get("address") or {}
    sido = a.get("province") or a.get("city") if (a.get("province") or a.get("city") in SIDOS) else a.get("province") or a.get("state") or ""
    sido = SIDO_SHORT.get(sido, sido); sido = "전남" if sido.startswith("전남광주") else sido
    city, gu = a.get("city") or a.get("county") or "", a.get("borough") or a.get("city_district") or a.get("suburb") or ""
    if SIDO_SHORT.get(city, city) == sido: city = ""  # 서울·부산 같은 광역시는 시 이름이 곧 시도
    sgg = " ".join(x for x in (city, gu) if x and re.search(r"(시|군|구)$", x) and not x.endswith("신도시"))
    return float(d["lat"]), float(d["lon"]), sido, sgg

def main():
    stores = json.loads(P.read_text())
    for s in stores:
        if s.get("lat") and s.get("sido"): continue
        hit = None
        for q in [s["q"], s.get("addr"), re.sub(r"\s*\d[\d-]*$", "", s.get("addr") or "")]:
            if not q: continue
            hit = kakao(q) or nominatim(q)
            if hit and hit[2]: break
        if not hit: print("못 찾음:", s["id"], s["q"], s.get("addr", "")); continue
        lat, lng, sido, sgg = hit
        s.update(lat=round(lat, 5), lng=round(lng, 5), sido=sido, sgg=sgg)
        print(s["id"], s["n"], "→", sido, sgg, flush=True)
    P.write_text(json.dumps(stores, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
