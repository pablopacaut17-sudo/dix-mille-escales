import subprocess, sys, json, os
print(subprocess.run([sys.executable, "-m", "pip", "install", "-q", "xlrd"], capture_output=True, text=True).stderr[-300:])
os.makedirs("/tmp/dd", exist_ok=True)
r = subprocess.run([sys.executable, "robots/robot_agglomerations.py"], env=dict(os.environ, DME_DONNEES="/tmp/dd"), capture_output=True, text=True)
print(r.stdout[-1500:], r.stderr[-1500:])
d = json.load(open("/tmp/dd/agglomerations.json"))
V = {str(v["id"]): v for v in json.load(open("data/villes.json"))}
l = sorted(((x["n"], V[g]["nom"], V[g]["pays"], V[g]["population"], x["nom"]) for g, x in d["villes"].items()), reverse=True)
for x in l[:25]: print(x)
for nom in ("Paris", "Lyon", "Oslo", "Dublin", "Stockholm", "Madrid", "Lisbonne", "Bruxelles", "Genève", "Montréal", "Marseille", "Lille", "Rotterdam", "Essen"):
    print(nom, [x for x in l if x[1] == nom])
bizarres = [x for x in l if x[0] < x[3] * 0.9]
print("agglo < ville GeoNames :", len(bizarres), bizarres[:15])
