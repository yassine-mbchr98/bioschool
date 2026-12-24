"""مسطرة معالجة الغياب غير المبرر، حسب دليل الحياة المدرسية (2008)، الصفحات 98-101.

كنحسبو الغياب غير المبرر بالأيام، من absences_depuis (ملي كيتقبل المبرر كيبدا عداد جديد):
  نهار كامل فات التلميذ = 1 يوم، الصباح ولا العشية كاملة = نص يوم (الساعات المتفرقة كيتحسبو فالباب بالساعات).
  «أسبوع» = عدد الأيام اللي كيقرا فيهم القسم فالأسبوع (حسب استعمال الزمن).

المراحل (كل وحدة كتسجل مرة وحدة لكل عداد، وكيوصل إشعار لولي الأمر):
  jour1          يوم واحد (متقطع أو متصل): التوعية، تنبيه، إخبار ولي الأمر
  jour2          يومين: البحث فالأسباب واستدعاء ولي الأمر
  recidive       التكرار: استدعاء ولي الأمر من جديد وتوقيع التزام كتابي
  semaine        أسبوع: لجنة تتبع الغياب كتلتقي التلميذ وولي الأمر + رسالة عادية
  retour_semaine رجع قبل اليوم العاشر: إنذار و-5 نقط من نقطة المواظبة والسلوك
  deux_semaines  أسبوعين: رسالة تذكير
  retour_deux    رجع قبل نهاية الأسبوع الثالث: توبيخ و-10 نقط
  trois_semaines 3 أسابيع متصلة: لجنة تتبع الغياب + رسالة مضمونة (إنذار بالتشطيب إلا ما رجعش فأسبوع)
  mois           شهر متصل: رسالة مضمونة بالتشطيب (كيولي نهائي غير بقرار مجلس القسم فآخر السنة)
"""
from datetime import date, timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .models import Eleve, Horaire, Justificatif, MesureAbsence, Notification
from .statistiques import debut_annee, details_absences, jours_de_cours

POIDS = {"complet": 1, "matin": 0.5, "apres_midi": 0.5}

# ما خاص الإدارة تدير فكل مرحلة، والمراسلة اللي كتطبع (None = ما كايناش)
ACTIONS = {
    "jour1": (_("توعية التلميذ وتنبيهه، وإخبار ولي الأمر. يستأنف الدراسة بعد تبرير غيابه."), "information"),
    "jour2": (_("البحث في أسباب الغياب وتتبعه من طرف أحد الأطر، واستدعاء ولي الأمر."), "convocation"),
    "recidive": (_("استدعاء ولي الأمر من جديد وتوقيعه على التزام كتابي."), "engagement"),
    "semaine": (_("اجتماع لجنة تتبع الغياب بالتلميذ وولي أمره، وتوجيه رسالة عادية إلى ولي الأمر."), "lettre_ordinaire"),
    "retour_semaine": (_("إنذار، وخصم 5 نقط من نقطة المواظبة والسلوك."), "avertissement"),
    "deux_semaines": (_("توجيه رسالة تذكيرية إلى ولي الأمر."), "rappel"),
    "retour_deux": (_("توبيخ، وخصم 10 نقط من نقطة المواظبة والسلوك."), "blame"),
    "trois_semaines": (_("اجتماع لجنة تتبع الغياب، وتوجيه رسالة مضمونة إلى ولي الأمر تنذره بالتشطيب "
                         "إذا لم يلتحق التلميذ خلال أسبوع."), "lettre_recommandee"),
    "mois": (_("توجيه رسالة مضمونة إلى ولي الأمر تخبره بالتشطيب على التلميذ (يصبح نهائياً بقرار مجلس القسم "
               "في آخر السنة، ويمكن التراجع عنه)."), "radiation"),
}
POINTS = {"retour_semaine": 5, "retour_deux": 10}
ORDRE = [e for e, _l in MesureAbsence.ETAPES]


def jours_par_semaine(classe):
    """عدد الأيام اللي كيقرا فيهم القسم فالأسبوع (6 إلا ما كانش استعمال الزمن)."""
    return Horaire.objects.filter(classe=classe).values("jour").distinct().count() or 6


def parcours(eleve, aujourdhui=None):
    """كيدوز على أيام الدراسة (من absences_depuis حتى البارح) وكيرجع:
    etapes: [(etape, نهار, أيام الغياب فداك النهار)]، total: أيام الغياب، serie: الأيام المتصلة دابا، semaine."""
    aujourdhui = aujourdhui or date.today()
    debut = max(debut_annee(aujourdhui), eleve.absences_depuis)
    semaine = jours_par_semaine(eleve.classe)
    absents = {d["jour"]: POIDS.get(d["genre"], 0) for d in details_absences(eleve, debut, aujourdhui)}
    seuils = [(1, "jour1"), (2, "jour2"), (3, "recidive"), (semaine, "semaine"), (2 * semaine, "deux_semaines")]
    etapes, atteintes = [], set()
    total, serie, avant = 0, 0, False

    def ajouter(etape, jour):
        if etape not in atteintes:
            atteintes.add(etape)
            etapes.append((etape, jour, total))

    for jour in jours_de_cours(eleve.classe, debut, aujourdhui):
        poids = absents.get(jour, 0)
        if poids:
            total += poids
            serie = serie + 1 if poids == 1 else 0      # الأيام المتصلة: غير الأيام الكاملة
            for seuil, etape in seuils:
                if total >= seuil:
                    ajouter(etape, jour)
            if serie >= 3 * semaine:
                ajouter("trois_semaines", jour)
            if serie >= 4 * semaine:
                ajouter("mois", jour)
            avant = True
        else:
            if avant:                                    # رجع للدراسة من بعد الغياب
                if "semaine" in atteintes and "deux_semaines" not in atteintes:
                    ajouter("retour_semaine", jour)
                elif "deux_semaines" in atteintes and "trois_semaines" not in atteintes:
                    ajouter("retour_deux", jour)
            serie, avant = 0, False
    return {"etapes": etapes, "total": total, "serie": serie, "semaine": semaine, "debut": debut}


def synchroniser_eleve(eleve, aujourdhui=None):
    """كيزيد المراحل الجداد ديال التلميذ وكيصيفط إشعار لأولياء الأمور. كيرجع المراحل الجداد."""
    from .demo import scenario
    if scenario(eleve) is not None:                  # v10: وضع العرض: ما كاينش مسطرة الغياب لتلاميذ العرض
        return []
    nouvelles = []
    for etape, jour, total in parcours(eleve, aujourdhui)["etapes"]:
        if MesureAbsence.objects.filter(eleve=eleve, depuis=eleve.absences_depuis, etape=etape).exists():
            continue
        try:
            with transaction.atomic():
                m = MesureAbsence.objects.create(eleve=eleve, depuis=eleve.absences_depuis, etape=etape, jour=jour,
                                                 jours=total, points=POINTS.get(etape, 0))
        except IntegrityError:                           # تزادت فنفس اللحظة من طلب آخر
            continue
        for parent in eleve.parents.all():
            Notification.objects.get_or_create(parent=parent, eleve=eleve, type="mesure_absence", jour=jour, mesure=m)
        nouvelles.append(m)
    return nouvelles


def synchroniser(aujourdhui=None):
    """كاع التلاميذ."""
    nouvelles = []
    for eleve in Eleve.objects.select_related("classe"):
        nouvelles += synchroniser_eleve(eleve, aujourdhui)
    return nouvelles


def synchroniser_si_besoin():
    """مرة فـ 10 دقائق على الأكثر (كيتعيط من الصفحات اللي كيتحلو بزاف)."""
    if cache.add("sync_procedure_absences", 1, 600):
        synchroniser()


def annuler_si_justifie(justificatif):
    """ملي كيتقبل المبرر، الغياب ولى مبرر: المراحل اللي مازال ما تدارتش ديال داك العداد كيتحيدو."""
    MesureAbsence.objects.filter(eleve=justificatif.eleve, depuis=justificatif.depuis, fait=False).delete()


def delai_justificatif(justificatif):
    """(عدد الأيام بين أول غياب وصيفط المبرر, واش داخل الأجل). None إلا ما كانش غياب."""
    envoi = timezone.localtime(justificatif.envoye_le).date() if timezone.is_aware(justificatif.envoye_le) \
        else justificatif.envoye_le.date()
    jours = details_absences(justificatif.eleve, justificatif.depuis, envoi + timedelta(days=1))
    if not jours:
        return None
    retard = (envoi - jours[0]["jour"]).days
    return retard, retard <= settings.DELAI_JUSTIFICATION
