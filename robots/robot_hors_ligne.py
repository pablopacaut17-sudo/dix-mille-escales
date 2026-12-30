#!/usr/bin/env python3
"""
Robot de contrôle « application hors ligne » (30/12/2026, séance « Réparation hors ligne » ; Pablo : « Le hors ligne ne
marche pas »). Lit le résultat de robots/essai_application.mjs (même essai que Cotes & Routes : Chromium en Pixel 7 = Android,
WebKit en iPhone 13 = Safari ; 4G lente ; service worker prêt ; 3 pages ; mode avion ; page jamais vue ; application
relancée sans réseau ; ouverture courte de 25 s) et l'enregistre comme les autres robots de contrôle (branche « controles »,
dossier controles/hors-ligne/, issue s'il y a une panne).
  python3 robots/robot_hors_ligne.py /tmp/application.json
"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import controles_commun as cc

E_ = json.load(open(sys.argv[1], encoding="utf-8"))
R = cc.Rapport("hors-ligne", "Application hors ligne (Android et iPhone, 4G lente)")
for r in E_.get("resultats", []):
    nav = r.get("navigateur", "?")
    sw = r.get("service_worker") or {}
    R.compter("navigateurs")
    R.compter("pages essayées", len(r.get("etapes", [])) + 1)
    R.notes.append(f"{nav} : contrôle {sw.get('controle_s')} s, prêt {sw.get('pret_s')} s, {sw.get('fichiers')} fichiers gardés "
                   f"({sw.get('poids_ko')} Ko), voyant « {sw.get('voyant', '')} » ; hors ligne : « {r.get('voyant_hors_ligne', '')} »")
    for t in r.get("problemes", []):
        g = "a_corriger" if ("liste" in t or "voyant" in t) else "grave"
        R.probleme(g, "hors ligne", nav, t)
cc.enregistrer(R)
cc.issue(R, seuil=("grave",))
print(R.markdown())
