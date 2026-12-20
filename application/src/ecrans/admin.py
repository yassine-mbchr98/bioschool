"""فضاء الإدارة: القائمة (نفس الصفحات ديال الموقع)، لوحة التحكم، وطلبات الباب.
الصفحات الأخرى فـ admin_eleves.py، admin_ecole.py، admin_porte.py و admin_suivi.py."""
import time

import flet as ft

import api
from config import INTERVALLE
from ecrans import admin_comptes, admin_ecole, admin_eleves, admin_porte, admin_procedure, admin_suivi
from ecrans.porte import carte_porte
from ecrans.commun import (BLEU, BLEU_NUIT, ORANGE, ROUGE, VERT, Espace, barre_taux, boutons_decision, carte,
                           carte_demande, choisir_date, date_iso, date_lisible, etiquette, kpi, ltr, titre, vide)


# ---------------------------------------------------------------- لوحة التحكم
def decider_porte(e, d, decision):
    """السماح (الباب كيتحل) ولا الرفض، بحال الموقع."""
    if e.appel(api.decider, d["id"], decision) is not None:
        e.message(f"{d['eleve']}: " + ("تم السماح بالدخول، الباب يُفتح." if decision == "accepter"
                                       else "تم الرفض، الباب يبقى مغلقاً."), VERT if decision == "accepter" else ROUGE)
        e.recharger()


def tableau(e):
    t = e.appel(api.tableau)
    if t is None:
        e.afficher("لوحة التحكم", [vide("تعذر تحميل لوحة التحكم.")], actions=e.boutons())
        return
    attente = [carte_demande(d, boutons_decision(lambda d=d: decider_porte(e, d, "accepter"),
                                                 lambda d=d: decider_porte(e, d, "refuser"), "السماح", "رفض"))
               for d in t["attente"]] or [vide("لا أحد ينتظر أمام الباب.", ft.Icons.DOOR_FRONT_DOOR)]
    derniers = [ft.Row([ft.Text(ltr(p["heure"]), width=48, color=ft.Colors.GREY_700),
                        ft.Column([ft.Text(p["eleve"], weight=ft.FontWeight.W_600),
                                   ft.Text(p["classe"], size=12, color=ft.Colors.GREY_700)], spacing=0, expand=True),
                        etiquette(f"متأخر {p['retard']} د" if p["retard"] else "في الوقت",
                                  ORANGE if p["retard"] else VERT)])
                for p in t["derniers"]] or [vide("لم يُسجَّل أي دخول اليوم.", ft.Icons.FINGERPRINT)]
    bloques = [ft.Row([ft.Column([ft.Text(b["nom"], weight=ft.FontWeight.W_600),
                                  ft.Text(f"{b['classe']} | {b['absences']} ساعات غياب", size=12,
                                          color=ft.Colors.GREY_700)], spacing=0, expand=True),
                       ft.OutlinedButton(content="السماح", icon=ft.Icons.LOCK_OPEN,
                                         on_click=lambda ev, b=b: debloquer(e, b))])
               for b in t["bloques"]] or [vide("لا يوجد أي تلميذ ممنوع.", ft.Icons.VERIFIED_USER)]
    e.afficher("لوحة التحكم", [
        ft.Text(f"مرحباً {e.compte['nom']} · {t['date']}", size=15),
        ft.ResponsiveRow([kpi(t["presents"], "الحاضرون", ft.Icons.HOW_TO_REG, VERT),
                          kpi(t["absents"], "الغائبون", ft.Icons.PERSON_REMOVE, ROUGE),
                          kpi(t["retards"], "المتأخرون", ft.Icons.ALARM, ORANGE),
                          kpi(t["nb_bloques"], "الممنوعون (3 ساعات غياب)", ft.Icons.BLOCK, BLEU_NUIT)],
                         spacing=10, run_spacing=10),
        carte_porte(e, t.get("porte")),
        ft.Row([ft.FilledButton(content="إضافة تلميذ", icon=ft.Icons.PERSON_ADD,
                                on_click=lambda ev: admin_eleves.formulaire_eleve(e, retour=lambda: e.aller("tableau"))),
                ft.OutlinedButton(content="استيراد من مسار", icon=ft.Icons.UPLOAD_FILE,
                                  on_click=lambda ev: admin_eleves.importer(e, retour=lambda: e.aller("tableau")))],
               wrap=True, spacing=10),
        carte(titre("أمام الباب الآن", ft.Icons.DOOR_FRONT_DOOR,
                    ft.TextButton(content="كل الطلبات", on_click=lambda ev: e.aller("demandes"))), *attente),
        carte(titre("آخر عمليات الدخول", ft.Icons.FINGERPRINT,
                    ft.TextButton(content="سجل الدخول", on_click=lambda ev: e.aller("pointages"))), *derniers),
        carte(titre("نسبة الغياب حسب القسم (آخر 30 يوماً)", ft.Icons.BAR_CHART),
              *[barre_taux(g["classe"], g["taux"]) for g in t["graphe"]]),
        carte(titre("ممنوعون من الدخول", ft.Icons.BLOCK,
                    ft.TextButton(content="الكل", on_click=lambda ev: e.aller("eleves", bloques=True))), *bloques),
    ], actions=e.boutons())


def debloquer(e, b):
    def oui():
        r = e.appel(api.debloquer, b["id"])
        if r:
            e.succes(r["message"])
            e.recharger()

    e.confirmer("السماح بالدخول", f"{b['nom']}: الغياب يُحسب من جديد ابتداءً من اليوم.", oui, "السماح", VERT)


# ---------------------------------------------------------------- طلبات الباب
def demandes(e, statut="en_attente", jour=""):
    r = e.appel(api.demandes, statut, jour)
    if r is None:
        e.afficher("طلبات الباب", [vide("تعذر تحميل الطلبات.")], actions=e.boutons())
        return
    nb = r["nb"]
    choix = ft.SegmentedButton(
        segments=[ft.Segment(value="en_attente", label=ft.Text(f"في الانتظار ({nb['en_attente']})")),
                  ft.Segment(value="accepte", label=ft.Text(f"مقبول ({nb['accepte']})")),
                  ft.Segment(value="refuse", label=ft.Text(f"مرفوض ({nb['refuse']})")),
                  ft.Segment(value="tous", label=ft.Text("الكل"))],
        selected=[statut or "tous"], show_selected_icon=False,
        style=ft.ButtonStyle(padding=ft.Padding.symmetric(horizontal=8)),
        on_change=lambda ev: e.aller("demandes", statut="" if ev.control.selected[0] == "tous" else ev.control.selected[0],
                                     jour=jour))
    jour_r = r["date"]
    ligne_date = ft.Row([
        ft.Icon(icon=ft.Icons.CALENDAR_TODAY, color=BLEU, size=20),
        ft.Text("اليوم" if not jour else date_lisible(jour_r), weight=ft.FontWeight.BOLD, expand=True),
        ft.TextButton(content="تغيير اليوم", on_click=lambda ev: choisir_date(
            e.page, jour_r, lambda d: e.aller("demandes", statut=statut, jour=date_iso(d)))),
    ])
    if jour:
        ligne_date.controls.append(ft.TextButton(content="اليوم", on_click=lambda ev: e.aller("demandes", statut=statut)))
    cartes = [carte_demande(d, boutons_decision(lambda d=d: decider_porte(e, d, "accepter"),
                                                lambda d=d: decider_porte(e, d, "refuser"), "السماح", "رفض")
                            if d["statut"] == "en_attente" else None) for d in r["demandes"]]
    e.afficher("طلبات الباب", [ligne_date, ft.Row([choix], scroll=ft.ScrollMode.AUTO),
                               *(cartes or [vide("لا توجد أي طلبات هنا.", ft.Icons.DOOR_FRONT_DOOR)])],
               actions=e.boutons())


# ---------------------------------------------------------------- القائمة
SECTIONS = [  # (المفتاح، الاسم، الأيقونة، الأيقونة ملي مختارة، الصفحة)
    ("tableau", "لوحة التحكم", ft.Icons.DASHBOARD_OUTLINED, ft.Icons.DASHBOARD, tableau),
    ("demandes", "طلبات الباب", ft.Icons.DOOR_FRONT_DOOR_OUTLINED, ft.Icons.DOOR_FRONT_DOOR, demandes),
    ("eleves", "التلاميذ", ft.Icons.PEOPLE_OUTLINE, ft.Icons.PEOPLE, admin_eleves.eleves),
    ("classes", "الأقسام", ft.Icons.CLASS_OUTLINED, ft.Icons.CLASS_, admin_eleves.classes),
    ("profs", "الأساتذة", ft.Icons.BADGE_OUTLINED, ft.Icons.BADGE, admin_ecole.profs),
    ("visages", "التعرف بالوجه", ft.Icons.FACE_OUTLINED, ft.Icons.FACE, admin_porte.visages),
    ("codes", "الرموز السرية", ft.Icons.KEY_OUTLINED, ft.Icons.KEY, admin_porte.codes),
    ("identifiants", "حسابات الدخول", ft.Icons.PASSWORD_OUTLINED, ft.Icons.PASSWORD, admin_comptes.identifiants),
    ("emploi", "استعمال الزمن", ft.Icons.CALENDAR_MONTH_OUTLINED, ft.Icons.CALENDAR_MONTH, admin_ecole.emploi),
    ("parents", "أولياء الأمور", ft.Icons.FAMILY_RESTROOM_OUTLINED, ft.Icons.FAMILY_RESTROOM, admin_ecole.parents),
    ("pointages", "سجل الدخول", ft.Icons.FINGERPRINT, ft.Icons.FINGERPRINT, admin_suivi.pointages),
    ("statistiques", "الإحصائيات", ft.Icons.INSIGHTS_OUTLINED, ft.Icons.INSIGHTS, admin_suivi.statistiques),
    ("rapports", "التقارير", ft.Icons.BAR_CHART_OUTLINED, ft.Icons.BAR_CHART, admin_suivi.rapports),
    ("justificatifs", "المبررات", ft.Icons.DESCRIPTION_OUTLINED, ft.Icons.DESCRIPTION, admin_suivi.justificatifs),
    ("procedure", "مسطرة الغياب", ft.Icons.FACT_CHECK_OUTLINED, ft.Icons.FACT_CHECK, admin_procedure.procedure),
    ("absences_profs", "غياب الأساتذة", ft.Icons.PERSON_OFF_OUTLINED, ft.Icons.PERSON_OFF, admin_suivi.absences_profs),
    ("presence_profs", "حضور الأساتذة", ft.Icons.HOW_TO_REG_OUTLINED, ft.Icons.HOW_TO_REG, admin_ecole.presence_profs),
    ("vacances", "العطل", ft.Icons.BEACH_ACCESS_OUTLINED, ft.Icons.BEACH_ACCESS, admin_ecole.vacances),
]
BADGES = {"demandes": "demandes", "justificatifs": "justificatifs", "absences_profs": "absences_profs",
          "procedure": "mesures", "presence_profs": "profs"}


def ecran_admin(page: ft.Page, compte):
    e = Espace(page, compte)
    e.compteurs = {"demandes": 0, "justificatifs": 0, "absences_profs": 0, "mesures": 0, "profs": 0}
    e.section, e.params = "tableau", {}
    vues = set()                          # الطلبات ديال الباب اللي سبق ليهم إشعار
    vues_profs = set()                    # الأساتذة اللي ما جاوش (اللي سبق ليهم إشعار)

    def destinations():
        liste = []
        for cle, nom, icone, icone_choisie, _f in SECTIONS:
            n = e.compteurs.get(BADGES.get(cle, ""), 0)
            badge = ft.Badge(label=str(n), bgcolor=ROUGE) if n else None
            liste.append(ft.NavigationDrawerDestination(label=nom, icon=ft.Icon(icon=icone, badge=badge),
                                                        selected_icon=ft.Icon(icon=icone_choisie, badge=badge)))
        return liste

    entete = ft.Container(
        content=ft.Row([ft.Image(src="icon.png", width=46, height=46),
                        ft.Column([ft.Text("BioSchool ID", size=18, weight=ft.FontWeight.BOLD),
                                   ft.Text(f"{compte['nom']} · الإدارة", size=13, color=ft.Colors.GREY_700)],
                                  spacing=0, expand=True)], spacing=12),
        padding=ft.Padding.only(left=20, right=20, top=24, bottom=12))

    async def changer(ev):
        await page.close_drawer()
        aller(SECTIONS[ev.control.selected_index][0])

    async def ouvrir_menu(ev):
        await page.show_drawer()

    tiroir = ft.NavigationDrawer(controls=[entete, ft.Divider(), *destinations()], selected_index=0, on_change=changer)

    def aller(cle, **params):
        """كيحل صفحة من القائمة (params: الفلتر، القسم...)."""
        e.section, e.params = cle, params
        tiroir.selected_index = [s[0] for s in SECTIONS].index(cle)
        dict((s[0], s[4]) for s in SECTIONS)[cle](e, **params)

    def actualiser_badges():
        tiroir.controls = [entete, ft.Divider(), *destinations()]
        page.update()

    def surveiller():
        """كل 10 ثواني: واش كاين شي واحد جديد قدام الباب؟ والعدادات ديال القائمة."""
        while e.actif:
            time.sleep(INTERVALLE)
            if not e.actif:
                break
            try:
                k = api.compteurs(e.token)
            except api.ErreurApi:
                continue
            if not e.actif:
                break
            nouvelles = [d for d in k["demandes"] if d["id"] not in vues]
            vues.update(d["id"] for d in k["demandes"])
            profs = k.get("profs", [])
            absents = [a for a in profs if a["id"] not in vues_profs]
            vues_profs.update(a["id"] for a in profs)
            nouveaux = compter(k)
            if nouveaux != e.compteurs:
                e.compteurs = nouveaux
                actualiser_badges()
            if absents and not nouvelles:
                a = absents[0]
                texte = f"الأستاذ(ة) {a['prof']} لم يحضر لحصة {a['matiere']} ({ltr(a['debut'] + '–' + a['fin'])}) مع {a['classe']}."
                if a.get("arrive"):
                    texte += f" وصل على الساعة {ltr(a['arrive'])}."
                page.show_dialog(ft.SnackBar(content=ft.Text(texte, color=ft.Colors.WHITE), bgcolor=ROUGE, duration=10000,
                                             action="عرض", on_action=lambda ev: aller("presence_profs")))
            if nouvelles:
                d = nouvelles[0]
                sujet = "ممنوع (الغياب)" if d.get("type") == "absences" else f"متأخر {d['minutes_retard']} دقيقة"
                page.show_dialog(ft.SnackBar(content=ft.Text(f"أمام الباب: {d['eleve']} ({d['classe']})، {sujet}",
                                                             color=ft.Colors.WHITE),
                                             bgcolor=ORANGE, duration=8000, action="عرض",
                                             on_action=lambda ev: aller("demandes")))
                if e.section in ("tableau", "demandes") and not e.sous_ecran:
                    e.recharger()

    def compter(k):
        return {"demandes": len(k["demandes"]), "justificatifs": k["justificatifs"],
                "absences_profs": k["absences_profs"], "mesures": k.get("mesures", 0), "profs": len(k.get("profs", []))}

    def compteur(cle, n):
        """شاشة عندها الرقم الجديد (مثلاً مسطرة الغياب بعد «تم»): العدد ديال القائمة كيتبدل دغيا."""
        if e.compteurs.get(cle) != n:
            e.compteurs = {**e.compteurs, cle: n}
            actualiser_badges()

    def vu_profs():
        """شاشة حضور الأساتذة تحلات: الإشعارات ديال اليوم تشافو (بحال الموقع)."""
        if e.compteurs.get("profs"):
            e.compteurs = {**e.compteurs, "profs": 0}
            actualiser_badges()

    e.menu = ouvrir_menu
    e.aller = aller
    e.vu_profs = vu_profs
    e.compteur = compteur
    e.recharger = lambda: aller(e.section, **e.params)
    try:                                  # الطلبات اللي كاينين دابا: بلا إشعار
        k = api.compteurs(e.token)
        vues.update(d["id"] for d in k["demandes"])
        vues_profs.update(a["id"] for a in k.get("profs", []))
        e.compteurs = compter(k)
        tiroir.controls = [entete, ft.Divider(), *destinations()]
    except api.ErreurApi as erreur:
        if erreur.expire:
            e.quitter(str(erreur))
            return
    page.drawer = tiroir
    page.navigation_bar = None
    aller("tableau")
    page.run_thread(surveiller)
