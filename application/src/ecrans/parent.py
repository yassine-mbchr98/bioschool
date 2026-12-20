"""فضاء ولي الأمر (نفس الحساب ديال الموقع): الأبناء، الإشعارات، استعمال الزمن، إرسال المبرر، والمساعد."""
import asyncio
import time

import flet as ft

import api
from config import INTERVALLE
from ecrans.commun import (BLEU, ETATS_JOUR, GRIS, ORANGE, ROUGE, STATUTS, VERT, Espace, Formulaire, avatar, carte,
                           cartes_vacances, choisir_fichier, etiquette, info, ltr, ouvrir_lien, pastille, titre, vide)

STYLES = {   # نوع الإشعار → (الأيقونة، اللون) بحال الموقع
    "absence": (ft.Icons.PERSON_REMOVE, ROUGE),
    "justificatif": (ft.Icons.WARNING_AMBER, ROUGE),
    "justif_accepte": (ft.Icons.CHECK_CIRCLE, VERT),
    "justif_refuse": (ft.Icons.CANCEL, ORANGE),
    "prof_absent": (ft.Icons.PERSON_OFF, BLEU),
    "prof_non_arrive": (ft.Icons.NO_ACCOUNTS, ORANGE),
    "entree": (ft.Icons.DOOR_FRONT_DOOR, VERT),
    "retard": (ft.Icons.ALARM, ORANGE),
    "bloque": (ft.Icons.BLOCK, ROUGE),
    "avertissement": (ft.Icons.WARNING_AMBER, ORANGE),
    "entree_refusee": (ft.Icons.DOOR_BACK_DOOR, ROUGE),
    "mesure_absence": (ft.Icons.FACT_CHECK, ROUGE),            # مسطرة الغياب (يوم، يومين، أسبوع...)
}
QUESTIONS = ["شحال من ساعة غاب ولدي؟", "كيفاش نصيفط مبرر؟", "استعمال الزمن ديال غدا", "علاش الباب ما تحلش؟"]


def ecran_parent(page: ft.Page, compte):
    e = Espace(page, compte)
    e.non_lues, e.onglet = 0, 0

    def destinations():
        badge = ft.Badge(label=str(e.non_lues), bgcolor=ROUGE) if e.non_lues else None
        return [ft.NavigationBarDestination(icon=ft.Icons.FAMILY_RESTROOM_OUTLINED, selected_icon=ft.Icons.FAMILY_RESTROOM,
                                            label="أبنائي"),
                ft.NavigationBarDestination(icon=ft.Icon(icon=ft.Icons.NOTIFICATIONS_OUTLINED, badge=badge),
                                            selected_icon=ft.Icon(icon=ft.Icons.NOTIFICATIONS, badge=badge),
                                            label="الإشعارات"),
                ft.NavigationBarDestination(icon=ft.Icons.SMART_TOY_OUTLINED, selected_icon=ft.Icons.SMART_TOY,
                                            label="المساعد")]

    barre_bas = ft.NavigationBar(destinations=destinations(), selected_index=0,
                                 on_change=lambda ev: aller(ev.control.selected_index))

    def aller(onglet):
        barre_bas.selected_index = e.onglet = onglet
        (accueil, notifications, assistant)[onglet](e)

    def badge(n):
        if n != e.non_lues:
            e.non_lues = n
            barre_bas.destinations = destinations()
            page.update()

    def surveiller():
        """كل 10 ثواني: واش كاين إشعار جديد (دخل، تأخر، ممنوع...)؟"""
        while e.actif:
            time.sleep(INTERVALLE)
            if not e.actif:
                break
            try:
                n = api.compteurs(e.token)["notifications"]
            except api.ErreurApi:
                continue
            if n > e.non_lues and e.actif:
                page.show_dialog(ft.SnackBar(content=ft.Text("إشعار جديد من المؤسسة.", color=ft.Colors.WHITE), bgcolor=BLEU,
                                             duration=8000, action="عرض", on_action=lambda ev: aller(1)))
                if e.onglet == 0 and not e.sous_ecran:
                    e.recharger()
            badge(n)

    e.aller, e.badge = aller, badge
    e.recharger = lambda: aller(e.onglet)
    page.drawer = None
    page.navigation_bar = barre_bas
    aller(0)
    page.run_thread(surveiller)


# ---------------------------------------------------------------- أبنائي
def _absences(x):
    if x["bloque"]:
        return etiquette(f"ممنوع: {x['absences']} ساعات غياب", ROUGE)
    return etiquette(f"ساعات الغياب الحالية: {x['absences']}", ROUGE if x["absences"] else VERT)


def accueil(e):
    r = e.appel(api.parent_accueil)
    if r is None:
        e.afficher("أبنائي", [vide("تعذر تحميل الصفحة.")], actions=e.boutons())
        return
    e.badge(r["non_lues"])
    alertes = [carte(
        info(ft.Icons.BLOCK, f"{x['nom']}: بلغ {x['absences']} ساعات غياب. لن يُفتح له الباب حتى ترسل مبرراً وتقبله الإدارة.",
             ROUGE, gras=True),
        ft.Row([ft.FilledButton(content="إرسال مبرر", icon=ft.Icons.UPLOAD_FILE, style=ft.ButtonStyle(bgcolor=ROUGE),
                                on_click=lambda ev, x=x: ecran_enfant(e, x["id"], "mobarrir"))]),
        couleur=ft.Colors.RED_50) for x in r["enfants"] if x["justificatif"]]
    cartes = []
    for x in r["enfants"]:
        texte, couleur = ETATS_JOUR.get(x["aujourdhui"], ("", GRIS))
        cartes.append(carte(
            ft.Row([avatar(x["prenom"]), ft.Column([ft.Text(x["nom"], size=17, weight=ft.FontWeight.BOLD),
                                                    ft.Text(x["classe"], color=ft.Colors.GREY_700)], spacing=0,
                                                   expand=True),
                    ft.Icon(icon=ft.Icons.CHEVRON_LEFT, color=ft.Colors.GREY_500)]),
            ft.Row([etiquette(texte, couleur), _absences(x), etiquette(f"منذ بداية السنة: {x['annee']}", GRIS)],
                   wrap=True, run_spacing=6),
            ft.Row([ft.TextButton(content="التفاصيل", icon=ft.Icons.CHEVRON_LEFT,
                                  on_click=lambda ev, x=x: ecran_enfant(e, x["id"])),
                    ft.TextButton(content="استعمال الزمن", icon=ft.Icons.CALENDAR_MONTH,
                                  on_click=lambda ev, x=x: ecran_enfant(e, x["id"], "emploi"))], wrap=True),
            on_click=lambda ev, x=x: ecran_enfant(e, x["id"])))
    e.afficher("أبنائي", [
        ft.Text(f"مرحباً {r['nom']}", size=16, weight=ft.FontWeight.W_600),
        *alertes,
        *(cartes or [vide("لا يوجد أي تلميذ مرتبط بحسابك. تواصل مع الإدارة.", ft.Icons.FAMILY_RESTROOM)]),
        *cartes_vacances(r.get("vacances")),
    ], actions=e.boutons())


def ecran_enfant(e, id_eleve, section="", retour=None):
    """تلميذ واحد: المبرر، استعمال الزمن، أيام الغياب، والمبررات المرسلة (بحال صفحة الموقع)."""
    retour = retour or (lambda: e.aller(e.onglet))
    x = e.appel(api.enfant, id_eleve)
    if x is None:
        return
    texte, couleur = ETATS_JOUR.get(x["aujourdhui"], ("", GRIS))
    entete = carte(ft.Row([avatar(x["prenom"]), ft.Column([ft.Text(x["nom"], size=18, weight=ft.FontWeight.BOLD),
                                                           ft.Text(x["classe"], color=ft.Colors.GREY_700)], spacing=0,
                                                          expand=True)]),
                   ft.Row([etiquette(texte, couleur), etiquette(f"منذ بداية السنة: {x['annee']}", GRIS)], wrap=True))

    # المبرر
    bloc = [titre("المبرر", ft.Icons.DESCRIPTION), ft.Row([_absences(x)])]
    if x["justificatif"]:
        f = Formulaire(e.page)
        f.texte("motif", "السبب", multiline=True, min_lines=2, max_lines=4,
                hint_text="مثلاً: مرض، والشهادة الطبية مرفقة")
        fichier = {}
        nom_fichier = ft.Text("لم يتم اختيار أي ملف.", color=ft.Colors.GREY_700, expand=True)
        erreur_fichier = ft.Text(color=ROUGE, visible=False, size=12)

        async def choisir(ev):
            choisi = await choisir_fichier(e.page, extensions=["pdf", "jpg", "jpeg", "png"])
            if choisi:
                fichier["nom"], fichier["contenu"] = choisi
                nom_fichier.value, erreur_fichier.visible = choisi[0], False
                e.page.update()

        def montrer(t):
            erreur_fichier.value, erreur_fichier.visible = t or "", bool(t)

        f.special("fichier", ft.Column([
            ft.Row([ft.OutlinedButton(content="الملف", icon=ft.Icons.ATTACH_FILE, on_click=choisir), nom_fichier]),
            ft.Text("PDF أو صورة (JPG، PNG)، 5 ميغا على الأكثر.", size=12, color=ft.Colors.GREY_700), erreur_fichier],
            spacing=4), lambda c: fichier.get("nom", ""), montrer)

        def envoyer_mobarrir(token, v):
            if not fichier:
                raise api.ErreurApi("اختر الملف أولاً (شهادة طبية...).", erreurs={"fichier": ["اختر الملف أولاً."]})
            return api.envoyer_justificatif(token, id_eleve, v["motif"], fichier["nom"], fichier["contenu"])

        def apres(r):
            e.succes(r["message"])
            ecran_enfant(e, id_eleve, retour=retour)

        async def envoyer(ev):
            bouton.disabled = True
            e.page.update()
            await asyncio.to_thread(f.envoyer, e, envoyer_mobarrir, apres)
            bouton.disabled = False
            e.page.update()

        bouton = ft.FilledButton(content="إرسال", icon=ft.Icons.UPLOAD_FILE, on_click=envoyer)
        bloc += [ft.Text("لن يُفتح الباب حتى ترسل مبرراً وتقبله الإدارة.", color=ROUGE), *f.controles(bouton)]
    elif x["bloque"]:
        bloc.append(ft.Text("تم إرسال المبرر، والإدارة تراجعه.", color=GRIS))
    else:
        bloc.append(ft.Text("لا حاجة لمبرر الآن.", color=GRIS))
    mobarrir = carte(*bloc)

    # استعمال الزمن
    jours = []
    for nom_jour in dict.fromkeys(s["jour_nom"] for s in x["emploi"]):
        jours.append(ft.Text(nom_jour, weight=ft.FontWeight.BOLD, color=BLEU))
        jours += [ft.Row([ft.Text(ltr(f"{s['debut']}–{s['fin']}"), width=96),
                          ft.Column([ft.Text(s["matiere"], weight=ft.FontWeight.W_600),
                                     ft.Text(f"{s['prof'] or '–'} · القاعة {s['salle']}", size=13,
                                             color=ft.Colors.GREY_700)], spacing=0, expand=True)])
                  for s in x["emploi"] if s["jour_nom"] == nom_jour]
    emploi = carte(titre("استعمال الزمن", ft.Icons.CALENDAR_MONTH),
                   *(jours or [ft.Text("لا توجد أي حصة لهذا القسم.", color=GRIS)]))

    absences = carte(titre("الغياب (منذ بداية السنة)", ft.Icons.EVENT_BUSY),
                     ft.Row([etiquette(f"{j['jour']} ({j['heures']} س)", ROUGE) for j in x["jours_absence"]],
                            wrap=True, run_spacing=6) if x["jours_absence"] else etiquette("لا يوجد أي غياب.", VERT))

    lignes = []
    for j in x["justificatifs"]:
        t, c = STATUTS[j["statut"]]
        ligne = [ft.Row([ft.Text(ltr(j["envoye_le"]), expand=True), pastille(t, c)])]
        if j["fichier"]:
            async def ouvrir(ev, lien=j["fichier"]):
                await ouvrir_lien(e.page, lien)
            ligne.append(ft.Row([ft.TextButton(content="الملف", icon=ft.Icons.ATTACH_FILE, on_click=ouvrir)]))
        if j["remarque"]:
            ligne.append(info(ft.Icons.QUESTION_ANSWER, j["remarque"], GRIS))
        lignes.append(ft.Column(ligne, spacing=2))
    envoyes = carte(titre("المبررات المرسلة", ft.Icons.FILE_PRESENT), *(lignes or [ft.Text("لا شيء.", color=GRIS)]))

    ordre = [emploi, mobarrir, absences, envoyes] if section == "emploi" else [mobarrir, emploi, absences, envoyes]
    e.afficher(x["nom"], [entete, *ordre], retour=retour,
               actions=[ft.IconButton(icon=ft.Icons.REFRESH, icon_color=ft.Colors.WHITE,
                                      on_click=lambda ev: ecran_enfant(e, id_eleve, section, retour))])


# ---------------------------------------------------------------- الإشعارات
def notifications(e):
    liste = e.appel(api.notifications)
    if liste is None:
        e.afficher("الإشعارات", [vide("تعذر تحميل الإشعارات.")], actions=e.boutons())
        return
    e.badge(0)                                   # تقراو
    cartes = []
    for n in liste:
        icone, couleur = STYLES.get(n["type"], (ft.Icons.NOTIFICATIONS, BLEU))
        lignes = [ft.Text(n["titre"], weight=ft.FontWeight.BOLD, color=couleur),
                  ft.Text(n["texte"], weight=None if n["lu"] else ft.FontWeight.W_600)]
        lignes += [ft.Text("• " + d, size=13) for d in n["details"]]
        if n.get("fin"):
            lignes.append(ft.Text(n["fin"], size=13))
        if n["justifier"]:
            lignes.append(ft.Row([ft.FilledTonalButton(content="إرسال مبرر", icon=ft.Icons.UPLOAD_FILE,
                                                       on_click=lambda ev, n=n: ecran_enfant(e, n["eleve_id"],
                                                                                             "mobarrir"))]))
        lignes.append(ft.Text(ltr(n["date"]), size=12, color=ft.Colors.GREY_600))
        cartes.append(ft.Card(content=ft.Container(content=ft.Row([
            ft.Container(content=ft.Icon(icon=icone, color=ft.Colors.WHITE, size=20), bgcolor=couleur, border_radius=20,
                         width=38, height=38, alignment=ft.Alignment.CENTER),
            ft.Column(lignes, spacing=4, expand=True)], vertical_alignment=ft.CrossAxisAlignment.START, spacing=12),
            padding=14), bgcolor=None if n["lu"] else ft.Colors.BLUE_50))
    e.afficher("الإشعارات", cartes or [vide("لا توجد إشعارات.", ft.Icons.NOTIFICATIONS_OUTLINED)], actions=e.boutons())


# ---------------------------------------------------------------- المساعد
def assistant(e):
    historique = e.appel(api.historique_assistant)
    if historique is None:
        historique = []
    messages = ft.ListView(expand=True, spacing=10, padding=14, auto_scroll=True)

    def bulle(role, texte, liens=()):
        moi = role == "user"
        boutons = [ft.TextButton(content=l["texte"], icon=ft.Icons.LINK, on_click=lambda ev, l=l: suivre(l))
                   for l in liens]
        return ft.Row([ft.Container(
            content=ft.Column([ft.Text(texte, selectable=True, color=ft.Colors.WHITE if moi else None), *boutons],
                              spacing=4, tight=True),
            bgcolor=BLEU if moi else ft.Colors.WHITE, padding=12, border_radius=14,
            border=None if moi else ft.Border.all(1, ft.Colors.GREY_300), width=300)],
            alignment=ft.MainAxisAlignment.END if moi else ft.MainAxisAlignment.START)

    def suivre(lien):
        if lien.get("ecran") == "enfant" and lien.get("id"):
            ecran_enfant(e, lien["id"], lien.get("section", ""), retour=lambda: e.aller(2))
        elif lien.get("ecran") == "mot_de_passe":         # v8: «تغيير كلمة المرور»
            e.changer_mot_de_passe()
        else:
            e.aller(1)

    def remplir():
        messages.controls = [bulle(m["role"], m["content"], m.get("liens", [])) for m in historique]
        if not historique:
            messages.controls = [
                bulle("assistant", "مرحباً! يمكنك سؤالي عن غياب أبنائك، إرسال مبرر، استعمال الزمن، أو الباب."),
                ft.Row([ft.OutlinedButton(content=q, on_click=lambda ev, q=q: e.page.run_task(poser, q))
                        for q in QUESTIONS], wrap=True, run_spacing=6)]

    champ = ft.TextField(hint_text="اكتب سؤالك…", expand=True, dense=True, max_length=1000, counter="",
                         on_submit=lambda ev: e.page.run_task(poser, champ.value))

    async def poser(question):
        question = (question or "").strip()
        if not question:
            return
        champ.value = ""
        if not historique:
            messages.controls = []
        historique.append({"role": "user", "content": question})
        messages.controls.append(bulle("user", question))
        attente = bulle("assistant", "…")
        messages.controls.append(attente)
        e.page.update()
        r = await asyncio.to_thread(e.appel, api.assistant, question)
        messages.controls.remove(attente)
        if r:
            historique.append({"role": "assistant", "content": r["reponse"], "liens": r["liens"]})
            messages.controls.append(bulle("assistant", r["reponse"], r["liens"]))
        e.page.update()

    def effacer():
        if e.appel(api.effacer_assistant) is not None:
            historique.clear()
            remplir()
            e.page.update()

    remplir()
    e.afficher("المساعد", [
        messages,
        ft.Container(content=ft.Row([champ, ft.IconButton(icon=ft.Icons.SEND, icon_color=BLEU,
                                                          on_click=lambda ev: e.page.run_task(poser, champ.value))]),
                     padding=ft.Padding.only(left=12, right=12, bottom=8, top=4), bgcolor=ft.Colors.WHITE),
    ], defiler=False, actions=e.boutons(ft.IconButton(
        icon=ft.Icons.DELETE_SWEEP, icon_color=ft.Colors.WHITE, tooltip="مسح المحادثة",
        on_click=lambda ev: e.confirmer("مسح المحادثة", "مسح كل الرسائل؟", effacer, "مسح"))))
