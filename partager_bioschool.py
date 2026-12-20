# partager_bioschool.py : partage le site et l'application par Internet, avec 2 liens Cloudflare temporaires.
# Lance par partager_bioschool.bat. Ne pas lancer en meme temps que lancer_bioschool.bat (memes ports).
# Les liens changent a chaque lancement. Le PC doit rester allume, et la fenetre ouverte.
import os
import re
import signal
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ICI = Path(__file__).resolve().parent
WINDOWS = os.name == "nt"
CLOUDFLARED = Path(os.environ.get("BIOSCHOOL_CLOUDFLARED", ICI / ("cloudflared.exe" if WINDOWS else "cloudflared")))
URL_CLOUDFLARED = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
MOTIF = re.compile(r"https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com")
NOUVELLE_FENETRE = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
processus = []


def telecharger_cloudflared():
    if CLOUDFLARED.exists():
        return
    if not WINDOWS:
        sys.exit(f"cloudflared introuvable : {CLOUDFLARED}")
    print("Telechargement de cloudflared (une seule fois)...")
    try:
        urllib.request.urlretrieve(URL_CLOUDFLARED, CLOUDFLARED)
    except OSError as e:
        sys.exit(f"Echec du telechargement de cloudflared ({e}). Verifiez Internet.")


def lancer(cmd, cwd, env):
    """programme dans sa propre fenetre (on voit ses messages)"""
    p = subprocess.Popen(cmd, cwd=cwd, env=env, creationflags=NOUVELLE_FENETRE, start_new_session=not WINDOWS)
    processus.append(p)
    return p


def lien_tunnel(port, attente=60):
    """lance un tunnel vers localhost:port et renvoie son lien https://....trycloudflare.com"""
    p = subprocess.Popen([str(CLOUDFLARED), "tunnel", "--no-autoupdate", "--url", f"http://localhost:{port}"],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                         start_new_session=not WINDOWS)
    processus.append(p)
    trouve = []

    def lire():                               # lit tout, sinon cloudflared se bloque quand le tuyau est plein
        for ligne in p.stdout:
            m = MOTIF.search(ligne)
            if m and not trouve:
                trouve.append(m.group(0))

    threading.Thread(target=lire, daemon=True).start()
    fin = time.time() + attente
    while time.time() < fin:
        if trouve:
            return trouve[0]
        if p.poll() is not None:
            break
        time.sleep(0.3)
    arreter()
    sys.exit(f"Pas de lien pour le port {port} : verifiez la connexion Internet, puis relancez.")


def arreter():
    for p in processus:
        if p.poll() is None:
            if WINDOWS:                       # ferme aussi les programmes lances par lui
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
            else:
                try:
                    os.killpg(p.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass


def main():
    telecharger_cloudflared()
    env = dict(os.environ,
               BIOSCHOOL_DEBUG="0",                                   # pas de pages d'erreur detaillees sur Internet
               BIOSCHOOL_ORIGINES="https://*.trycloudflare.com",      # connexion (CSRF) par le lien https
               PYTHONIOENCODING="utf-8")
    python = sys.executable
    lancer([python, "manage.py", "runserver", "0.0.0.0:8000", "--noreload", "--insecure"], ICI, env)
    print("Creation du lien du site...")
    site = lien_tunnel(8000)

    flet = Path(python).with_name("flet.exe" if WINDOWS else "flet")
    env_app = dict(env, BIOSCHOOL_SERVEUR=site)                       # l'application passe par le lien du site
    lancer([str(flet), "run", "--web", "--host", "*", "--port", "8550", "src/main.py"], ICI / "application", env_app)
    print("Creation du lien de l'application...")
    app = lien_tunnel(8550)

    (ICI / "liens_partage.txt").write_text(f"Site : {site}\nApplication : {app}\n", encoding="utf-8")
    print()
    print("  Liens a envoyer (ils marchent depuis n'importe quel reseau) :")
    print(f"    Site         : {site}")
    print(f"    Application  : {app}")
    print()
    print("  Les liens sont aussi dans liens_partage.txt.")
    print("  Attendez 20 a 30 secondes avant de les ouvrir la premiere fois.")
    print("  Ils changent a chaque lancement. Le PC doit rester allume.")
    print()
    time.sleep(8)
    webbrowser.open(site)
    try:
        input("  Appuyez sur Entree pour arreter le partage...")
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        arreter()
        print("Partage arrete.")


if __name__ == "__main__":
    main()
