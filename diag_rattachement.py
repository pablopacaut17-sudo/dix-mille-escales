import json, sys, os
sys.path.insert(0, "robots")
os.environ.setdefault("DME_DONNEES", "/tmp/dd")
import robot_encyclopedie as r
V = {v["slug"]: v for v in json.load(open("data/villes.json"))}
actuels = {"madrid-es": "Q116170766", "shenzhen-cn": "Q28795105", "singapour-sg": "Q49755161", "bamako-ml": "Q49755115",
           "belo-horizonte-br": "Q31859976", "salvador-br": "Q32148682", "nuremberg-de": "Q116874675", "chongqing-cn": "Q15897817",
           "malaga-es": "Q116450968", "bakou-az": "Q31900267", "medellin-co": "Q23686302", "pudong-cn": "Q49275241"}
for slug, q in actuels.items():
    v = V.get(slug) or next((x for x in V.values() if x["slug"].startswith(slug.split("-")[0])), None)
    if not v:
        print(slug, "introuvable"); continue
    m = r.meilleur_element(v, q)
    f = r.traiter(v, m) if m else None
    print(slug, v["nom"], q, "->", m, (f or {}).get("wikipedia", {}).get("titre"), (f or {}).get("altitude_m"), (f or {}).get("superficie_km2"), flush=True)
