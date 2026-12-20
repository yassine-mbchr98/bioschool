"""الإدارة: الأساتذة، استعمال الزمن، أولياء الأمور (الحسابات والأبناء)، حضور الأساتذة، والعطل."""
import flet as ft

import api
from ecrans.admin_comptes import montrer_compte
from ecrans.commun import (BLEU, GRIS, ORANGE, ROUGE, VERT, Formulaire, avatar, carte, choisir_date, date_iso,
                           etiquette, info, ltr, titre, vide)


def _lien_comptes(e, voir):
    """زر «طباعة الحسابات» (اسم المستخدم وكلمة المرور) فوق اللائحة."""
    return ft.Row([ft.OutlinedButton(content="طباعة الحسابات (اسم المستخدم وكلمة المرور)", icon=ft.Icons.PRINT,
                                     on_click=lambda ev: e.aller("identifiants", voir=voir))], wrap=True)


# ---------------------------------------------------------------- الأساتذة
def profs(e):
    liste = e.appel(api.profs)
    if liste is None:
        e.afficher("الأساتذة", [vide("تعذر تحميل الأساتذة.")], actions=e.boutons())
        return
    cartes = [carte(
        ft.Row([avatar(p["prenom"] or p["nom"]),
                ft.Column([ft.Text(p["nom"], size=16, weight=ft.FontWeight.BOLD),
                           ft.Text(f"PPR: {p['ppr']} · {p['username']}", size=13, color=ft.Colors.GREY_700)],
                          spacing=0, expand=True),
                ft.Icon(icon=ft.Icons.EDIT, color=ft.Colors.GREY_500, size=20)]),
        ft.Row([etiquette(f"البصمة: {p['empreinte_id']}" if p["empreinte_id"] else "بدون بصمة",
                          BLEU if p["empreinte_id"] else ROUGE),
                etiquette(f"الحصص: {p['seances']}", BLEU), etiquette(f"صور الوجه: {p['visages']}", BLEU)],
               wrap=True, run_spacing=6),
        on_click=lambda ev, p=p: formulaire_prof(e, p)) for p in liste]
    e.afficher("الأساتذة", [_lien_comptes(e, "profs"), *(cartes or [vide("لا يوجد أي أستاذ.", ft.Icons.BADGE)])],
               actions=e.boutons(),
               fab=ft.FloatingActionButton(icon=ft.Icons.PERSON_ADD, bgcolor=BLEU, foreground_color=ft.Colors.WHITE,
                                           tooltip="إضافة أستاذ", on_click=lambda ev: formulaire_prof(e)))


def formulaire_prof(e, p=None):
    """إضافة أستاذ (مع الحساب ديالو) ولا التعديل. كلمة المرور خاوية = ما تبدلاتش."""
    p = p or {}
    f = Formulaire(e.page)
    f.texte("prenom", "الاسم", p.get("prenom"))
    f.texte("nom", "النسب", p.get("nom_famille"))
    f.texte("ppr", "رقم التأجير (PPR)", p.get("ppr"))
    f.nombre("empreinte_id", "رقم البصمة (الباب)", p.get("empreinte_id"), aide="الأستاذ يفتح الباب ببصمته.")
    f.texte("username", "اسم المستخدم", p.get("username"))
    f.mot_de_passe("password", "كلمة المرور", "اتركها فارغة إذا لم تتغير." if p
                   else "اتركها فارغة لإنشاء كلمة مرور تلقائياً.")

    def apres(r):
        e.succes(r["message"])
        e.aller("profs")
        if r.get("mot_de_passe"):                 # حساب جديد: اسم المستخدم وكلمة المرور وزر الطباعة
            montrer_compte(e, r)

    bouton = ft.FilledButton(content="حفظ", icon=ft.Icons.CHECK,
                             on_click=lambda ev: f.envoyer(e, api.enregistrer_prof, apres, p.get("id")))
    e.afficher("تعديل الأستاذ" if p else "إضافة أستاذ", f.controles(bouton), retour=lambda: e.aller("profs"))


# ---------------------------------------------------------------- استعمال الزمن
def emploi(e, classe=None):
    r = e.appel(api.emploi, classe)
    if r is None:
        e.afficher("استعمال الزمن", [vide("تعذر تحميل استعمال الزمن.")], actions=e.boutons())
        return
    choix = ft.Dropdown(label="القسم", value=str(r["classe"]) if r["classe"] else None, dense=True,
                        options=[ft.DropdownOption(key=str(c["id"]), text=c["nom"]) for c in r["classes"]],
                        on_select=lambda ev: e.aller("emploi", classe=ev.control.value))
    jours = []
    for numero, nom in r["jours"]:
        seances = [s for s in r["seances"] if s["jour"] == numero]
        if not seances:
            continue
        jours.append(carte(titre(nom, ft.Icons.CALENDAR_TODAY), *[
            ft.Row([ft.Text(ltr(f"{s['debut']}–{s['fin']}"), width=96, weight=ft.FontWeight.BOLD),
                    ft.Column([ft.Text(s["matiere"], weight=ft.FontWeight.W_600),
                               ft.Text(f"{s['prof'] or '–'} · القاعة {s['salle']}", size=13, color=ft.Colors.GREY_700)],
                              spacing=0, expand=True)]) for s in seances]))
    e.afficher("استعمال الزمن", [ft.Row([choix]), *(jours or [vide("لا توجد أي حصة لهذا القسم.", ft.Icons.EVENT_NOTE)])],
               actions=e.boutons(),
               fab=ft.FloatingActionButton(icon=ft.Icons.ADD, bgcolor=BLEU, foreground_color=ft.Colors.WHITE,
                                           tooltip="إضافة حصة", on_click=lambda ev: formulaire_seance(e, r)))


def formulaire_seance(e, r):
    """حصة جديدة: القسم، اليوم، من، إلى، المادة، الأستاذ، القاعة (بحال الموقع)."""
    f = Formulaire(e.page)
    f.choix("classe", "القسم", [(c["id"], c["nom"]) for c in r["classes"]], r["classe"])
    f.choix("jour", "اليوم", [(n, nom) for n, nom in r["jours"]], 1)
    f.heure("debut", "من", "08:00")
    f.heure("fin", "إلى", "10:00")
    f.texte("matiere", "المادة")
    f.choix("prof", "الأستاذ", [(p["id"], p["nom"]) for p in r["profs"]])
    f.texte("salle", "رقم القاعة")

    def apres(res):
        e.succes(res["message"])
        e.aller("emploi", classe=str(res["classe"]))

    bouton = ft.FilledButton(content="إضافة", icon=ft.Icons.CHECK,
                             on_click=lambda ev: f.envoyer(e, api.ajouter_seance, apres))
    e.afficher("إضافة حصة", f.controles(bouton), retour=lambda: e.aller("emploi", classe=r["classe"]))


# ---------------------------------------------------------------- أولياء الأمور
def parents(e):
    liste = e.appel(api.parents)
    if liste is None:
        e.afficher("أولياء الأمور", [vide("تعذر تحميل أولياء الأمور.")], actions=e.boutons())
        return
    cartes = [carte(
        ft.Row([avatar(p["prenom"] or p["nom"]),
                ft.Column([ft.Text(p["nom"], size=16, weight=ft.FontWeight.BOLD),
                           ft.Text(p["username"] + (f" · {ltr(p['telephone'])}" if p["telephone"] else ""), size=13,
                                   color=ft.Colors.GREY_700)], spacing=0, expand=True),
                ft.Icon(icon=ft.Icons.EDIT, color=ft.Colors.GREY_500, size=20)]),
        ft.Row([etiquette(f"{x['nom']} ({x['classe']})", BLEU) for x in p["enfants"]], wrap=True, run_spacing=6),
        on_click=lambda ev, p=p: formulaire_parent(e, p)) for p in liste]
    e.afficher("أولياء الأمور", [_lien_comptes(e, "parents"),
                                 *(cartes or [vide("لا يوجد أي حساب ولي أمر.", ft.Icons.FAMILY_RESTROOM)])],
               actions=e.boutons(),
               fab=ft.FloatingActionButton(icon=ft.Icons.PERSON_ADD, bgcolor=BLEU, foreground_color=ft.Colors.WHITE,
                                           tooltip="إضافة ولي أمر", on_click=lambda ev: formulaire_parent(e)))


def choix_enfants(e, choisis):
    """خانة «الأبناء»: الأسماء المختارة، وزر كيحل اللائحة ديال التلاميذ (بحث + قسم)."""
    tous = {x["id"]: x for x in (e.appel(api.eleves) or {}).get("eleves", [])}
    selection = [i for i in choisis if i in tous]
    puces = ft.Row(wrap=True, run_spacing=6, spacing=6)
    erreur = ft.Text(color=ROUGE, visible=False, size=12)

    def dessiner():
        puces.controls = [ft.Chip(label=ft.Text(f"{tous[i]['nom']} ({tous[i]['classe']})"),
                                  on_delete=lambda ev, i=i: retirer(i)) for i in selection] or [
            ft.Text("لم يتم اختيار أي تلميذ.", color=ft.Colors.GREY_700)]

    def retirer(i):
        selection.remove(i)
        dessiner()
        e.page.update()

    def ouvrir(ev):
        recherche = ft.TextField(hint_text="بحث بالاسم أو رقم مسار", prefix_icon=ft.Icons.SEARCH, dense=True)
        cases = {i: ft.Checkbox(label=f"{x['nom']} · {x['classe']} · {x['cne']}", value=i in selection)
                 for i, x in tous.items()}
        lignes = ft.Column(list(cases.values()), scroll=ft.ScrollMode.AUTO, height=360, spacing=0)

        def filtrer(evt):
            t = recherche.value.strip().lower()
            for i, case in cases.items():
                case.visible = not t or t in case.label.lower()
            e.page.update()

        def valider(evt):
            selection[:] = [i for i, case in cases.items() if case.value]
            dessiner()
            e.page.pop_dialog()
            e.page.update()

        recherche.on_change = filtrer
        e.page.show_dialog(ft.AlertDialog(
            title=ft.Text("اختيار الأبناء"), content=ft.Column([recherche, lignes], tight=True, width=420),
            actions=[ft.TextButton(content="إلغاء", on_click=lambda evt: e.page.pop_dialog()),
                     ft.FilledButton(content="تم", on_click=valider)]))

    dessiner()
    bloc = ft.Column([ft.Text("الأبناء", weight=ft.FontWeight.BOLD), puces, erreur,
                      ft.OutlinedButton(content="اختيار الأبناء", icon=ft.Icons.GROUPS, on_click=ouvrir)], spacing=8)

    def lire(_c):
        return list(selection)

    def montrer(valeur):                         # الخطأ ديال «enfants» (مثلاً ما اختار حتى واحد)
        erreur.value, erreur.visible = valeur or "", bool(valeur)

    return bloc, lire, montrer


def formulaire_parent(e, p=None):
    """حساب ولي الأمر: الاسم، الهاتف، الأبناء، اسم المستخدم وكلمة المرور (بحال الموقع)."""
    p = p or {}
    f = Formulaire(e.page)
    f.texte("prenom", "الاسم", p.get("prenom"))
    f.texte("nom", "النسب", p.get("nom_famille"))
    f.texte("telephone", "الهاتف", p.get("telephone"), keyboard_type=ft.KeyboardType.PHONE)
    f.special("enfants", *choix_enfants(e, [x["id"] for x in p.get("enfants", [])]))
    f.texte("username", "اسم المستخدم", p.get("username"))
    f.mot_de_passe("password", "كلمة المرور", "اتركها فارغة إذا لم تتغير." if p
                   else "اتركها فارغة لإنشاء كلمة مرور تلقائياً.")

    def apres(r):
        e.succes(r["message"])
        e.aller("parents")
        if r.get("mot_de_passe"):
            montrer_compte(e, r)

    bouton = ft.FilledButton(content="حفظ", icon=ft.Icons.CHECK,
                             on_click=lambda ev: f.envoyer(e, api.enregistrer_parent, apres, p.get("id")))
    e.afficher("تعديل ولي الأمر" if p else "إضافة ولي أمر",
               [*f.controles(bouton), info(ft.Icons.INFO_OUTLINE, "ولي الأمر يدخل بهذا الحساب في الموقع والتطبيق.")],
               retour=lambda: e.aller("parents"))


# ---------------------------------------------------------------- حضور الأساتذة
ETATS_PROF = {   # الحالة ديال الأستاذ فحصة (بحال الموقع)
    "present": ("حاضر", VERT),
    "retard": ("متأخر", ORANGE),
    "absent": ("لم يحضر", ROUGE),
    "excuse": ("غياب مقبول", BLEU),
    "pas_encore": ("لم تبدأ بعد", GRIS),
    "vacances": ("عطلة", GRIS),
}


def presence_profs(e, jour=""):
    r = e.appel(api.presence_profs, jour)
    if r is None:
        e.afficher("حضور الأساتذة", [vide("تعذر تحميل حضور الأساتذة.")], actions=e.boutons())
        return
    e.vu_profs()                                  # الإشعارات ديال اليوم تشافو
    nb = r["nb"]
    lignes = []
    for s in r["seances"]:
        texte, couleur = ETATS_PROF.get(s["etat"], ("", GRIS))
        if s["arrivee"] and s["etat"] in ("present", "retard"):
            texte += f" {ltr(s['arrivee'])}"
        lignes.append(carte(
            ft.Row([ft.Text(ltr(f"{s['debut']}–{s['fin']}"), width=96, weight=ft.FontWeight.BOLD),
                    ft.Column([ft.Text(s["prof"], weight=ft.FontWeight.BOLD),
                               ft.Text(f"{s['classe']} | {s['matiere']} | القاعة {s['salle']}", size=13,
                                       color=ft.Colors.GREY_700)], spacing=0, expand=True),
                    etiquette(texte, couleur)]),
            *([info(ft.Icons.NOTIFICATIONS_ACTIVE, "تم إشعار أولياء الأمور والأستاذ", ORANGE)] if s["alerte"] else []),
            *_justif(s.get("justif")),
            padding=12))
    entrees = [ft.Row([ft.Text(ltr(x["heure"]), width=50, weight=ft.FontWeight.BOLD), ft.Text(x["prof"], expand=True)])
               for x in r["entrees"]]
    e.afficher("حضور الأساتذة", [
        ft.Row([ft.Icon(icon=ft.Icons.CALENDAR_TODAY, color=BLEU, size=20),
                ft.Text(r["titre"], weight=ft.FontWeight.BOLD, expand=True),
                ft.TextButton(content="تغيير اليوم", on_click=lambda ev: choisir_date(
                    e.page, r["date"], lambda d: e.aller("presence_profs", jour=date_iso(d))))]),
        *([carte(info(ft.Icons.BEACH_ACCESS, f"عطلة: {r['vacance']}. لا توجد دراسة هذا اليوم.", BLEU, gras=True))]
          if r["vacance"] else []),
        ft.Row([etiquette(f"حاضرون: {nb['present']}", VERT), etiquette(f"متأخرون: {nb['retard']}", ORANGE),
                etiquette(f"لم يحضروا: {nb['absent']}", ROUGE), etiquette(f"غياب مقبول: {nb['excuse']}", BLEU)],
               wrap=True, run_spacing=6),
        info(ft.Icons.INFO_OUTLINE, "يُسجَّل حضور الأستاذ عندما يفتح الباب (البصمة، الرمز السري أو الوجه). إذا مرت 15 دقيقة "
                                    "على بداية الحصة ولم يحضر، يصل إشعار للإدارة ولأولياء أمور تلاميذ القسم، وللأستاذ "
                                    "ليقدم مبرراً داخل 24 ساعة. تلك الحصة لا يُسجَّل فيها التلاميذ غائبين. إذا لم يُفتح "
                                    "الباب طوال اليوم يبقى النظام متوقفاً."),
        *(lignes or [vide("لا توجد حصص في هذا اليوم.", ft.Icons.EVENT_AVAILABLE)]),
        carte(titre("دخول الأساتذة من الباب", ft.Icons.DOOR_FRONT_DOOR),
              *(entrees or [vide("لم يدخل أي أستاذ في هذا اليوم.", ft.Icons.DOOR_FRONT_DOOR)])),
    ], actions=e.boutons())


def _justif(j):
    """واش برر الأستاذ اللي ما جاش (24 ساعة)؟ بحال الموقع."""
    if not j:
        return []
    textes = {"accepte": ("مبرر مقبول", VERT), "en_attente": ("مبرر في الانتظار", ORANGE),
              "a_justifier": (f"بدون مبرر (الأجل: {ltr(j['limite'])})", ORANGE),
              "hors_delai": ("بدون مبرر – انتهى أجل 24 ساعة", ROUGE)}
    if j["etat"] not in textes:
        return []
    texte, couleur = textes[j["etat"]]
    ligne = [etiquette(texte, couleur)]
    if j.get("tardif"):
        ligne.append(ft.Text("(أُرسل بعد الأجل)", size=12, color=ROUGE))
    return [ft.Row(ligne, wrap=True, run_spacing=6)]


# ---------------------------------------------------------------- العطل
ETATS_VACANCE = {"en_cours": ("جارية", VERT), "a_venir": ("قادمة", BLEU), "passee": ("فاتت", GRIS)}


def vacances(e):
    liste = e.appel(api.vacances)
    if liste is None:
        e.afficher("العطل", [vide("تعذر تحميل العطل.")], actions=e.boutons())
        return
    cartes = []
    for v in liste:
        texte, couleur = ETATS_VACANCE.get(v["etat"], ("", GRIS))
        cartes.append(carte(
            ft.Row([ft.Icon(icon=ft.Icons.BEACH_ACCESS, color=couleur),
                    ft.Text(v["titre"], size=16, weight=ft.FontWeight.BOLD, expand=True), etiquette(texte, couleur),
                    ft.Icon(icon=ft.Icons.EDIT, color=ft.Colors.GREY_500, size=20)]),
            ft.Text(f"{v['texte']} ({v['nb_jours']} أيام)", color=ft.Colors.GREY_800),
            on_click=lambda ev, v=v: formulaire_vacance(e, v)))
    e.afficher("العطل", [
        info(ft.Icons.INFO_OUTLINE, "تظهر لأولياء الأمور وللأساتذة. في أيام العطلة لا يُحسب الغياب ولا يُرسل إشعار "
                                    "غياب الأستاذ."),
        *(cartes or [vide("لا توجد أي عطلة.", ft.Icons.BEACH_ACCESS)]),
    ], actions=e.boutons(),
        fab=ft.FloatingActionButton(icon=ft.Icons.ADD, bgcolor=BLEU, foreground_color=ft.Colors.WHITE,
                                    tooltip="إضافة عطلة", on_click=lambda ev: formulaire_vacance(e)))


def formulaire_vacance(e, v=None):
    v = v or {}
    f = Formulaire(e.page)
    f.texte("titre", "العطلة", v.get("titre"), hint_text="مثلاً: عطلة منتصف السنة")
    f.date("date_debut", "من تاريخ", v.get("debut", ""))
    f.date("date_fin", "إلى تاريخ", v.get("fin", ""))

    def apres(r):
        e.succes(r["message"])
        e.aller("vacances")

    def supprimer():
        r = e.appel(api.supprimer_vacance, v["id"])
        if r:
            e.succes(r["message"])
            e.aller("vacances")

    bouton = ft.FilledButton(content="حفظ", icon=ft.Icons.CHECK,
                             on_click=lambda ev: f.envoyer(e, api.enregistrer_vacance, apres, v.get("id")))
    controles = f.controles(bouton)
    if v:
        controles.append(ft.OutlinedButton(content="حذف العطلة", icon=ft.Icons.DELETE_OUTLINE,
                                           style=ft.ButtonStyle(color=ROUGE),
                                           on_click=lambda ev: e.confirmer("حذف العطلة", "حذف هذه العطلة؟", supprimer,
                                                                           "حذف")))
    e.afficher("تعديل العطلة" if v else "إضافة عطلة", controles, retour=lambda: e.aller("vacances"))
