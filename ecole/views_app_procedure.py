"""تطبيق الهاتف: مسطرة الغياب (الإدارة). نفس الحسابات ديال الصفحة فالموقع (views_procedure.py).
المراسلات والتقرير الشهري كيتحلو فالمتصفح ديال التيليفون برابط مؤقت، باش يتطبعو."""
from django.conf import settings
from django.utils.translation import gettext
from django.views.decorators.http import require_GET, require_POST

from .models import MesureAbsence
from .views_app import api, donnees, erreur, lien, repondre
from .views_procedure import donnees_procedure, donnees_rapport, marquer_fait

STATUTS = ("a_faire", "fait", "tout")


def _qui(u):
    return (u.get_full_name() or u.username) if u else ""


def arrondi(x):
    """2.0 → 2، 2.5 → 2.5 (بحال floatformat:"-1" فالموقع)."""
    return int(x) if float(x).is_integer() else round(float(x), 1)


def _mesure(m, user):
    """مرحلة وصل ليها تلميذ: شنو خاص الإدارة تدير، والمراسلة (رابط مؤقت للطباعة)."""
    return {"id": m.pk, "jour": m.jour.strftime("%d/%m/%Y"), "eleve": str(m.eleve), "eleve_id": m.eleve_id,
            "classe": m.eleve.classe.nom, "etape": m.etape, "etape_nom": str(m.get_etape_display()),
            "jours": arrondi(m.jours), "points": m.points, "action": str(m.action),
            "justif_attente": m.justif_attente, "fait": m.fait, "fait_par": _qui(m.fait_par),
            "fait_le": m.fait_le.strftime("%d/%m/%Y %H:%M") if m.fait_le else "", "note": m.note,
            "courrier": lien(user, "courrier", m.pk)}


@api("admin")
@require_GET
def procedure(request):
    """?statut=a_faire|fait|tout &classe= &eleve= : المراحل والتتبع ديال التلاميذ (بحال الموقع)."""
    statut = request.GET.get("statut", "a_faire")
    statut = statut if statut in STATUTS else "a_faire"
    d = donnees_procedure(statut, request.GET.get("classe", ""), request.GET.get("eleve", ""))
    e = d["eleve_choisi"]
    return repondre({
        "statut": statut, "classe": d["classe"], "nb": d["nb"], "delai": settings.DELAI_JUSTIFICATION,
        "classes": [{"id": c.pk, "nom": c.nom} for c in d["classes"]],
        "eleve": {"id": e.pk, "nom": str(e), "classe": e.classe.nom} if e else None,
        "mesures": [_mesure(m, request.user) for m in d["lignes"]],
        "suivi": [{"eleve_id": s["eleve"].pk, "eleve": str(s["eleve"]), "classe": s["eleve"].classe.nom,
                   "depuis": s["eleve"].absences_depuis.strftime("%d/%m/%Y"), "total": arrondi(s["total"]),
                   "serie": s["serie"], "semaine": s["semaine"], "derniere": str(s["derniere_nom"]),
                   "points": s["points"], "attente": s["attente"]} for s in d["suivi"]],
    })


@api("admin")
@require_POST
def mesure_fait(request, pk):
    """الإدارة دارت الإجراء (رسالة، استدعاء، لجنة...). note: ملاحظة اختيارية."""
    m = MesureAbsence.objects.filter(pk=pk).first()
    if m is None:
        return erreur("introuvable", gettext("هذا الإجراء غير موجود (ربما أُلغي بعد قبول مبرر)."), 404)
    if m.fait:
        return erreur("deja", gettext("هذا الإجراء مسجل من قبل."))
    marquer_fait(m, request.user, donnees(request).get("note", ""))
    return repondre({"message": gettext("تم تسجيل الإجراء في ملف التلميذ.")})


@api("admin")
@require_GET
def rapport(request):
    """?mois=2026-12 : الإحصاء الشهري (ذكور / إناث / المجموع لكل مستوى)، ورابط مؤقت للطباعة."""
    d = donnees_rapport(request.GET.get("mois", ""))
    dernier = len(d["categories"]) - 1
    return repondre({
        "mois": d["mois"], "mois_nom": d["mois_nom"],
        "mois_choix": [{"valeur": v, "nom": n} for v, n in d["mois_choix"]],
        "categories": [{"cle": c, "nom": n if i == dernier else gettext("المتغيبون لمدة %(d)s") % {"d": n}}
                       for i, (c, n) in enumerate(d["categories"])],
        "lignes": [{"niveau": str(x["niveau"]), "total": x["total"],
                    "cellules": [x["cellules"][i:i + 3] for i in range(0, len(x["cellules"]), 3)]}
                   for x in d["lignes"]],
        "sans_sexe": d["sans_sexe"],
        "details": [{"eleve": str(m.eleve), "eleve_id": m.eleve_id, "classe": m.eleve.classe.nom,
                     "sexe": str(m.eleve.get_sexe_display() or "–"), "etape": str(m.get_etape_display()),
                     "jour": m.jour.strftime("%d/%m/%Y")} for m in d["details"]],
        "imprimer": lien(request.user, "rapport_absences", 0, mois=d["mois"]),
    })
