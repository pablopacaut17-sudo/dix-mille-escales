import urllib.request, io, sys, json
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "DixMilleEscales/1.0"}), timeout=90)
        b = r.read(); print(u, "->", r.status, len(b), r.headers.get("Content-Type")); return b
    except Exception as e:
        print(u, "ERREUR", e); return None
for u in ["https://population.un.org/wup/Download/Files/WUP2018-F12-Cities_Over_300K.xls",
          "https://population.un.org/wup/assets/Download/WUP2018-F12-Cities_Over_300K.xls",
          "https://population.un.org/wup/Download/Files/WUP2018-F22-Cities_Over_300K_Annual.xls",
          "https://population.un.org/wup/Download/"]:
    b = get(u)
    if b and u.endswith(".xls"):
        import subprocess; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "xlrd"])
        import xlrd
        wb = xlrd.open_workbook(file_contents=b); sh = wb.sheet_by_index(0)
        print(sh.nrows, sh.ncols)
        for i in range(14, 22): print(sh.row_values(i)[:12], sh.row_values(i)[-8:])
        for i in range(sh.nrows):
            r = sh.row_values(i)
            if any(str(x) in ("Oslo", "Dublin", "Stockholm", "Paris", "Madrid") for x in r): print(r[:8], r[-6:])
        break
    if b and u.endswith("/"):
        import re; print(sorted(set(re.findall(r'href="([^"]+\.(?:xls|xlsx|csv|zip))"', b.decode("utf-8", "ignore"))))[:40])
q = "https://www.wikidata.org/w/api.php?action=wbgetentities&ids=Q585|Q1754|Q1761|Q90|Q2807&props=claims&format=json"
b = get(q)
if b:
    d = json.loads(b)["entities"]
    for k, e in d.items():
        l = e["claims"].get("P1082", [])
        print(k, [(s["rank"], s["mainsnak"]["datavalue"]["value"]["amount"], [x["datavalue"]["value"]["time"][:5] for x in s.get("qualifiers", {}).get("P585", [])]) for s in l][-4:])
