"""الإدارة: التلاميذ (اللائحة، التفاصيل، الإضافة والتعديل، الحذف، السماح، الاستيراد من مسار) والأقسام."""
import asyncio

import flet as ft

import api
from ecrans.commun import (BLEU, ETATS_JOUR, GRIS, ORANGE, ROUGE, VERT, Formulaire, avatar, carte, choisir_fichier,
                           etiquette, info, ltr, resume_classe, titre, vide)


SEXES = [("M", "ذكر"), ("F", "أنثى")]


def _classes(e):
    """[(id، الاسم)] ديال كل الأقسام."""
    r = e.appel(api.classes_admin)
    return [(c["id"], c["nom"]) for n in (r or {}).get("niveaux", []) for c in n["classes"]]


def _absences(x):
    if x["bloque"]:
        return etiquette(f"ممنوع: {x['absences']} س", ROUGE)
    return etiquette(f"{x['absences']} س غياب", ROUGE if x["absences"] else VERT)


# ---------------------------------------------------------------- التلاميذ
def eleves(e, q="", classe="", bloques=False):
    r = e.appel(api.eleves, q, classe, bloques)
    if r is None:
        e.afficher("التلاميذ", [vide("تعذر تحميل التلاميذ.")], actions=e.boutons())
        return

    def filtrer(**changement):
        valeurs = {"q": recherche.value.strip(), "classe": classe, "bloques": bloques, **changement}
        e.aller("eleves", **valeurs)

    recherche = ft.TextField(hint_text="بحث بالاسم أو رقم مسار", prefix_icon=ft.Icons.SEARCH, value=q, dense=True,
                             on_submit=lambda ev: filtrer(), expand=True)
    choix = ft.Dropdown(label="القسم", value=str(classe) if classe else "tous", dense=True,
                        options=[ft.DropdownOption(key="tous", text="كل الأقسام")] +
                        [ft.DropdownOption(key=str(c["id"]), text=c["nom"]) for c in r["classes"]],
                        on_select=lambda ev: filtrer(classe="" if ev.control.value == "tous" else ev.control.value))
    seulement = ft.Switch(label="الممنوعون فقط", value=bool(bloques), on_change=lambda ev: filtrer(bloques=ev.control.value))
    retour = lambda: e.aller("eleves", q=q, classe=classe, bloques=bloques)       # noqa: E731
    lignes = [ft.ListTile(leading=avatar(x["prenom"]), title=ft.Text(x["nom"], weight=ft.FontWeight.W_600),
                          subtitle=ft.Text(f"{x['classe']} · {x['cne']}"), trailing=_absences(x),
                          on_click=lambda ev, x=x: fiche_eleve(e, x["id"], retour))
              for x in r["eleves"]]
    e.afficher("التلاميذ", [
        ft.Row([recherche, ft.IconButton(icon=ft.Icons.SEARCH, on_click=lambda ev: filtrer())]),
        ft.Row([choix, seulement], wrap=True, spacing=12),
        ft.Text(f"{len(r['eleves'])} تلميذ · بدون بصمة: {r['sans_empreinte']}", color=ft.Colors.GREY_700),
        carte(*lignes, padding=4) if lignes else vide("لا يوجد أي تلميذ.", ft.Icons.PEOPLE),
    ], actions=e.boutons(ft.IconButton(icon=ft.Icons.UPLOAD_FILE, icon_color=ft.Colors.WHITE, tooltip="استيراد من مسار",
                                       on_click=lambda ev: importer(e, retour))),
        fab=ft.FloatingActionButton(icon=ft.Icons.PERSON_ADD, bgcolor=BLEU, foreground_color=ft.Colors.WHITE,
                                    tooltip="إضافة تلميذ", on_click=lambda ev: formulaire_eleve(e, retour=retour)))


def fiche_eleve(e, id_eleve, retour):
    """كل المعلومات ديال تلميذ: الغياب، البصمة، الرمز، الوجه، أولياء الأمور، والدخول."""
    x = e.appel(api.eleve, id_eleve)
    if x is None:
        return
    texte_etat, couleur_etat = ETATS_JOUR.get(x["aujourdhui"], ("", GRIS))
    absences = (etiquette(f"ممنوع: {x['absences']} ساعات غياب", ROUGE) if x["bloque"]
                else etiquette(f"ساعات الغياب الحالية: {x['absences']}", ROUGE if x["absences"] else VERT))
    bloc_absences = [titre("الغياب", ft.Icons.EVENT_BUSY),
                     ft.Row([absences, etiquette(f"منذ بداية السنة: {x['annee']}", GRIS)], wrap=True),
                     info(ft.Icons.CALENDAR_TODAY, f"الغياب محسوب منذ: {x['depuis']}")]
    if x["bloque"]:
        bloc_absences.append(ft.FilledButton(content="السماح بالدخول", icon=ft.Icons.LOCK_OPEN,
                                             style=ft.ButtonStyle(bgcolor=VERT),
                                             on_click=lambda ev: debloquer(e, x, lambda: fiche_eleve(e, id_eleve, retour))))
    p = x.get("procedure") or {}
    if p.get("total") or p.get("a_faire"):            # مسطرة الغياب (أيام كاملة بلا مبرر)
        badges = [etiquette(f"{ltr(p['total'])} أيام غير مبررة", ROUGE)]
        if p["points"]:
            badges.append(etiquette(f"-{p['points']} نقط", ROUGE))
        if p["a_faire"]:
            badges.append(etiquette(f"إجراءات للإنجاز: {p['a_faire']}", ORANGE))
        bloc_absences += [info(ft.Icons.FACT_CHECK, "مسطرة الغياب" + (f": {p['derniere']}" if p["derniere"] else ""),
                               ROUGE, gras=True),
                          ft.Row(badges, wrap=True, run_spacing=6),
                          ft.Row([ft.TextButton(content="ملف المسطرة", icon=ft.Icons.FOLDER_OPEN,
                                                on_click=lambda ev: e.aller("procedure", statut="tout",
                                                                            eleve=str(id_eleve)))])]
    parents = [info(ft.Icons.FAMILY_RESTROOM, f"ولي الأمر: {p['nom']}" + (f" · {ltr(p['telephone'])}" if p["telephone"]
                                                                          else "")) for p in x["parents"]]
    jours = [etiquette(f"{j['jour']} ({j['heures']} س)", ROUGE) for j in x["jours_absence"]]
    entrees = [ft.Row([ft.Text(ltr(f"{p['date']} {p['heure']}"), expand=True),
                       etiquette(f"متأخر {p['retard']} د" if p["retard"] else "في الوقت", ORANGE if p["retard"] else VERT)])
               for p in x["entrees"]]

    def supprimer():
        r = e.appel(api.supprimer_eleve, id_eleve)
        if r:
            e.succes(r["message"])
            retour()

    e.afficher(x["nom"], [
        carte(ft.Row([avatar(x["prenom"]), ft.Column([ft.Text(x["nom"], size=18, weight=ft.FontWeight.BOLD),
                                                      ft.Text(x["classe"], color=ft.Colors.GREY_700)], spacing=0,
                                                     expand=True)]),
              ft.Row([etiquette(texte_etat, couleur_etat)])),
        carte(*bloc_absences),
        carte(titre("المعلومات", ft.Icons.BADGE),
              info(ft.Icons.BADGE, f"رقم مسار (CNE): {x['cne']}"),
              info(ft.Icons.WC, f"الجنس: {x.get('sexe_nom') or 'غير محدد'}"),
              info(ft.Icons.CAKE, f"تاريخ الازدياد: {x['naissance'] or '–'}"),
              info(ft.Icons.FINGERPRINT, f"رقم البصمة: {x['empreinte_id'] or 'بدون'}"),
              info(ft.Icons.KEY, f"الرمز السري: {ltr(x['pin'])}"),
              info(ft.Icons.FACE, f"صور الوجه: {x['visages']}"),
              *(parents or [info(ft.Icons.FAMILY_RESTROOM, "لا يوجد حساب ولي أمر.")])),
        carte(titre("أيام الغياب (منذ بداية السنة)", ft.Icons.EVENT_BUSY),
              ft.Row(jours, wrap=True, run_spacing=6) if jours else etiquette("لا يوجد أي غياب.", VERT)),
        carte(titre("آخر عمليات الدخول", ft.Icons.FINGERPRINT),
              *(entrees or [ft.Text("لا شيء.", color=ft.Colors.GREY_700)])),
    ], retour=retour, actions=[
        ft.IconButton(icon=ft.Icons.EDIT, icon_color=ft.Colors.WHITE, tooltip="تعديل",
                      on_click=lambda ev: formulaire_eleve(e, x, retour=lambda: fiche_eleve(e, id_eleve, retour))),
        ft.IconButton(icon=ft.Icons.DELETE_OUTLINE, icon_color=ft.Colors.WHITE, tooltip="حذف",
                      on_click=lambda ev: e.confirmer("حذف التلميذ", f"تأكيد حذف {x['nom']}؟ سيُحذف معه سجل الدخول.",
                                                      supprimer, "حذف")),
    ])


def debloquer(e, x, apres):
    def oui():
        r = e.appel(api.debloquer, x["id"])
        if r:
            e.succes(r["message"])
            apres()

    e.confirmer("السماح بالدخول", f"{x['nom']}: الغياب يُحسب من جديد ابتداءً من اليوم.", oui, "السماح", VERT)


def formulaire_eleve(e, x=None, retour=None):
    """إضافة تلميذ (x=None) ولا التعديل. نفس الخانات ديال الموقع."""
    x = x or {}
    f = Formulaire(e.page)
    f.texte("prenom", "الاسم", x.get("prenom"))
    f.texte("nom", "النسب", x.get("nom_famille"))
    f.choix("sexe", "الجنس", SEXES, x.get("sexe"))          # للتقرير الشهري ديال مسطرة الغياب (ذكور/إناث)
    f.texte("cne", "رقم مسار (CNE)", x.get("cne"), capitalization=ft.TextCapitalization.CHARACTERS)
    f.choix("classe", "القسم", _classes(e), x.get("classe_id"))
    f.nombre("empreinte_id", "رقم البصمة", x.get("empreinte_id"), aide="يمكن تركه فارغاً، وإضافته لاحقاً.")
    f.date("date_naissance", "تاريخ الازدياد", x.get("date_naissance"))

    def apres(r):
        e.succes(r["message"])
        retour()

    bouton = ft.FilledButton(content="حفظ", icon=ft.Icons.CHECK,
                             on_click=lambda ev: f.envoyer(e, api.enregistrer_eleve, apres, x.get("id")))
    e.afficher("تعديل التلميذ" if x else "إضافة تلميذ", f.controles(bouton), retour=retour)


def importer(e, retour):
    """استيراد لائحة Excel من مسار: التلاميذ الجداد كيتزادو، واللي كاينين كيتحدثو."""
    choix = ft.Dropdown(label="القسم", value="", expand=True,
                        options=[ft.DropdownOption(key="", text="كما في الملف")] +
                        [ft.DropdownOption(key=str(i), text=n) for i, n in _classes(e)])
    etat = ft.Text(color=ft.Colors.GREY_700)
    resultat = ft.Column(spacing=10)

    async def choisir(ev):
        fichier = await choisir_fichier(e.page, extensions=["xlsx"])
        if not fichier:
            return
        bouton.disabled, etat.value = True, "جارٍ الاستيراد…"
        e.page.update()
        r = await asyncio.to_thread(e.appel, api.importer_massar, fichier[0], fichier[1], choix.value or "")
        bouton.disabled, etat.value = False, ""
        if r:
            e.succes(r["message"])
            resultat.controls = [carte(
                info(ft.Icons.CHECK_CIRCLE, r["message"], VERT, gras=True),
                ft.Text("الخطوة الموالية: أرقام البصمات للتلاميذ الجداد.", color=ft.Colors.GREY_700),
                ft.Row([ft.FilledButton(content="ترقيم تلقائي", icon=ft.Icons.NUMBERS,
                                        on_click=lambda ev: numeroter(e, r["classe"])),
                        ft.OutlinedButton(content=f"عرض القسم {r['nom']}",
                                          on_click=lambda ev: fiche_classe(e, r["classe"], lambda: importer(e, retour)))],
                       wrap=True))]
        e.page.update()

    bouton = ft.FilledButton(content="اختيار ملف Excel", icon=ft.Icons.UPLOAD_FILE, on_click=choisir)
    e.afficher("استيراد من مسار", [
        carte(titre("لائحة التلاميذ من مسار", ft.Icons.UPLOAD_FILE),
              ft.Text("حمّل لائحة القسم من مسار (Excel)، ثم اخترها هنا. التلاميذ الجدد يُضافون، "
                      "والموجودون يُحدَّثون (رقم البصمة يبقى).", color=ft.Colors.GREY_800),
              ft.Row([choix]), bouton, etat),
        resultat,
    ], retour=retour)


def numeroter(e, id_classe, apres=None):
    """«ترقيم تلقائي»: كل تلميذ بلا رقم بصمة كياخد أول رقم خاوي."""
    r = e.appel(api.numeroter, id_classe)
    if r:
        e.succes(f"{r['message']} ({r['nouveaux']} رقم جديد)")
        if apres:
            apres()


# ---------------------------------------------------------------- الأقسام
def classes(e):
    r = e.appel(api.classes_admin)
    if r is None:
        e.afficher("الأقسام", [vide("تعذر تحميل الأقسام.")], actions=e.boutons())
        return
    lignes = []
    for n in r["niveaux"]:
        lignes.append(ft.Text(n["niveau"], size=16, weight=ft.FontWeight.BOLD, color=BLEU))
        if not n["classes"]:
            lignes.append(ft.Text("لا توجد أقسام في هذا المستوى.", color=ft.Colors.GREY_700))
        for c in n["classes"]:
            lignes.append(carte(
                ft.Row([ft.Text(c["nom"], size=17, weight=ft.FontWeight.BOLD, expand=True),
                        ft.Text(f"التلاميذ: {c['eleves']}", color=ft.Colors.GREY_700),
                        ft.Icon(icon=ft.Icons.CHEVRON_LEFT, color=ft.Colors.GREY_500)]),
                ft.Row([etiquette(f"بدون بصمة: {c['sans_empreinte']}", ORANGE) if c["sans_empreinte"]
                        else etiquette("كل التلاميذ لديهم رقم بصمة", VERT)]),
                on_click=lambda ev, c=c: fiche_classe(e, c["id"], lambda: e.aller("classes"))))
    e.afficher("الأقسام", lignes, actions=e.boutons(),
               fab=ft.FloatingActionButton(icon=ft.Icons.ADD, bgcolor=BLEU, foreground_color=ft.Colors.WHITE,
                                           tooltip="إضافة قسم", on_click=lambda ev: ajouter_classe(e, r["choix"])))


def ajouter_classe(e, niveaux):
    niveau = ft.Dropdown(label="المستوى", value=niveaux[0], options=[ft.DropdownOption(key=n, text=n) for n in niveaux])
    nom = ft.TextField(label="اسم القسم", hint_text="مثلاً 1APIC-5", capitalization=ft.TextCapitalization.CHARACTERS)
    erreur = ft.Text(color=ROUGE)

    def valider(ev):
        try:
            r = api.ajouter_classe(e.token, niveau.value, nom.value.strip())
        except api.ErreurApi as err:
            if err.expire:
                e.erreur(err)
            erreur.value = str(err)
            e.page.update()
            return
        e.page.pop_dialog()
        e.succes(r["message"])
        e.aller("classes")

    e.page.show_dialog(ft.AlertDialog(
        title=ft.Text("إضافة قسم"), content=ft.Column([niveau, nom, erreur], tight=True, spacing=12),
        actions=[ft.TextButton(content="إلغاء", on_click=lambda ev: e.page.pop_dialog()),
                 ft.FilledButton(content="إضافة", on_click=valider)]))


def fiche_classe(e, id_classe, retour):
    """قسم واحد: اليوم، 30 يوم، والتلاميذ مع أرقام البصمات."""
    s = e.appel(api.classe_admin, id_classe)
    if s is None:
        return
    lignes = []
    for x in s["liste"]:
        texte, couleur = ETATS_JOUR.get(x["aujourdhui"], ("", GRIS))
        sous_titre = f"الغياب (30 يوماً): {x['absences']} س · التأخر: {x['retards']} · البصمة: {x['empreinte_id'] or '–'}"
        badges = [etiquette(texte, couleur)] + ([etiquette("ممنوع", ROUGE)] if x["bloque"] else [])
        lignes.append(ft.ListTile(title=ft.Text(x["nom"], weight=ft.FontWeight.W_600), subtitle=ft.Text(sous_titre),
                                  trailing=ft.Column(badges, spacing=4, tight=True,
                                                     horizontal_alignment=ft.CrossAxisAlignment.END),
                                  on_click=lambda ev, x=x: fiche_eleve(e, x["id"],
                                                                       lambda: fiche_classe(e, id_classe, retour))))
    bloc = [titre("أرقام البصمات", ft.Icons.FINGERPRINT)]
    if s["sans_empreinte"]:
        bloc += [ft.Text(f"{s['sans_empreinte']} تلميذ بدون رقم بصمة.", color=ORANGE),
                 ft.FilledButton(content="ترقيم تلقائي", icon=ft.Icons.NUMBERS,
                                 on_click=lambda ev: numeroter(e, id_classe, lambda: fiche_classe(e, id_classe, retour)))]
    else:
        bloc.append(ft.Text("كل التلاميذ لديهم رقم بصمة.", color=VERT))
    e.afficher(s["nom"], [
        carte(titre(f"التلاميذ: {s['eleves']}", ft.Icons.GROUPS), *resume_classe(s)),
        carte(*bloc),
        carte(*lignes, padding=4) if lignes else vide("لا يوجد أي تلميذ.", ft.Icons.PEOPLE),
    ], retour=retour, actions=[ft.IconButton(icon=ft.Icons.REFRESH, icon_color=ft.Colors.WHITE,
                                             on_click=lambda ev: fiche_classe(e, id_classe, retour))])
