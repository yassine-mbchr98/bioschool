# construire_aab.py : construit l'application Android pour Google Play (fichier .aab signe), sur ce PC.
# Lance par construire_aab.bat. La premiere fois : 30 a 60 minutes (Flutter, Java et Android SDK se telechargent).
#
# La cle d'envoi (upload key) est creee UNE SEULE FOIS, hors du projet : %USERPROFILE%\BioSchool_cle\
#   - gardez une copie sur une cle USB (et le mot de passe sur papier) ;
#   - ne l'envoyez a personne, ne la mettez jamais sur GitHub ni dans un zip du site.
# Le mot de passe est tape au clavier (il ne s'affiche pas) et n'est enregistre nulle part.
# Le numero de version (versionCode) vient de la date et de l'heure : il augmente a chaque construction.
import getpass
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ICI = Path(__file__).resolve().parent
APP = ICI / "application"
WINDOWS = os.name == "nt"
DOSSIER_CLE = Path(os.environ.get("BIOSCHOOL_DOSSIER_CLE", Path.home() / "BioSchool_cle"))
CLE = DOSSIER_CLE / "bioschool-upload.jks"
ALIAS = "upload"
SORTIE = ICI / "aab"
VAR_MDP = "BIOSCHOOL_MDP_CLE"          # le mot de passe passe a keytool par l'environnement (pas en clair)


def arreter(message):
    print("\n[ERREUR] " + message)
    sys.exit(1)


def mode_developpeur():
    """Flutter a besoin des liens symboliques : sous Windows, le Mode developpeur doit etre active."""
    if not WINDOWS:
        return True
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock") as k:
            return winreg.QueryValueEx(k, "AllowDevelopmentWithoutDevLicense")[0] == 1
    except OSError:
        return False


def commande_flet():
    """flet du venv (flet-cli 1.0.5). On l'installe s'il manque."""
    if importlib.util.find_spec("flet_cli") is None:
        print("Installation de flet-cli (une seule fois)...")
        subprocess.run([sys.executable, "-m", "pip", "install", "flet-cli==1.0.5"], check=True)
    dossier = Path(sys.executable).parent
    for nom in ("flet.exe", "flet"):
        if (dossier / nom).exists():
            return str(dossier / nom)
    return shutil.which("flet") or arreter("La commande flet est introuvable dans le venv.")


def keytool():
    """keytool du Java 17 que flet build utilise (installe dans %USERPROFILE%\\java la premiere fois)."""
    from flet_cli.utils.jdk import install_jdk
    print("Verification de Java 17 (telechargement la premiere fois)...")
    java_home = install_jdk(print)
    exe = Path(java_home) / "bin" / ("keytool.exe" if WINDOWS else "keytool")
    if not exe.exists():
        arreter(f"keytool introuvable dans {java_home}.")
    return str(exe)


def demander_mot_de_passe(nouveau):
    while True:
        mdp = getpass.getpass("Mot de passe de la cle (il ne s'affiche pas pendant la frappe) : ")
        if len(mdp) < 6:
            print("Il faut au moins 6 caracteres.")
            continue
        if nouveau and getpass.getpass("Retapez le meme mot de passe : ") != mdp:
            print("Les deux mots de passe sont differents. Recommencez.")
            continue
        return mdp


def creer_cle(kt):
    print("\n=== Premiere fois : creation de la cle d'envoi Google Play ===")
    print(f"Elle sera enregistree ici : {CLE}")
    print("Choisissez un mot de passe et ECRIVEZ-LE SUR PAPIER : il sera demande a chaque construction.")
    mdp = demander_mot_de_passe(nouveau=True)
    DOSSIER_CLE.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, **{VAR_MDP: mdp})
    subprocess.run([kt, "-genkeypair", "-keystore", str(CLE), "-storetype", "PKCS12", "-alias", ALIAS,
                    "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
                    "-storepass:env", VAR_MDP, "-keypass:env", VAR_MDP,
                    "-dname", "CN=BioSchool ID, O=BioSchool ID, C=MA"], env=env, check=True)
    print("\nCle creee. COPIEZ MAINTENANT le dossier suivant sur une cle USB :")
    print(f"   {DOSSIER_CLE}")
    return mdp


def verifier_cle(kt):
    for _ in range(3):
        mdp = demander_mot_de_passe(nouveau=False)
        env = dict(os.environ, **{VAR_MDP: mdp})
        r = subprocess.run([kt, "-list", "-keystore", str(CLE), "-alias", ALIAS, "-storepass:env", VAR_MDP],
                           env=env, capture_output=True, text=True)
        if r.returncode == 0:
            return mdp
        print("Mot de passe incorrect.")
    arreter("3 essais rates. Retrouvez le mot de passe (papier) puis relancez.")


def version_app():
    texte = (APP / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r'^version\s*=\s*"([^"]+)"', texte, re.M)
    return m.group(1) if m else "1.0.0"


def main():
    print("=== BioSchool ID : construction du fichier .aab pour Google Play ===\n")
    if not (APP / "pyproject.toml").exists():
        arreter(f"Dossier application introuvable : {APP}")
    if not mode_developpeur():
        print("Windows doit etre en « Mode developpeur » (Flutter en a besoin).")
        print("La page des parametres va s'ouvrir : activez « Mode developpeur », puis relancez construire_aab.bat.")
        os.startfile("ms-settings:developers")
        arreter("Mode developpeur desactive.")
    flet = commande_flet()
    kt = keytool()
    mdp = verifier_cle(kt) if CLE.exists() else creer_cle(kt)

    version = version_app()
    maintenant = datetime.now()
    numero = int(f"{maintenant.year - 2020}{maintenant:%m%d%H%M}")      # ex. 2026-12-17 14:30 -> 612171430
    print(f"\nVersion {version}, numero {numero}. Construction en cours (ne fermez pas cette fenetre)...\n")
    env = dict(os.environ, FLET_ANDROID_SIGNING_KEY_STORE=str(CLE), FLET_ANDROID_SIGNING_KEY_ALIAS=ALIAS,
               FLET_ANDROID_SIGNING_KEY_STORE_PASSWORD=mdp, FLET_ANDROID_SIGNING_KEY_PASSWORD=mdp)
    debut = time.time()
    r = subprocess.run([flet, "build", "aab", "--build-number", str(numero), "--yes"], cwd=APP, env=env)
    if r.returncode != 0:
        arreter("La construction a echoue : lisez les messages en rouge ci-dessus (Internet ? espace disque ?).")
    produits = [p for p in (APP / "build" / "aab").glob("*.aab") if p.stat().st_mtime >= debut - 5]
    if not produits:
        arreter("Aucun fichier .aab produit dans application\\build\\aab.")
    SORTIE.mkdir(exist_ok=True)
    final = SORTIE / f"BioSchool_ID_{version}_{numero}.aab"
    shutil.copy2(max(produits, key=lambda p: p.stat().st_mtime), final)
    print("\n=== Termine ===")
    print(f"Fichier pour Google Play : {final}")
    print("Envoyez ce fichier .aab (et seulement lui) a la personne qui a le compte Play Console.")
    if WINDOWS:
        os.startfile(SORTIE)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nArrete.")
