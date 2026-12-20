"""v7: «فتح الباب» عن بعد (الأستاذ والإدارة)، بحال البطاقة ديال الموقع. الجهاز (ESP32) كيسول الموقع كل 2 ثواني،
والقفل كيتحل 5 ثواني. الأستاذ خاصو يكون دخل من الباب اليوم."""
import threading
import time

import flet as ft

import api
from ecrans.commun import GRIS, ORANGE, VERT, carte, etiquette, info, ltr, titre

ETATS = {"ouverte": ("فُتح", VERT), "attente": ("في الانتظار", ORANGE), "expiree": ("لم يصل الأمر", GRIS)}


def carte_porte(e, p):
    """p = {autorise, raison, en_ligne, historique (الإدارة)} من الـ API."""
    if not p:
        return ft.Container()
    lignes = [titre("فتح الباب", ft.Icons.DOOR_FRONT_DOOR,
                    etiquette("الباب متصل" if p["en_ligne"] else "الباب غير متصل الآن", VERT if p["en_ligne"] else GRIS))]
    if p["autorise"]:
        lignes += [ft.FilledButton(content="فتح الباب", icon=ft.Icons.LOCK_OPEN, style=ft.ButtonStyle(bgcolor=VERT),
                                   on_click=lambda ev: demander(e)),
                   ft.Text("يُفتح القفل 5 ثوانٍ. يُسجَّل اسمك في سجل الباب.", size=12, color=ft.Colors.GREY_700)]
    else:
        lignes.append(info(ft.Icons.INFO_OUTLINE, p["raison"], GRIS))
    if p.get("historique"):
        lignes.append(ft.Text("آخر عمليات الفتح عن بعد", size=13, color=ft.Colors.GREY_700))
        for h in p["historique"]:
            texte, couleur = ETATS.get(h["etat"], ETATS["expiree"])
            lignes.append(ft.Row([ft.Text(f"{h['nom']} ({h['source']})", expand=True, size=13),
                                  ft.Text(ltr(h["quand"]), size=12, color=ft.Colors.GREY_700),
                                  etiquette(texte, couleur)]))
    return carte(*lignes)


def demander(e):
    e.confirmer("فتح الباب؟", "سيُفتح القفل 5 ثوانٍ.", lambda: ouvrir(e), "فتح", VERT)


def ouvrir(e):
    r = e.appel(api.porte_ouvrir)
    if r is None:
        return
    e.message(r["message"])

    def suivre():                     # كنتبعو الأمر حتى يحل الجهاز الباب (12 ثانية على الأكثر)
        etat = "attente"
        for _ in range(12):
            time.sleep(1)
            if not e.actif:
                return
            try:
                etat = api.porte_etat(e.token, r["id"])["etat"]
            except api.ErreurApi:
                continue
            if etat != "attente":
                break
        if etat == "ouverte":
            e.succes("تم فتح الباب.")
        else:
            e.erreur("لم يستلم الباب الأمر: تأكد أن الجهاز متصل بالشبكة.")
        e.recharger()

    threading.Thread(target=suivre, daemon=True).start()
