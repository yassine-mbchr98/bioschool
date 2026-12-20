"""الدخول كيتحفظ فالتيليفون: ملي كتحلي التطبيق من جديد، كتدخلي نيشان للفضاء ديالك.
حتى عنوان الحاسوب (إلا تبدل) كيتحفظ هنا."""
import json

import flet as ft

import config

CLE = "bioschool_session"
CLE_SERVEUR = "bioschool_serveur"
_PREFERENCES = {}                       # page ← ft.SharedPreferences (كيتصاوب فـ main)


def preparer(page):
    """فـ main: الخزانة ديال التيليفون (SharedPreferences)."""
    _PREFERENCES[id(page)] = ft.SharedPreferences()


async def lire(page):
    """الحساب المحفوظ (ولا None)، وعنوان الحاسوب إلا تبدل."""
    prefs = _PREFERENCES.get(id(page))
    if prefs is None:
        return None
    try:
        serveur = await prefs.get(CLE_SERVEUR)
        if serveur:
            config.SERVEUR = serveur
        compte = json.loads(await prefs.get(CLE) or "null")
    except Exception:                   # الخزانة ما خدماتش: الدخول من جديد
        return None
    return compte if isinstance(compte, dict) and compte.get("token") and compte.get("role") else None


def sauver(page, compte):
    prefs = _PREFERENCES.get(id(page))
    if prefs is not None:
        page.run_task(prefs.set, CLE, json.dumps(compte, ensure_ascii=False))


def sauver_serveur(page, adresse):
    config.SERVEUR = adresse
    prefs = _PREFERENCES.get(id(page))
    if prefs is not None:
        page.run_task(prefs.set, CLE_SERVEUR, adresse)


def oublier(page):
    prefs = _PREFERENCES.get(id(page))
    if prefs is not None:
        page.run_task(prefs.remove, CLE)


def ouvrir(page, compte):
    """كيدخل للفضاء ديال الحساب: الإدارة، الأستاذ، ولا ولي الأمر."""
    if compte["role"] == "admin":
        from ecrans.admin import ecran_admin
        ecran_admin(page, compte)
    elif compte["role"] == "prof":
        from ecrans.prof import ecran_prof
        ecran_prof(page, compte)
    else:
        from ecrans.parent import ecran_parent
        ecran_parent(page, compte)


def deconnexion(page, texte=None):
    """كيمسح الدخول المحفوظ، وكيرجع لشاشة الدخول (texte: علاش، مثلاً التوكن سالا)."""
    oublier(page)
    page.drawer = None
    page.navigation_bar = None
    page.floating_action_button = None
    from ecrans.connexion import ecran_connexion
    ecran_connexion(page, texte)
