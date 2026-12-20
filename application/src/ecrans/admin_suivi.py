"""الإدارة: سجل الدخول، الإحصائيات، التقارير (مع Excel)، المبررات ديال أولياء الأمور، وطلبات الغياب ديال الأساتذة."""
import flet as ft

import api
from ecrans.commun import (BLEU, BLEU_NUIT, GRIS, ORANGE, ROUGE, STATUTS, VERT, boutons_decision, carte,
                           choisir_date, date_iso, etiquette, info, kpi, ltr, ouvrir_lien, pastille, titre, vide)


# ---------------------------------------------------------------- سجل الدخول
def pointages(e, jour=""):
    r = e.appel(api.pointages, jour)
    if r is None:
        e.afficher("سجل الدخول", [vide("تعذر تحميل السجل.")], actions=e.boutons())
        return
    lignes = [ft.Row([ft.Text(ltr(p["heure"]), width=50, weight=ft.FontWeight.BOLD),
                      ft.Column([ft.Text(p["eleve"], weight=ft.FontWeight.W_600),
                                 ft.Text(p["classe"], size=12, color=ft.Colors.GREY_700)], spacing=0, expand=True),
                      etiquette(f"متأخر {p['retard']} دقيقة" if p["retard"] else "في الوقت",
                                ORANGE if p["retard"] else VERT)]) for p in r["pointages"]]
    e.afficher("سجل الدخول", [
        ft.Row([ft.Icon(icon=ft.Icons.CALENDAR_TODAY, color=BLEU, size=20),
                ft.Text(r["titre"], weight=ft.FontWeight.BOLD, expand=True),
                ft.TextButton(content="تغيير اليوم", on_click=lambda ev: choisir_date(
                    e.page, r["date"], lambda d: e.aller("pointages", jour=date_iso(d))))]),
        ft.Row([etiquette(f"عمليات الدخول: {r['nb']}", BLEU), etiquette(f"المتأخرون: {r['nb_retards']}", ORANGE)],
               wrap=True),
        carte(*lignes) if lignes else vide("لم يُسجَّل أي دخول في هذا اليوم.", ft.Icons.FINGERPRINT),
    ], actions=e.boutons())


# ---------------------------------------------------------------- الإحصائيات
def _barre(nom, valeur, maximum, couleur, texte=None, largeur=96):
    """سطر ديال المبيان: الاسم، الشريط، والقيمة."""
    return ft.Row([
        ft.Text(nom, width=largeur, size=13, max_lines=2),
        ft.Container(content=ft.ProgressBar(value=min(valeur / maximum, 1) if maximum else 0, color=couleur,
                                            bgcolor=ft.Colors.GREY_200, bar_height=12, border_radius=6), expand=True),
        ft.Text(ltr(texte if texte is not None else valeur), width=58, size=13, text_align=ft.TextAlign.END),
    ], spacing=8)


def _dernier(valeurs):
    """آخر قيمة ماشي None (الأسبوع اللي فات)."""
    return next((v for v in reversed(valeurs) if v is not None), None)


def statistiques(e):
    r = e.appel(api.statistiques)
    if r is None:
        e.afficher("الإحصائيات", [vide("تعذر تحميل الإحصائيات.")], actions=e.boutons())
        return
    k, g = r["kpi"], r["graphes"]
    # نسبة الحضور ديال الأسبوع الأخير لكل قسم
    taux = [(c["nom"], _dernier(c["taux"])) for c in g["classes"]]
    lignes_taux = [_barre(n, t, 100, VERT, f"{t}%") for n, t in taux if t is not None]
    # الدخول حسب القسم: في الوقت / متأخر / غاب
    rep = g["repartition"]
    lignes_rep = []
    for i, nom in enumerate(rep["classes"]):
        parts = [(rep["a_l_heure"][i], VERT), (rep["retard"][i], ORANGE), (rep["absent"][i], ROUGE)]
        total = sum(n for n, _c in parts)
        if not total:
            continue
        lignes_rep.append(ft.Row([
            ft.Text(nom, width=96, size=13),
            ft.Row([ft.Container(bgcolor=c, height=14, expand=n, border_radius=3) for n, c in parts if n],
                   spacing=2, expand=True),
            ft.Text(ltr(f"{round(100 * parts[0][0] / total)}%"), width=46, size=13, text_align=ft.TextAlign.END)],
            spacing=8))
    legende = ft.Row([etiquette("في الوقت", VERT), etiquette("متأخر", ORANGE), etiquette("غاب حصة على الأقل", ROUGE)],
                     wrap=True, run_spacing=6)
    # كل شهر
    max_h = max(g["heures_mois"] or [0]) or 1
    max_r = max(g["retards_mois"] or [0]) or 1
    mois_h = [_barre(m, h, max_h, ROUGE) for m, h in zip(g["mois"], g["heures_mois"])]
    mois_r = [_barre(m, n, max_r, ORANGE) for m, n in zip(g["mois"], g["retards_mois"])]
    # وقت الوصول (دقائق قبل/بعد بداية الحصة الأولى)
    a = g["arrivees"]
    max_a = max(a["nombre"] or [0]) or 1
    colonnes = [ft.Column([ft.Container(height=max(2, round(90 * n / max_a)), bgcolor=VERT if m <= a["marge"] else ORANGE,
                                        border_radius=2, tooltip=f"{m} د: {n}")],
                          alignment=ft.MainAxisAlignment.END, expand=True, spacing=0)
                for m, n in zip(a["minutes"], a["nombre"])]
    histogramme = ft.Column([
        ft.Container(content=ft.Row(colonnes, spacing=2, vertical_alignment=ft.CrossAxisAlignment.END), height=96),
        ft.Row([ft.Text(ltr(f"{a['minutes'][0]} د"), size=12, color=ft.Colors.GREY_700),
                ft.Text("بداية الحصة", size=12, color=ft.Colors.GREY_700, expand=True, text_align=ft.TextAlign.CENTER),
                ft.Text(ltr(f"+{a['minutes'][-1]} د"), size=12, color=ft.Colors.GREY_700)]),
    ], spacing=4, rtl=False)
    # التلاميذ اللي غابو بزاف
    max_e = max(g["eleves"]["heures"] or [0]) or 1
    eleves = [_barre(n, h, max_e, ROUGE, f"{h} س", largeur=150)
              for n, h in list(zip(g["eleves"]["noms"], g["eleves"]["heures"]))[:10]]
    # حضور الأساتذة كل أسبوع (آخر 8)
    profs = [(s, t) for s, t in zip(g["semaines"], g["profs"]) if t is not None][-8:]
    lignes_profs = [_barre(f"أسبوع {ltr(s)}", t, 100, BLEU, f"{t}%") for s, t in profs]
    e.afficher("الإحصائيات", [
        ft.Text("منذ بداية السنة الدراسية حتى البارحة. أيام العطل لا تُحسب.", color=ft.Colors.GREY_700),
        ft.ResponsiveRow([kpi(f"{k['taux']}%", "نسبة الحضور", ft.Icons.HOW_TO_REG, VERT),
                          kpi(k["retards"], "التأخرات", ft.Icons.ALARM, ORANGE),
                          kpi(k["heures"], "ساعات الغياب", ft.Icons.PERSON_REMOVE, ROUGE),
                          kpi(k["justificatifs"], "مبررات في الانتظار", ft.Icons.DESCRIPTION, BLEU_NUIT)],
                         spacing=10, run_spacing=10),
        carte(titre("نسبة الحضور (آخر أسبوع) حسب القسم", ft.Icons.SHOW_CHART),
              *(lignes_taux or [vide("لا توجد معطيات بعد.", ft.Icons.SHOW_CHART)])),
        carte(titre("الدخول حسب القسم", ft.Icons.STACKED_BAR_CHART), legende,
              *(lignes_rep or [vide("لا توجد معطيات بعد.", ft.Icons.STACKED_BAR_CHART)])),
        carte(titre("ساعات الغياب كل شهر", ft.Icons.BAR_CHART), *mois_h),
        carte(titre("التأخرات كل شهر", ft.Icons.ALARM), *mois_r),
        carte(titre("وقت الوصول إلى الباب", ft.Icons.DOOR_FRONT_DOOR),
              ft.Text(f"بالدقائق قبل أو بعد بداية الحصة الأولى. بعد {a['marge']} دقائق يكون التلميذ متأخراً.", size=13,
                      color=ft.Colors.GREY_700), histogramme),
        carte(titre("ساعات الغياب حسب التلميذ", ft.Icons.PERSON_REMOVE),
              *(eleves or [vide("لم يغب أي تلميذ.", ft.Icons.VERIFIED)])),
        carte(titre("حضور الأساتذة كل أسبوع", ft.Icons.BADGE),
              *(lignes_profs or [vide("لا توجد معطيات بعد.", ft.Icons.BADGE)])),
    ], actions=e.boutons())


# ---------------------------------------------------------------- التقارير
def rapports(e, mois=None):
    r = e.appel(api.rapports, mois)
    if r is None:
        e.afficher("التقارير", [vide("تعذر تحميل التقرير.")], actions=e.boutons())
        return
    choix = ft.Dropdown(label="الشهر", value=str(r["mois"]), dense=True,
                        options=[ft.DropdownOption(key=str(n), text=nom) for n, nom in r["mois_liste"]],
                        on_select=lambda ev: e.aller("rapports", mois=ev.control.value))

    async def excel(ev):
        await ouvrir_lien(e.page, r["excel"])

    lignes = [ft.Row([ft.Text(x["classe"], width=72, weight=ft.FontWeight.BOLD),
                      ft.Text(str(x["retards"]), expand=True, text_align=ft.TextAlign.CENTER),
                      ft.Text(str(x["minutes"]), expand=True, text_align=ft.TextAlign.CENTER),
                      ft.Text(str(x["absences"]), expand=True, text_align=ft.TextAlign.CENTER)]) for x in r["lignes"]]
    entete = ft.Row([ft.Text("القسم", width=72, color=ft.Colors.GREY_700, size=13),
                     *[ft.Text(t, expand=True, text_align=ft.TextAlign.CENTER, color=ft.Colors.GREY_700, size=13)
                       for t in ("التأخرات", "دقائق التأخر", "ساعات الغياب")]])
    e.afficher("التقارير", [
        ft.Row([choix]),
        ft.Row([etiquette(f"عدد التأخرات: {r['total']}", ORANGE), etiquette(f"مجموع الدقائق: {r['minutes']}", ORANGE),
                etiquette(f"ساعات الغياب: {r['absences']}", ROUGE)], wrap=True, run_spacing=6),
        carte(entete, ft.Divider(height=1), *lignes),
        ft.FilledButton(content="تحميل Excel", icon=ft.Icons.DOWNLOAD, on_click=excel),
    ], actions=e.boutons())


# ---------------------------------------------------------------- المبررات والغياب ديال الأساتذة
def _filtre(e, section, nb, statut):
    return ft.Row([ft.SegmentedButton(
        segments=[ft.Segment(value="en_attente", label=ft.Text(f"في الانتظار ({nb['en_attente']})")),
                  ft.Segment(value="accepte", label=ft.Text(f"مقبول ({nb['accepte']})")),
                  ft.Segment(value="refuse", label=ft.Text(f"مرفوض ({nb['refuse']})")),
                  ft.Segment(value="tous", label=ft.Text("الكل"))],
        selected=[statut or "tous"], show_selected_icon=False,
        style=ft.ButtonStyle(padding=ft.Padding.symmetric(horizontal=8)),
        on_change=lambda ev: e.aller(section, statut="" if ev.control.selected[0] == "tous" else ev.control.selected[0]))],
        scroll=ft.ScrollMode.AUTO)


def _bouton_fichier(e, lien, texte="الملف"):
    async def ouvrir(ev):
        await ouvrir_lien(e.page, lien)

    return ft.TextButton(content=texte, icon=ft.Icons.ATTACH_FILE, on_click=ouvrir)


def _decision(e, fonction, objet, decision, nom):
    """القبول ولا الرفض مع ملاحظة الإدارة (اختيارية)."""
    def envoyer(remarque):
        r = e.appel(fonction, objet["id"], decision, remarque)
        if r:
            e.message(r["message"], VERT if r["statut"] == "accepte" else ORANGE, 6000)
            e.recharger()

    oui = decision == "accepter"
    e.demander_texte(("قبول" if oui else "رفض") + f": {nom}", "ملاحظة الإدارة (اختيارية)", envoyer,
                     "قبول" if oui else "رفض", VERT if oui else ROUGE)


def _etat(objet):
    texte, couleur = STATUTS[objet["statut"]]
    if objet.get("traite_par"):
        texte += f" ({objet['traite_par']})"
    lignes = [ft.Row([pastille(texte, couleur)])]
    if objet.get("remarque"):
        lignes.append(info(ft.Icons.QUESTION_ANSWER, f"ملاحظة الإدارة: {objet['remarque']}", GRIS))
    return lignes


def justificatifs(e, statut="en_attente"):
    r = e.appel(api.justificatifs, statut)
    if r is None:
        e.afficher("المبررات", [vide("تعذر تحميل المبررات.")], actions=e.boutons())
        return
    cartes = []
    for j in r["justificatifs"]:
        lignes = [
            ft.Row([ft.Text(j["eleve"], size=17, weight=ft.FontWeight.BOLD, expand=True),
                    ft.Text(j["classe"], color=ft.Colors.GREY_700)]),
            info(ft.Icons.FAMILY_RESTROOM, (j["parent"] or "–") + (f" · {ltr(j['telephone'])}" if j["telephone"] else "")),
            info(ft.Icons.SCHEDULE, f"أُرسل {ltr(j['envoye_le'])} · {j['nb_absences']} ساعات غياب منذ {j['depuis']}"),
        ]
        d = j.get("delai")
        if d:                                    # الأجل: 3 أيام من أول غياب (بحال الموقع)
            lignes.append(ft.Row([etiquette(f"داخل الأجل ({d['jours']} يوم)", VERT) if d["ok"] else
                                  etiquette(f"خارج الأجل ({d['jours']} يوم)", ROUGE)]))
            if not d["ok"]:
                lignes.append(ft.Text(f"الأجل: {r.get('delai_max', 3)} أيام من أول غياب. يمكن استثنائياً قبول شهادة طبية.",
                                      size=12, color=ft.Colors.GREY_700))
        if j["motif"]:
            lignes.append(info(ft.Icons.DESCRIPTION, j["motif"]))
        if j["fichier"]:
            lignes.append(ft.Row([_bouton_fichier(e, j["fichier"])]))
        if j["statut"] == "en_attente":
            lignes.append(ft.Row(boutons_decision(
                lambda j=j: _decision(e, api.decider_justificatif, j, "accepter", j["eleve"]),
                lambda j=j: _decision(e, api.decider_justificatif, j, "refuser", j["eleve"])), spacing=10))
            lignes.append(ft.Text("القبول يُعيد عداد الغياب إلى الصفر (الباب يُفتح).", size=12, color=ft.Colors.GREY_700))
        else:
            lignes += _etat(j)
        cartes.append(carte(*lignes))
    e.afficher("المبررات", [_filtre(e, "justificatifs", r["nb"], statut),
                            *(cartes or [vide("لا توجد أي مبررات هنا.", ft.Icons.DESCRIPTION)])], actions=e.boutons())


def absences_profs(e, statut="en_attente"):
    r = e.appel(api.absences_profs, statut)
    if r is None:
        e.afficher("غياب الأساتذة", [vide("تعذر تحميل الطلبات.")], actions=e.boutons())
        return
    cartes = []
    for a in r["absences"]:
        lignes = [
            ft.Text(a["prof"], size=17, weight=ft.FontWeight.BOLD),
            info(ft.Icons.EVENT_BUSY, f"من {ltr(a['debut'])} إلى {ltr(a['fin'])} ({a['nb_jours']} أيام)", gras=True),
            ft.Row([etiquette(c, BLEU) for c in a["classes"]] or [ft.Text("لا توجد حصص في هذه المدة.",
                                                                          color=ft.Colors.GREY_700)],
                   wrap=True, run_spacing=6),
            info(ft.Icons.DESCRIPTION, a["motif"]),
            info(ft.Icons.SCHEDULE, f"أُرسل {ltr(a['envoye_le'])}", GRIS),
        ]
        if a["fichier"]:
            lignes.append(ft.Row([_bouton_fichier(e, a["fichier"], "الوثيقة")]))
        if a["statut"] == "en_attente":
            lignes.append(ft.Row(boutons_decision(
                lambda a=a: _decision(e, api.decider_absence, a, "accepter", a["prof"]),
                lambda a=a: _decision(e, api.decider_absence, a, "refuser", a["prof"])), spacing=10))
            lignes.append(ft.Text("القبول يُرسل إشعاراً إلى الأستاذ وإلى أولياء أمور التلاميذ المعنيين.", size=12,
                                  color=ft.Colors.GREY_700))
        else:
            lignes += _etat(a)
        cartes.append(carte(*lignes))
    e.afficher("غياب الأساتذة", [_filtre(e, "absences_profs", r["nb"], statut),
                                 *(cartes or [vide("لا توجد أي طلبات هنا.", ft.Icons.PERSON_OFF)])], actions=e.boutons())
