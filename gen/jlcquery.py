"""Ask JLCPCB's parts search what it knows about LCSC codes.

    python3 gen/jlcquery.py status <bom.csv>          # each BOM line: basic/extended, stock, price
    python3 gen/jlcquery.py search "<keyword>" [base|expanded|all] [N]

Prints one line per part.  Results are cached in build/jlc_cache.json so a
re-run does not hit the API again; delete the file to refresh.
"""
import csv
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
CACHE = os.path.join(PROJ, "build", "jlc_cache.json")
URL = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList"


def query(keyword, libtype="", n=10):
    body = {"currentPage": 1, "pageSize": n, "searchSource": "search",
            "componentAttributes": [], "componentBrand": "",
            "componentLibraryType": libtype, "componentSpecification": "",
            "firstSortName": "", "secondSortName": "", "keyword": keyword}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    return (d.get("data") or {}).get("componentPageInfo", {}).get("list") or []


def brief(c):
    prices = c.get("componentPrices") or []
    p1 = prices[0]["productPrice"] if prices else None
    return {"code": c.get("componentCode"), "type": c.get("componentLibraryType"),
            "stock": c.get("stockCount"), "price": p1,
            "mpn": c.get("componentModelEn"), "brand": c.get("componentBrandEn"),
            "pkg": c.get("componentSpecificationEn"),
            "name": c.get("erpComponentName"),
            "desc": (c.get("describe") or "")[:90]}


def load_cache():
    try:
        return json.load(open(CACHE))
    except Exception:
        return {}


def main():
    cmd = sys.argv[1]
    cache = load_cache()
    if cmd == "status":
        rows = list(csv.DictReader(open(sys.argv[2])))
        for row in rows:
            code = row["LCSC Part #"].strip()
            if not code:
                continue
            if code not in cache:
                hits = [brief(c) for c in query(code)]
                cache[code] = next((h for h in hits if h["code"] == code), None)
                time.sleep(0.3)
            h = cache[code]
            refs = row["Designator"].split(",")
            if h is None:
                print("%-10s %-4d %-14s NOT FOUND" % (code, len(refs), row["Comment"][:14]))
                continue
            print("%-10s %-4d %-14s %-9s stock %-9s $%-8s %s %s" % (
                code, len(refs), row["Comment"][:14], h["type"], h["stock"],
                h["price"], h["mpn"], h["pkg"]))
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        json.dump(cache, open(CACHE, "w"), indent=1)
    elif cmd == "search":
        kw = sys.argv[2]
        lib = sys.argv[3] if len(sys.argv) > 3 else "base"
        lib = "" if lib == "all" else lib
        n = int(sys.argv[4]) if len(sys.argv) > 4 else 10
        for h in (brief(c) for c in query(kw, lib, n)):
            print("%-10s %-9s stock %-9s $%-8s %-24s %-14s %-16s %s" % (
                h["code"], h["type"], h["stock"], h["price"], (h["mpn"] or "")[:24],
                (h["brand"] or "")[:14], (h["pkg"] or "")[:16], h["name"] or ""))


if __name__ == "__main__":
    main()
