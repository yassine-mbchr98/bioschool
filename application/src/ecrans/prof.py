"""فضاء الأستاذ: الأقسام ديالو وحصص اليوم، القسم بالتفصيل، طلبات الغياب (مع الوثيقة)، والحصص اللي ما سجلش فيها
حضورو عند الباب (خاصو يبرر فـ 24 ساعة)، بحال الموقع."""
import asyncio
import time

import flet as ft

import api
from ecrans.porte import carte_porte
from config import INTERVALLE
from ecrans.commun import (BLEU, ETATS_JOUR, GRIS, ORANGE, ROUGE, STATUTS, VERT, Espace, Formulaire, carte,
                           cartes_vacances, choisir_fichier, etiquette, info, ltr, ouvrir_lien, pastille, resume_classe,
                           titre, vide)


def ecran_prof(page: ft.Page, compte):
    e = Espace(page, compte)
    e.decisions, e.alertes = 0, 0           # القرارات الجداد، والحصص اللي خاصو يبررها (24 ساعة)

    def destinations():
        n = e.decisions + e.alertes
        badge = ft.Badge(label=str(n), bgcolor=ROUGE) if n else None
        return [ft.NavigationBarDestination(icon=ft.Icons.CLASS_OUTLINED, selected_icon=ft.Icons.CLASS_, label="أقسامي"),
                ft.NavigationBarDestination(icon=ft.Icon(icon=ft.Icons.EVENT_BUSY, badge=badge), label="طلبات الغياب")]

    barre_bas = ft.NavigationBar(destinations=destinations(), selected_index=0,
                                 on_change=lambda ev: aller(ev.control.selected_index))

    def aller(onglet, **params):
        barre_bas.selected_index = onglet
        e.onglet = onglet
        (accueil if onglet == 0 else absences)(e, **params)

    def badge(decisions=None, alertes=None):
        nouveau = (e.decisions if decisions is None else decisions, e.alertes if alertes is None else alertes)
        if nouveau != (e.decisions, e.alertes):
            e.decisions, e.alertes = nouveau
            barre_bas.destinations = destinations()
            page.update()

    def surveiller():
        """كل 10 ثواني: واش جاوبت الإدارة على شي طلب غياب؟ واش كاينة شي حصة ما حلش فيها الباب (خاصو يبرر)؟"""
        while e.actif:
            time.sleep(INTERVALLE)
            if not e.actif:
                break
            try:
                k = api.compteurs(e.token)
            except api.ErreurApi:
                continue
            n, a = k["decisions"], k.get("alertes", 0)
            if a > e.alertes and e.actif:
                page.show_dialog(ft.SnackBar(content=ft.Text("لم تسجل حضورك عند الباب لحصة: قدّم مبرراً داخل 24 ساعة.",
                                                             color=ft.Colors.WHITE),
                                             bgcolor=ROUGE, duration=10000, action="عرض", on_action=lambda ev: aller(1)))
            elif n > e.decisions and e.actif:
                page.show_dialog(ft.SnackBar(content=ft.Text("قرار جديد من الإدارة على طلب غيابك.", color=ft.Colors.WHITE),
                                             bgcolor=BLEU, duration=8000, action="عرض", on_action=lambda ev: aller(1)))
            badge(n, a)

    e.aller, e.badge = aller, badge
    e.justifier = lambda jour: aller(1, jour=jour)       # «تقديم مبرر»: الطلب كيتعمر بنهار الحصة
    e.recharger = lambda: aller(e.onglet)
    page.drawer = None
    page.navigation_bar = barre_bas
    aller(0)
    page.run_thread(surveiller)


def cartes_alertes(e, alertes):
    """الحصص اللي ما سجلش فيها حضورو: خاصو يبرر فـ 24 ساعة (بحال «_alertes_prof.html» فالموقع)."""
    cartes = []
    for a in alertes:
        hors = a["etat"] == "hors_delai"
        lignes = [
            info(ft.Icons.WARNING_AMBER, f"لم تسجل حضورك (البصمة عند الباب) لحصة {a['matiere']} مع {a['classe']} يوم "
                                         f"{a['jour_texte']} ({ltr(a['debut'] + chr(0x2060) + '–' + chr(0x2060) + a['fin'])}). تم إشعار أولياء "
                                         "الأمور بأن التلاميذ لم يدرسوا.", ROUGE if hors else ORANGE),
            ft.Text(f"انتهى أجل 24 ساعة ({ltr(a['limite'])}): توجه إلى الإدارة في أقرب وقت." if hors else
                    f"توجه إلى الإدارة وقدّم مبرراً داخل 24 ساعة (قبل {ltr(a['limite'])}).",
                    weight=ft.FontWeight.BOLD, color=ROUGE if hors else None),
        ]
        if a["refuse"]:
            lignes.append(ft.Text("تم رفض الطلب السابق لهذا اليوم.", size=12))
        lignes.append(ft.Row([ft.FilledButton(content="تقديم مبرر", icon=ft.Icons.NOTE_ADD,
                                              on_click=lambda ev, a=a: e.justifier(a["jour"]))]))
        cartes.append(carte(*lignes, couleur=ft.Colors.RED_50 if hors else ft.Colors.AMBER_50))
    return cartes


def accueil(e):
    r = e.appel(api.prof_accueil)
    if r is None:
        e.afficher("أقسامي", [vide("تعذر تحميل الأقسام.")], actions=e.boutons())
        return
    e.badge(r["decisions"], len(r.get("alertes", [])))
    seances = [ft.Row([ft.Text(ltr(f"{s['debut']}–{s['fin']}"), width=96, weight=ft.FontWeight.BOLD),
                       ft.Column([ft.Text(s["classe"], weight=ft.FontWeight.BOLD),
                                  ft.Text(f"{s['matiere']} | القاعة {s['salle']}", size=13, color=ft.Colors.GREY_700)],
                                 spacing=0, expand=True)]) for s in r["seances"]]
    cartes = [carte(
        ft.Row([ft.Text(c["nom"], size=18, weight=ft.FontWeight.BOLD, expand=True),
                ft.Text(f"التلاميذ: {c['eleves']}", color=ft.Colors.GREY_700),
                ft.Icon(icon=ft.Icons.CHEVRON_LEFT, color=ft.Colors.GREY_500)]),
        *resume_classe(c), on_click=lambda ev, c=c: ecran_classe(e, c["id"])) for c in r["classes"]]
    vacance = ([carte(info(ft.Icons.BEACH_ACCESS, f"عطلة: {r['vacance']}. لا توجد دراسة هذا اليوم.", BLEU, gras=True))]
               if r.get("vacance") else [])
    e.afficher("أقسامي", [
        ft.Text(f"مرحباً {r['nom']}", size=16, weight=ft.FontWeight.W_600),
        *cartes_alertes(e, r.get("alertes", [])),
        carte_porte(e, r.get("porte")),
        *vacance,
        carte(titre(f"حصصي اليوم · {r['date']}", ft.Icons.SCHEDULE),
              *(seances or [vide("لا توجد حصص اليوم.", ft.Icons.EVENT_AVAILABLE)])),
        *(cartes or [vide("لا توجد أقسام مرتبطة بحسابك في استعمال الزمن.", ft.Icons.SCHOOL)]),
        *cartes_vacances(r.get("vacances")),
    ], actions=e.boutons())


def ecran_classe(e, id_classe):
    """قسم واحد: الأرقام، ولائحة التلاميذ (الأكثر غياباً هوما الأولين)."""
    c = e.appel(api.classe, id_classe)
    if c is None:
        return
    lignes = []
    for x in c["liste"]:
        texte, couleur = ETATS_JOUR.get(x["aujourdhui"], ("", GRIS))
        badges = [etiquette(texte, couleur)] + ([etiquette(f"ممنوع: {x['absences_annee']} س", ROUGE)] if x["bloque"] else [])
        lignes.append(ft.ListTile(
            title=ft.Text(x["nom"], weight=ft.FontWeight.W_600),
            subtitle=ft.Text(f"ساعات الغياب (30 يوماً): {x['absences']} · مرات التأخر: {x['retards']}"),
            trailing=ft.Column(badges, spacing=4, tight=True, horizontal_alignment=ft.CrossAxisAlignment.END)))
    e.afficher(c["nom"], [carte(*resume_classe(c)),
                          carte(*lignes, padding=4) if lignes else vide("لا يوجد أي تلميذ.", ft.Icons.PEOPLE)],
               retour=lambda: e.aller(0),
               actions=[ft.IconButton(icon=ft.Icons.REFRESH, icon_color=ft.Colors.WHITE,
                                      on_click=lambda ev: ecran_classe(e, id_classe))])


def absences(e, jour=""):
    """طلب غياب جديد (المدة، السبب، الوثيقة)، والطلبات اللي تصيفطو مع القرار ديال الإدارة.
    jour: جاي من «تقديم مبرر» (حصة ما سجلش فيها حضورو): الطلب كيتعمر بداك النهار."""
    r = e.appel(api.absences_prof)
    if r is None:
        e.afficher("طلبات الغياب", [vide("تعذر تحميل الطلبات.")], actions=e.boutons())
        return
    liste, alertes = r["absences"], r.get("alertes", [])
    e.badge(0, len(alertes))                     # القرارات الجداد تشافو
    f = Formulaire(e.page)
    f.date("date_debut", "من تاريخ", jour)
    f.date("date_fin", "إلى تاريخ", jour)
    f.texte("motif", "السبب", multiline=True, min_lines=2, max_lines=4)
    fichier = {}
    nom_fichier = ft.Text("لم يتم اختيار أي ملف.", color=ft.Colors.GREY_700, expand=True)
    erreur_fichier = ft.Text(color=ROUGE, visible=False, size=12)

    async def choisir(ev):
        choisi = await choisir_fichier(e.page, extensions=["pdf", "jpg", "jpeg", "png"])
        if choisi:
            fichier["nom"], fichier["contenu"] = choisi
            nom_fichier.value, erreur_fichier.visible = choisi[0], False
            e.page.update()

    def montrer(texte):
        erreur_fichier.value, erreur_fichier.visible = texte or "", bool(texte)

    bloc_fichier = ft.Column([
        ft.Row([ft.OutlinedButton(content="الوثيقة", icon=ft.Icons.ATTACH_FILE, on_click=choisir), nom_fichier]),
        ft.Text("شهادة طبية أو استدعاء... PDF أو صورة (JPG، PNG)، 5 ميغا على الأكثر.", size=12, color=ft.Colors.GREY_700),
        erreur_fichier], spacing=4)
    f.special("fichier", bloc_fichier, lambda c: fichier.get("nom", ""), montrer)

    def demander(token, v):
        if not fichier:
            raise api.ErreurApi("اختر الوثيقة أولاً.", erreurs={"fichier": ["اختر الوثيقة أولاً."]})
        return api.demander_absence(token, v["date_debut"], v["date_fin"], v["motif"], fichier["nom"], fichier["contenu"])

    def apres(r):
        e.succes(r["message"])
        absences(e)

    async def envoyer(ev):
        bouton.disabled = True
        e.page.update()
        await asyncio.to_thread(f.envoyer, e, demander, apres)
        bouton.disabled = False
        e.page.update()

    bouton = ft.FilledButton(content="إرسال الطلب", icon=ft.Icons.SEND, on_click=envoyer)
    cartes = []
    for a in liste:
        texte, couleur = STATUTS[a["statut"]]
        lignes = [ft.Row([ft.Text(f"من {ltr(a['debut'])} إلى {ltr(a['fin'])}", size=16, weight=ft.FontWeight.BOLD,
                                  expand=True)] + ([pastille("جديد", BLEU)] if a["nouvelle"] else [])),
                  ft.Row([pastille(texte, couleur), etiquette(f"{a['nb_jours']} أيام", BLEU)] +
                         [etiquette(c, GRIS) for c in a["classes"]], wrap=True, run_spacing=6),
                  info(ft.Icons.DESCRIPTION, a["motif"])]
        if a["remarque"]:
            lignes.append(info(ft.Icons.QUESTION_ANSWER, f"ملاحظة الإدارة: {a['remarque']}", GRIS))
        if a["statut"] == "accepte":
            lignes.append(ft.Text("تم إخبار أولياء أمور التلاميذ المعنيين.", size=12, color=VERT))
        if a["fichier"]:
            async def ouvrir(ev, lien=a["fichier"]):
                await ouvrir_lien(e.page, lien)
            lignes.append(ft.Row([ft.TextButton(content="الوثيقة", icon=ft.Icons.ATTACH_FILE, on_click=ouvrir)]))
        cartes.append(carte(*lignes))
    e.afficher("طلبات الغياب", [
        *cartes_alertes(e, alertes),
        carte(titre("طلب غياب جديد", ft.Icons.EVENT_BUSY), *f.controles(bouton)),
        ft.Text("طلباتي", size=16, weight=ft.FontWeight.BOLD),
        *(cartes or [vide("لم ترسل أي طلب غياب بعد.", ft.Icons.EVENT_AVAILABLE)]),
    ], actions=e.boutons())
