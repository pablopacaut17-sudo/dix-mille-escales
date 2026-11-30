import urllib.request, json, sys, subprocess, re, io
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "DixMilleEscales/1.0"}), timeout=120)
        b = r.read(); print(u, "->", r.status, len(b), r.headers.get("Content-Type")); return b
    except Exception as e:
        print(u, "ERREUR", e); return None
print(subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--user", "--break-system-packages", "xlrd", "openpyxl"], capture_output=True, text=True).stderr[-500:]); import site, importlib; sys.path.append(site.getusersitepackages()); importlib.invalidate_caches()
d = json.loads(get("https://zenodo.org/api/records/10475196"))
print(d["metadata"]["title"], d["metadata"].get("license"))
for f in d["files"]:
    print(f["key"], f["size"], f["links"]["self"])
    b = get(f["links"]["self"])
    if not b: continue
    if f["key"].endswith(".xls"):
        import xlrd; sh = xlrd.open_workbook(file_contents=b).sheet_by_index(0); rows = [sh.row_values(i) for i in range(sh.nrows)]
    elif f["key"].endswith(".xlsx"):
        import openpyxl; wb = openpyxl.load_workbook(io.BytesIO(b), read_only=True); rows = [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
    elif f["key"].endswith(".csv"):
        import csv; rows = list(csv.reader(io.StringIO(b.decode("utf-8", "ignore"))))
    else:
        continue
    print("lignes", len(rows))
    for r in rows[10:20]: print(r[:9], r[-12:])
    for r in rows:
        if any(str(x) in ("Oslo", "Dublin", "Stockholm", "Paris", "Madrid", "Lyon") for x in r): print(r[:9], r[-12:])
b = get("https://www.un.org/development/desa/pd/content/world-urbanization-prospects-2025-dataset")
if b: print([x for x in sorted(set(re.findall(r'href="([^"]+)"', b.decode("utf-8", "ignore")))) if re.search(r"(xls|csv|zip|download|data)", x, re.I)][:80])
