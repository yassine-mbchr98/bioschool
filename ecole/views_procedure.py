"""صفحات الإدارة ديال مسطرة الغياب: المراحل، المراسلات (للطباعة)، والتقرير الشهري للنيابة (ص 194)."""
from datetime import date

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext, pgettext_lazy
from django.views.decorators.http import require_POST

from .models import Classe, Eleve, Justificatif, MesureAbsence
from .outils import admin_requis
from .procedure_absences import ACTIONS, parcours, synchroniser

MOIS = [  # أسماء الشهور (بالفرنسية فالموقع ملي كتكون اللغة الفرنسية)
    pgettext_lazy("شهر", "يناير"), pgettext_lazy("شهر", "فبراير"), pgettext_lazy("شهر", "مارس"), pgettext_lazy("شهر", "أبريل"),
    pgettext_lazy("شهر", "ماي"), pgettext_lazy("شهر", "يونيو"), pgettext_lazy("شهر", "يوليوز"), pgettext_lazy("شهر", "غشت"),
    pgettext_lazy("شهر", "شتنبر"), pgettext_lazy("شهر", "أكتوبر"), pgettext_lazy("شهر", "نونبر"), pgettext_lazy("شهر", "دجنبر"),
]


def donnees_procedure(statut="a_faire", classe="", eleve=""):
    """المراحل (حسب الفلتر) والتتبع ديال التلاميذ. الموقع (procedure) والتطبيق (views_app_procedure) كيستعملوها."""
    synchroniser()
    classe = classe if str(classe).isdigit() else ""          # رقم ولا والو (باش ما يطيحش الفلتر)
    eleve = eleve if str(eleve).isdigit() else ""
    liste = MesureAbsence.objects.select_related("eleve__classe", "fait_par")
    if classe:
        liste = liste.filter(eleve__classe_id=classe)
    if eleve:
        liste = liste.filter(eleve_id=eleve)
    nb = {"a_faire": liste.filter(fait=False).count(), "fait": liste.filter(fait=True).count()}
    if statut == "a_faire":
        liste = liste.filter(fait=False)
    elif statut == "fait":
        liste = liste.filter(fait=True)
    attente = set(Justificatif.objects.filter(statut="en_attente").values_list("eleve_id", "depuis"))
    lignes = []
    for m in liste[:300]:
        m.action, m.courrier = ACTIONS[m.etape]
        m.justif_attente = (m.eleve_id, m.depuis) in attente
        lignes.append(m)

    # التتبع: كل تلميذ عندو غياب غير مبرر فالعداد الحالي
    suivi = []
    eleves = Eleve.objects.select_related("classe")
    if classe:
        eleves = eleves.filter(classe_id=classe)
    for e in eleves:
        p = parcours(e)
        if p["total"]:
            points = sum(MesureAbsence.objects.filter(eleve=e).values_list("points", flat=True))
            suivi.append({"eleve": e, "total": p["total"], "serie": p["serie"], "semaine": p["semaine"],
                          "derniere": p["etapes"][-1][0] if p["etapes"] else None, "points": points,
                          "attente": (e.pk, e.absences_depuis) in attente})
    suivi.sort(key=lambda x: -x["total"])
    etapes = dict(MesureAbsence.ETAPES)
    for s in suivi:
        s["derniere_nom"] = etapes.get(s["derniere"], "–")
    return {
        "lignes": lignes, "nb": nb, "statut": statut, "classe": classe, "eleve": eleve,
        "classes": Classe.objects.all(), "suivi": suivi,
        "eleve_choisi": Eleve.objects.filter(pk=eleve).first() if eleve else None,
    }


@admin_requis
def procedure(request):
    return render(request, "procedure_absences.html", donnees_procedure(
        request.GET.get("statut", "a_faire"), request.GET.get("classe", ""), request.GET.get("eleve", "")))


def marquer_fait(m, utilisateur, note=""):
    """الإدارة دارت الإجراء (الموقع والتطبيق)."""
    m.fait = True
    m.fait_le = timezone.now()
    m.fait_par = utilisateur
    m.note = str(note or "")[:255]
    m.save()


@admin_requis
@require_POST
def mesure_fait(request, pk):
    m = get_object_or_404(MesureAbsence, pk=pk)
    marquer_fait(m, request.user, request.POST.get("note", ""))
    messages.success(request, gettext("تم تسجيل الإجراء في ملف التلميذ."))
    suivant = request.POST.get("suivant", "")
    sur = url_has_allowed_host_and_scheme(suivant, allowed_hosts={request.get_host()})     # ماشي «//موقع-آخر»
    return redirect(suivant if suivant.startswith("/") and sur else "procedure_absences")


def _accord(eleve):
    """الكلمات حسب الجنس."""
    if eleve.sexe == "F":
        return {"enfant": "ابنتكم", "il": "تغيبت", "lui": "ها", "eleve": "التلميذة", "retour": "التحاقها", "mon": "ابنتي"}
    if eleve.sexe == "M":
        return {"enfant": "ابنكم", "il": "تغيب", "lui": "ه", "eleve": "التلميذ", "retour": "التحاقه", "mon": "ابني"}
    return {"enfant": "ابنكم(ابنتكم)", "il": "تغيب(ت)", "lui": "ه(ها)", "eleve": "التلميذ(ة)", "retour": "التحاقه(ها)", "mon": "ابني(ابنتي)"}


def _jours(n):
    """2.5 -> «2.5 يوم»، 1 -> «يوم واحد»، 2 -> «يومين»، 5 -> «5 أيام»، 12 -> «12 يوماً»."""
    if not float(n).is_integer():
        return f"{n} يوم"
    n = int(n)
    return {1: "يوم واحد", 2: "يومين"}.get(n) or (f"{n} أيام" if n <= 10 else f"{n} يوماً")


@admin_requis
def courrier(request, pk):
    m = get_object_or_404(MesureAbsence.objects.select_related("eleve__classe"), pk=pk)
    e, a = m.eleve, _accord(m.eleve)
    nom, classe, jour = str(e), e.classe.nom, m.jour.strftime("%d/%m/%Y")
    duree = _jours(m.jours)
    textes = {
        "information": ("إخبار بغياب",
                        f"نخبركم أن {a['enfant']} {a['eleve']} {nom} (القسم {classe}) {a['il']} عن الدراسة دون مبرر "
                        f"(آخر غياب بتاريخ {jour}). نرجو منكم تبرير هذا الغياب داخل أجل ثلاثة أيام، "
                        f"وحث{a['lui']} على المواظبة."),
        "convocation": ("استدعاء ولي الأمر",
                        f"نظراً لتغيب {a['enfant']} {a['eleve']} {nom} (القسم {classe}) عن الدراسة لمدة {duree} دون مبرر، "
                        "نطلب منكم الحضور إلى المؤسسة يوم ................ على الساعة ........ "
                        "للتداول في أسباب هذا الغياب."),
        "engagement": ("التزام ولي الأمر",
                       f"أنا الموقع(ة) أسفله ........................................ ولي أمر {a['eleve']} {nom} "
                       f"(القسم {classe})، بعد اطلاعي على تكرار غياب {a['mon']} دون مبرر "
                       f"({duree})، ألتزم بالسهر على مواظبت{a['lui']} على الدراسة واحترام مواعيدها."),
        "lettre_ordinaire": ("رسالة حول الغياب",
                             f"نخبركم أن {a['enfant']} {a['eleve']} {nom} (القسم {classe}) {a['il']} عن الدراسة "
                             f"لمدة أسبوع ({duree}) دون مبرر. لذا ندعوكم للحضور رفقة {a['enfant']} أمام لجنة تتبع "
                             "الغياب بالمؤسسة يوم ................ على الساعة ........"),
        "avertissement": ("إنذار",
                          f"بعد التحاق {a['eleve']} {nom} (القسم {classe}) بالدراسة قبل اليوم العاشر من الغياب "
                          f"(غياب غير مبرر: {duree})، تقرر توجيه إنذار إلي{a['lui']} وخصم 5 نقط من نقطة المواظبة والسلوك."),
        "rappel": ("رسالة تذكيرية",
                   f"تذكيراً برسالتنا السابقة، نخبركم أن {a['enfant']} {a['eleve']} {nom} (القسم {classe}) "
                   f"مازال(ت) متغيباً(ة) عن الدراسة لمدة أسبوعين ({duree}) دون مبرر. نرجو منكم الحضور إلى "
                   "المؤسسة في أقرب الآجال."),
        "blame": ("توبيخ",
                  f"بعد التحاق {a['eleve']} {nom} (القسم {classe}) بالدراسة قبل نهاية الأسبوع الثالث من الغياب "
                  f"(غياب غير مبرر: {duree})، تقرر توجيه توبيخ إلي{a['lui']} وخصم 10 نقط من نقطة المواظبة والسلوك."),
        "lettre_recommandee": ("رسالة مضمونة: إنذار بالتشطيب",
                               f"نخبركم أن {a['enfant']} {a['eleve']} {nom} (القسم {classe}) {a['il']} عن الدراسة "
                               f"لمدة ثلاثة أسابيع متصلة ({duree}) دون مبرر. وفي حالة عدم {a['retour']} بالمؤسسة "
                               "داخل أجل أسبوع من تاريخ توصلكم بهذه الرسالة، سيتم التشطيب علي" + a['lui'] + "."),
        "radiation": ("رسالة مضمونة: إخبار بالتشطيب",
                      f"نظراً لانقطاع {a['enfant']} {a['eleve']} {nom} (القسم {classe}) عن الدراسة لمدة شهر "
                      f"({duree}) دون مبرر، رغم المراسلات السابقة، نخبركم بالتشطيب علي{a['lui']} من لوائح المؤسسة. "
                      "ويصبح هذا التشطيب نهائياً بقرار من مجلس القسم في نهاية السنة الدراسية، مع إمكانية التراجع عنه."),
    }
    _action, cle = ACTIONS[m.etape]
    objet, texte = textes[cle]
    return render(request, "courrier_absence.html", {
        "m": m, "objet": objet, "texte": texte, "parents": e.parents.select_related("user"),
        "engagement": cle == "engagement", "aujourdhui": date.today(),
        "recommandee": cle in ("lettre_recommandee", "radiation"),
    })


CATEGORIES = [("semaine", pgettext_lazy("مدة الغياب", "أسبوع")), ("deux_semaines", pgettext_lazy("مدة الغياب", "أسبوعين")),
              ("trois_semaines", pgettext_lazy("مدة الغياب", "3 أسابيع")), ("mois", pgettext_lazy("مدة الغياب", "المشطب عليهم"))]


def donnees_rapport(mois=""):
    """التقرير الشهري (mois = "2026-12"، خاوي = هاد الشهر). الموقع والتطبيق كيستعملوها."""
    synchroniser()
    aujourdhui = date.today()
    try:
        annee, mois = (int(x) for x in str(mois or "").split("-"))
        debut = date(annee, mois, 1)
    except ValueError:
        debut = aujourdhui.replace(day=1)
    fin = date(debut.year + debut.month // 12, debut.month % 12 + 1, 1)
    rang = {c: i for i, (c, _l) in enumerate(CATEGORIES)}
    # أعلى مرحلة وصل ليها كل تلميذ فهاد الشهر
    pire = {}
    for m in MesureAbsence.objects.filter(jour__gte=debut, jour__lt=fin, etape__in=rang).select_related("eleve__classe"):
        if m.eleve_id not in pire or rang[m.etape] > rang[pire[m.eleve_id].etape]:
            pire[m.eleve_id] = m
    niveaux = list(Classe.NIVEAUX)
    vide = lambda: {c: {"M": 0, "F": 0, "": 0} for c, _l in CATEGORIES}   # noqa: E731
    tableau = {n: vide() for n, _l in niveaux}
    total = vide()
    for m in pire.values():
        for t in (tableau[m.eleve.classe.niveau], total):
            t[m.etape][m.eleve.sexe or ""] += 1
    lignes = []
    for (code, label), t in [(n, tableau[n[0]]) for n in niveaux] + [(("", gettext("المجموع")), total)]:
        cellules = []
        for c, _l in CATEGORIES:
            x = t[c]
            cellules += [x["M"], x["F"], x["M"] + x["F"] + x[""]]
        lignes.append({"niveau": label, "cellules": cellules, "total": not code})
    mois_choix = []
    d = date(debut_annee_scolaire(aujourdhui), 9, 1)
    while d <= aujourdhui:
        mois_choix.append((d.strftime("%Y-%m"), f"{MOIS[d.month - 1]} {d.year}"))
        d = date(d.year + d.month // 12, d.month % 12 + 1, 1)
    return {
        "lignes": lignes, "categories": CATEGORIES, "mois": debut.strftime("%Y-%m"),
        "mois_nom": f"{MOIS[debut.month - 1]} {debut.year}", "mois_choix": mois_choix,
        "sans_sexe": sum(1 for m in pire.values() if not m.eleve.sexe),
        "details": sorted(pire.values(), key=lambda m: (m.eleve.classe.nom, str(m.eleve))),
    }


@admin_requis
def rapport_mensuel(request):
    return render(request, "rapport_absences.html", donnees_rapport(request.GET.get("mois", "")))


def debut_annee_scolaire(jour):
    return jour.year if jour.month >= 9 else jour.year - 1
