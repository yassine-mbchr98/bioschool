"""الإدارة: مسطرة معالجة الغياب غير المبرر (دليل الحياة المدرسية 2008)، بحال الصفحة ديال الموقع:
تتبع التلاميذ، المراحل وشنو خاص يتدار فكل وحدة، المراسلات (كتطبع من المتصفح)، والتقرير الشهري للنيابة."""
import flet as ft

import api
from ecrans.commun import (BLEU, GRIS, ORANGE, ROUGE, VERT, carte, etiquette, info, ltr, ouvrir_lien, pastille, titre,
                           vide)

REFERENCE = [  # (مدة الغياب غير المبرر، الإجراء) بحال «المرجع» فالموقع
    ("يوم واحد (متقطع أو متصل)", "التوعية والتنبيه، يستأنف التلميذ الدراسة بعد التبرير، إخبار ولي الأمر."),
    ("يومان", "البحث في الأسباب وتتبعها من طرف أحد الأطر، واستدعاء ولي الأمر. عند التكرار: استدعاء ولي الأمر "
              "من جديد والتوقيع على التزام كتابي."),
    ("أسبوع (متقطع أو متصل)", "لجنة تتبع الغياب تلتقي التلميذ وولي أمره، ورسالة عادية إلى ولي الأمر. إذا رجع قبل "
                              "اليوم العاشر: إنذار وخصم 5 نقط من نقطة المواظبة والسلوك."),
    ("أسبوعان", "رسالة تذكيرية. إذا رجع قبل نهاية الأسبوع الثالث: توبيخ وخصم 10 نقط."),
    ("3 أسابيع متصلة", "اجتماع لجنة تتبع الغياب، ورسالة مضمونة تنذر بالتشطيب إذا لم يلتحق التلميذ خلال أسبوع."),
    ("شهر", "رسالة مضمونة تخبر بالتشطيب. يصبح نهائياً بقرار مجلس القسم في آخر السنة، ويمكن التراجع عنه."),
    ("الغياب المبرر", "يُبرَّر خلال الأيام الثلاثة الأولى من وقوعه. يمكن للإدارة استثنائياً قبول شهادة طبية بعد هذا "
                      "الأجل. ويُطلب الإدلاء بشهادة طبية لاستئناف الدراسة بعد مرض معدٍ."),
]


def _reference():
    lignes = []
    for duree, action in REFERENCE:
        lignes.append(ft.Column([ft.Text(duree, weight=ft.FontWeight.BOLD, color=BLEU),
                                 ft.Text(action, size=13)], spacing=2))
    lignes.append(ft.Text("تُحفظ جميع المراسلات في الملف المدرسي للتلميذ. قبول مبرر يلغي المراحل التي لم تُنجز بعد "
                          "لنفس الفترة.", size=12, color=ft.Colors.GREY_700))
    return carte(ft.ExpansionTile(
        title=ft.Text("المرجع: الإجراءات حسب مدة الغياب", weight=ft.FontWeight.BOLD),
        leading=ft.Icon(icon=ft.Icons.MENU_BOOK), controls_padding=ft.Padding.only(left=12, right=12, bottom=12),
        controls=[ft.Column(lignes, spacing=10)]), padding=4)


# ---------------------------------------------------------------- الصفحة
def procedure(e, statut="a_faire", classe="", eleve=""):
    r = e.appel(api.procedure, statut, classe or None, eleve or None)
    if r is None:
        e.afficher("مسطرة الغياب", [vide("تعذر تحميل مسطرة الغياب.")], actions=e.boutons())
        return
    classe, nb = r["classe"], r["nb"]
    if not classe and not r["eleve"]:
        e.compteur("mesures", nb["a_faire"])          # العدد ديال القائمة
    choix = ft.Dropdown(label="القسم", value=str(classe), dense=True, expand=True,
                        options=[ft.DropdownOption(key="", text="كل الأقسام")] +
                        [ft.DropdownOption(key=str(c["id"]), text=c["nom"]) for c in r["classes"]],
                        on_select=lambda ev: e.aller("procedure", statut=statut, classe=ev.control.value or ""))
    entete = [
        ft.Text("حسب دليل الحياة المدرسية (2008، الصفحات 98 إلى 101). يُحسب الغياب غير المبرر بالأيام منذ آخر مبرر "
                "مقبول: يوم كامل = 1، صباح أو مساء كامل = نصف يوم. «الأسبوع» = عدد أيام الدراسة في الأسبوع حسب "
                "استعمال زمن القسم.", size=13, color=ft.Colors.GREY_800),
        ft.Row([choix, ft.FilledTonalButton(content="التقرير الشهري", icon=ft.Icons.SUMMARIZE,
                                            on_click=lambda ev: rapport(e))]),
    ]
    if r["eleve"]:
        x = r["eleve"]
        entete.append(ft.Row([ft.OutlinedButton(content=f"{x['nom']} ({x['classe']})", icon=ft.Icons.CLOSE,
                                                tooltip="إلغاء التصفية",
                                                on_click=lambda ev: e.aller("procedure", statut=statut,
                                                                            classe=classe))]))
    entete.append(_reference())

    # التتبع: كل تلميذ عندو غياب غير مبرر فالعداد الحالي
    suivi = []
    for s in r["suivi"]:
        badges = [etiquette(f"{ltr(s['total'])} أيام غير مبررة", ROUGE), etiquette(f"متصلة الآن: {s['serie']}", GRIS)]
        if s["points"]:
            badges.append(etiquette(f"-{s['points']} نقط", ROUGE))
        if s["attente"]:
            badges.append(etiquette("مبرر في الانتظار", ORANGE))
        suivi.append(ft.Container(
            content=ft.Column([
                ft.Row([ft.Column([ft.Text(s["eleve"], weight=ft.FontWeight.W_600),
                                   ft.Text(f"{s['classe']} | منذ {ltr(s['depuis'])} | آخر مرحلة: {s['derniere']}",
                                           size=12, color=ft.Colors.GREY_700)], spacing=0, expand=True),
                        ft.Icon(icon=ft.Icons.CHEVRON_LEFT, color=ft.Colors.GREY_500)]),
                ft.Row(badges, wrap=True, run_spacing=6)], spacing=4),
            padding=6, border_radius=8, ink=True,
            on_click=lambda ev, s=s: e.aller("procedure", statut="tout", classe=classe, eleve=str(s["eleve_id"]))))
    if r["suivi"]:
        semaines = sorted({s["semaine"] for s in r["suivi"]})
        suivi.append(ft.Text("الأسبوع = " + " أو ".join(ltr(n) for n in semaines) + " أيام دراسة (حسب استعمال الزمن).",
                             size=12, color=ft.Colors.GREY_700))

    choix_statut = ft.Row([ft.SegmentedButton(
        segments=[ft.Segment(value="a_faire", label=ft.Text(f"للإنجاز ({nb['a_faire']})")),
                  ft.Segment(value="fait", label=ft.Text(f"منجزة ({nb['fait']})")),
                  ft.Segment(value="tout", label=ft.Text("الكل"))],
        selected=[r["statut"]], show_selected_icon=False,
        style=ft.ButtonStyle(padding=ft.Padding.symmetric(horizontal=8)),
        on_change=lambda ev: e.aller("procedure", statut=ev.control.selected[0], classe=classe, eleve=eleve))],
        scroll=ft.ScrollMode.AUTO)
    cartes = [_carte_mesure(e, m) for m in r["mesures"]]
    e.afficher("مسطرة الغياب", [
        *entete,
        carte(titre("تتبع التلاميذ (الفترة الحالية)", ft.Icons.PERSON_SEARCH),
              *(suivi or [vide("لا يوجد غياب غير مبرر بأيام كاملة حالياً.", ft.Icons.SENTIMENT_SATISFIED)])),
        ft.Text("الإجراءات", size=16, weight=ft.FontWeight.BOLD),
        choix_statut,
        *(cartes or [vide("لا توجد إجراءات هنا.", ft.Icons.TASK_ALT)]),
    ], actions=e.boutons())


def _carte_mesure(e, m):
    """مرحلة: التلميذ، شحال من يوم، شنو خاص يتدار، المراسلة، و«تم»."""
    badges = [etiquette(f"{ltr(m['jours'])} أيام غير مبررة", ROUGE)]
    if m["points"]:
        badges.append(etiquette(f"-{m['points']} نقط", ROUGE))
    if m["justif_attente"]:
        badges.append(etiquette("مبرر في الانتظار", ORANGE))
    lignes = [
        ft.Row([ft.Text(m["etape_nom"], size=16, weight=ft.FontWeight.BOLD, expand=True),
                ft.Text(ltr(m["jour"]), color=ft.Colors.GREY_700)]),
        info(ft.Icons.PERSON, f"{m['eleve']} · {m['classe']}"),
        ft.Row(badges, wrap=True, run_spacing=6),
        info(ft.Icons.ASSIGNMENT, m["action"], BLEU),
    ]
    if m["fait"]:
        lignes.append(ft.Row([pastille("منجز", VERT),
                              ft.Text(f"{m['fait_par']} · {ltr(m['fait_le'])}", size=12, color=ft.Colors.GREY_700,
                                      expand=True)]))
        if m["note"]:
            lignes.append(info(ft.Icons.NOTES, m["note"], GRIS))
    else:
        lignes.append(ft.Row([pastille("للإنجاز", ORANGE)]))

    async def courrier(ev):
        await ouvrir_lien(e.page, m["courrier"])

    boutons = [ft.OutlinedButton(content="المراسلة (طباعة)", icon=ft.Icons.PRINT, on_click=courrier)]
    if not m["fait"]:
        boutons.append(ft.FilledButton(content="تم", icon=ft.Icons.CHECK, style=ft.ButtonStyle(bgcolor=VERT),
                                       on_click=lambda ev: marquer(e, m)))
    lignes.append(ft.Row(boutons, wrap=True, spacing=10))
    return carte(*lignes)


def marquer(e, m):
    """الإدارة دارت الإجراء: كيتسجل فالملف ديال التلميذ (مع ملاحظة اختيارية)."""
    def envoyer(note):
        r = e.appel(api.mesure_fait, m["id"], note)
        if r:
            e.succes(r["message"])
            e.recharger()

    e.demander_texte(f"تم: {m['etape_nom']} – {m['eleve']}", "ملاحظة (اختياري)", envoyer, "تم", VERT)


# ---------------------------------------------------------------- التقرير الشهري
def rapport(e, mois=""):
    retour = lambda: e.aller("procedure")       # noqa: E731
    r = e.appel(api.rapport_absences, mois or None)
    if r is None:
        e.afficher("التقرير الشهري", [vide("تعذر تحميل التقرير.")], retour=retour)
        return
    choix = ft.Dropdown(label="الشهر", value=r["mois"], dense=True,
                        options=[ft.DropdownOption(key=x["valeur"], text=x["nom"]) for x in r["mois_choix"]],
                        on_select=lambda ev: rapport(e, ev.control.value))

    async def imprimer(ev):
        await ouvrir_lien(e.page, r["imprimer"])

    entete = [
        ft.Text("الإحصاء الشهري للتلاميذ المتغيبين والمشطب عليهم", size=17, weight=ft.FontWeight.BOLD),
        ft.Text(f"شهر {r['mois_nom']} – يُرفع إلى النيابة الإقليمية (المرحلة الثالثة من المسطرة، نموذج ص 194).",
                size=13, color=ft.Colors.GREY_800),
        ft.Row([choix, ft.FilledButton(content="طباعة", icon=ft.Icons.PRINT, on_click=imprimer)], wrap=True),
    ]
    n = r["sans_sexe"]
    if n:
        entete.append(carte(info(ft.Icons.WARNING_AMBER, (
            "تلميذ واحد بدون جنس محدد: يُحسب في المجموع فقط." if n == 1 else
            f"{n} تلاميذ بدون جنس محدد: يُحسبون في المجموع فقط.") + " حدده في بطاقة التلميذ.", ORANGE),
            couleur=ft.Colors.AMBER_50))

    tableaux = []
    for i, c in enumerate(r["categories"]):
        lignes = [ft.Row([ft.Text("المستوى", expand=2, size=13, color=ft.Colors.GREY_700)] +
                         [ft.Text(t, expand=1, size=13, color=ft.Colors.GREY_700, text_align=ft.TextAlign.CENTER)
                          for t in ("ذكور", "إناث", "المجموع")]), ft.Divider(height=1)]
        for x in r["lignes"]:
            gras = ft.FontWeight.BOLD if x["total"] else None
            lignes.append(ft.Row([ft.Text(x["niveau"], expand=2, weight=gras)] +
                                 [ft.Text(str(v), expand=1, weight=gras, text_align=ft.TextAlign.CENTER)
                                  for v in x["cellules"][i]]))
        tableaux.append(carte(titre(c["nom"], ft.Icons.GROUPS), *lignes))

    details = []
    for d in r["details"]:
        details.append(ft.Container(
            content=ft.Row([ft.Column([ft.Text(d["eleve"], weight=ft.FontWeight.W_600),
                                       ft.Text(f"{d['classe']} · {d['sexe']}", size=12, color=ft.Colors.GREY_700)],
                                      spacing=0, expand=True),
                            ft.Column([etiquette(d["etape"], ROUGE), ft.Text(ltr(d["jour"]), size=12,
                                                                            color=ft.Colors.GREY_700)],
                                      spacing=2, horizontal_alignment=ft.CrossAxisAlignment.END)]),
            padding=6, border_radius=8, ink=True,
            on_click=lambda ev, d=d: e.aller("procedure", statut="tout", eleve=str(d["eleve_id"]))))
    e.afficher("التقرير الشهري", [
        *entete, *tableaux,
        ft.Text("كل تلميذ يُحسب مرة واحدة، في أعلى مرحلة وصلها خلال الشهر. الأسبوع = أيام الدراسة في الأسبوع حسب "
                "استعمال زمن القسم.", size=12, color=ft.Colors.GREY_700),
        carte(titre("التلاميذ المعنيون", ft.Icons.PERSON_SEARCH),
              *(details or [vide("لا يوجد أي تلميذ متغيب لمدة أسبوع أو أكثر خلال هذا الشهر.",
                                 ft.Icons.SENTIMENT_SATISFIED)])),
        ft.Text("الطباعة: تُفتح الصفحة في المتصفح (الرابط صالح ساعتين)، فيها خانات «أسباب الغياب» و«الإجراءات المتخذة» "
                "و«المقترحات والتوصيات».", size=12, color=ft.Colors.GREY_700),
    ], retour=retour, actions=[ft.IconButton(icon=ft.Icons.REFRESH, icon_color=ft.Colors.WHITE,
                                             on_click=lambda ev: rapport(e, r["mois"]))])
