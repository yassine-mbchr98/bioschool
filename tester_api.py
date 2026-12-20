"""كيجرب الرابط ديال جهاز البصمة بلا ESP32: كيصيفط نفس الطلب اللي كيصيفطو الجهاز."""
import json
import os
import sys
import urllib.error
import urllib.request

SERVEUR = "http://127.0.0.1:8000"
CLE = os.environ.get("BIOSCHOOL_CLE_APPAREIL", "change-me")                      # نفس CLE_APPAREIL ديال settings.py
empreinte = int(sys.argv[1]) if len(sys.argv) > 1 else 12

requete = urllib.request.Request(
    SERVEUR + "/api/pointages/",
    data=json.dumps({"empreinte_id": empreinte}).encode(),
    headers={"Content-Type": "application/json", "X-Device-Key": CLE},
    method="POST",
)
try:
    with urllib.request.urlopen(requete) as reponse:
        print(reponse.status, reponse.read().decode())
except urllib.error.HTTPError as e:
    print(e.code, e.read().decode())
except urllib.error.URLError as e:
    print("Serveur injoignable :", e.reason)
