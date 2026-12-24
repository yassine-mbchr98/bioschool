"""v10 — يوم المسابقة: وضع العرض وبصمة الإدارة.

وضع العرض: الإدارة كتختار لكل تلميذ حالة (حاضر فالوقت، متأخر، ممنوع بسبب الغياب، غائب)، والباب كيطبقها بلا ما
يتسنى الوقت ديال استعمال الزمن. كلشي آخر كيبقى بالقواعد الحقيقية:
- التلاميذ كيتسناو حتى يدخل الأستاذ(ة) المختار(ة) (البصمة، الرمز ولا الوجه)؛
- المتأخر والممنوع كيتسناو قرار الإدارة (الموقع ولا التطبيق)؛
- ولي الأمر كيتوصل بالإشعارات، وكيقدر يصيفط المبرر، والإدارة كتقبلو ولا كترفضو (القبول كيرفع المنع).
ملي كيتطفى وضع العرض، كيرجع كلشي للقواعد العادية (الحالات كتبقى محفوظة للمرة الجاية).
"""
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import (DemandeRetard, EmpreinteAdmin, Eleve, Justificatif, ModeDemo, Notification, Parent,
                     Pointage, PointageProf, Professeur, ScenarioDemo)

HEURES_ABSENT = 2          # «غائب»: الإشعار ديال ولي الأمر (ساعات الغياب ديال اليوم)


# ------------------------------------------------------------------ الباب
def mode():
    """ModeDemo إلا كان مفعّل، وإلا None."""
    d = ModeDemo.objects.select_related("prof__user").first()
    return d if d and d.actif else None


def scenario(eleve):
    """الحالة ديال التلميذ فوضع العرض، ولا None (الوضع طافي، ولا التلميذ ما عندوش حالة)."""
    if eleve is None or eleve.pk is None or mode() is None:
        return None
    return ScenarioDemo.objects.filter(eleve_id=eleve.pk).first()


def prof_entre(maintenant=None):
    """واش دخل الأستاذ(ة) ديال العرض اليوم؟ بلا أستاذ مختار: الدخول مفتوح للتلاميذ."""
    d = mode()
    if d is None or d.prof_id is None:
        return True
    maintenant = maintenant or timezone.now()
    return PointageProf.objects.filter(prof_id=d.prof_id, date_heure__date=maintenant.date(),
                                       date_heure__lte=maintenant).exists()


def minutes_retard(sc):
    """«متأخر»: الدقائق المختارة (على الأقل 1). الحالات الأخرى: فالوقت."""
    if sc.scenario != "retard":
        return 0
    d = mode()
    return max(1, d.minutes_retard if d else 1)


def absences(eleve, reelles):
    """ساعات الغياب اللي كيشوف الباب وولي الأمر. «ممنوع»: فوق الحد حتى يتقبل المبرر ولا تقبل الإدارة فالباب
    (الجوج كيبدلو absences_depuis). الحالات الأخرى: 0، باش الغياب القديم ما يمنعهمش."""
    sc = scenario(eleve)
    if sc is None:
        return reelles
    if sc.scenario == "bloque":
        if sc.depuis is not None and eleve.absences_depuis == sc.depuis:
            return max(reelles, settings.ABSENCES_MAX + 1)
        return reelles
    return 0


def absences_detail(eleve):
    """الأيام ديال الغياب اللي كتبان لولي الأمر فوضع العرض (None = القواعد العادية). الغياب القديم ما كيبانش، باش
    الإشعارات ديال اللجنة يكونو غير ديال العرض: «ممنوع» = يوم واحد فوق الحد، «غائب» = اليوم، والباقي = والو."""
    sc = scenario(eleve)
    if sc is None:
        return None
    if sc.scenario == "bloque" and sc.depuis is not None and eleve.absences_depuis == sc.depuis:
        return [(sc.depuis, float(settings.ABSENCES_MAX + 1))]
    if sc.scenario == "absent":
        return [(timezone.now().date(), float(HEURES_ABSENT))]
    return []


def etat_bloque(sc):
    """للصفحة: واش الممنوع مازال ممنوع (True)، ولا ترفع المنع (False)."""
    return sc.scenario == "bloque" and sc.depuis is not None and sc.eleve.absences_depuis == sc.depuis


# ------------------------------------------------------------------ التحضير
def jour_precedent(aujourdhui):
    """آخر نهار قبل اليوم ماشي الأحد (النهار ديال الغياب ديال «ممنوع»)."""
    j = aujourdhui - timedelta(days=1)
    return j - timedelta(days=1) if j.isoweekday() == 7 else j


def _ancrer_bloque(sc, aujourdhui):
    """«ممنوع»: العداد ديال الغياب كيبدا من النهار اللي قبل، باش القبول ديال المبرر (اللي كيردو لليوم) يرفع المنع."""
    eleve = sc.eleve
    eleve.absences_depuis = jour_precedent(aujourdhui)
    eleve.save(update_fields=["absences_depuis"])
    sc.depuis = eleve.absences_depuis
    sc.save(update_fields=["depuis"])


def notifier_absents(aujourdhui=None):
    """«غائب»: إشعار غياب ديال اليوم لكل أولياء الأمور ديال التلميذ (ما كيتعاودش إلا كان)."""
    aujourdhui = aujourdhui or timezone.now().date()
    for sc in ScenarioDemo.objects.filter(scenario="absent").select_related("eleve"):
        for parent in sc.eleve.parents.all():
            Notification.objects.get_or_create(parent=parent, eleve=sc.eleve, type="absence", jour=aujourdhui,
                                               absence_prof=None, alerte_prof=None, mesure=None,
                                               defaults={"minutes": HEURES_ABSENT})


@transaction.atomic
def enregistrer_scenarios(valeurs, aujourdhui=None):
    """valeurs = {eleve_id: "present" | "retard" | "bloque" | "absent" | ""}. "" كيحيد الحالة.
    «ممنوع» كيتفعّل من جديد غير ملي كتبدل الحالة (ولا بزر «إعادة العرض من البداية»)."""
    aujourdhui = aujourdhui or timezone.now().date()
    eleves = {e.pk: e for e in Eleve.objects.filter(pk__in=list(valeurs))}
    for pk, valeur in valeurs.items():
        eleve = eleves.get(pk)
        if eleve is None:
            continue
        if not valeur:
            ScenarioDemo.objects.filter(eleve=eleve).delete()
            continue
        sc = ScenarioDemo.objects.filter(eleve=eleve).first()
        nouveau = sc is None or sc.scenario != valeur
        if sc is None:
            sc = ScenarioDemo(eleve=eleve)
        sc.scenario = valeur
        sc.save()
        if valeur == "bloque" and (nouveau or sc.depuis is None):
            _ancrer_bloque(sc, aujourdhui)
    lier_jury()
    notifier_absents(aujourdhui)


@transaction.atomic
def reinitialiser(aujourdhui=None, prof_aussi=True):
    """«إعادة العرض من البداية»: كيمسح ديال اليوم (الدخول، طلبات الباب، الإشعارات، المبررات) لتلاميذ العرض،
    وكيرجع الممنوعين ممنوعين، وكيعاود إشعار الغائبين. prof_aussi: حتى الدخول ديال الأستاذ(ة) اليوم."""
    aujourdhui = aujourdhui or timezone.now().date()
    scs = list(ScenarioDemo.objects.select_related("eleve"))
    ids = [s.eleve_id for s in scs]
    Pointage.objects.filter(eleve_id__in=ids, date_heure__date=aujourdhui).delete()
    DemandeRetard.objects.filter(eleve_id__in=ids, heure_arrivee__date=aujourdhui).delete()
    Notification.objects.filter(eleve_id__in=ids).filter(Q(jour=aujourdhui) | Q(cree_le__date=aujourdhui)).delete()
    for j in Justificatif.objects.filter(eleve_id__in=ids).filter(Q(statut="en_attente") | Q(envoye_le__date=aujourdhui)):
        j.delete()                                 # delete() واحد بواحد: الملف ديال المبرر كيتمسح معاه
    d = ModeDemo.objects.first()
    if prof_aussi and d and d.prof_id:
        PointageProf.objects.filter(prof_id=d.prof_id, date_heure__date=aujourdhui).delete()
    for sc in scs:
        if sc.scenario == "bloque":
            _ancrer_bloque(sc, aujourdhui)
    notifier_absents(aujourdhui)


# ------------------------------------------------------------------ حسابات اللجنة
def lier_jury():
    """حساب ولي الأمر ديال اللجنة كيتبع ديما تلاميذ العرض (اللي تزادو ولا تحيدو)."""
    d = ModeDemo.objects.select_related("parent").first()
    if d and d.parent:
        d.parent.enfants.set(Eleve.objects.filter(scenario_demo__isnull=False))


class CompteInvalide(Exception):
    pass


@transaction.atomic
def compte_parent(username, mot_de_passe):
    """حساب ولي أمر للجنة، مربوط بكل تلاميذ العرض. كلمة السر خاوية: كتبقى القديمة."""
    user = User.objects.filter(username=username).first()
    if user is None:
        if not mot_de_passe:
            raise CompteInvalide("mot_de_passe")
        user = User(username=username, first_name="لجنة", last_name="التحكيم")
    elif user.is_staff or hasattr(user, "professeur"):
        raise CompteInvalide("role")
    if mot_de_passe:
        user.set_password(mot_de_passe)
    user.is_active = True
    user.save()
    parent, _ = Parent.objects.get_or_create(user=user)
    d = ModeDemo.objects.first() or ModeDemo()
    d.parent = parent
    d.save()
    lier_jury()
    notifier_absents()
    return parent


@transaction.atomic
def compte_admin(username, mot_de_passe):
    """حساب إدارة للجنة (is_staff، ماشي المدير الرئيسي). كلمة السر خاوية: كتبقى القديمة."""
    user = User.objects.filter(username=username).first()
    if user is None:
        if not mot_de_passe:
            raise CompteInvalide("mot_de_passe")
        user = User(username=username, first_name="لجنة التحكيم")
    elif hasattr(user, "parent") or hasattr(user, "professeur"):
        raise CompteInvalide("role")
    if mot_de_passe:
        user.set_password(mot_de_passe)
    user.is_staff = True
    user.is_active = True
    user.save()
    return user


# ------------------------------------------------------------------ بصمة الإدارة
def empreinte_prise(numero, sauf_user=None):
    """واش هاد الرقم ديجا عند تلميذ، أستاذ، ولا حساب إدارة آخر؟ كيرجع السمية ديال اللي عندو، ولا ""."""
    meme = Q(empreinte_id=numero) | Q(empreinte2_id=numero)
    e = Eleve.objects.filter(meme).first()
    if e:
        return str(e)
    p = Professeur.objects.select_related("user").filter(meme).first()
    if p:
        return str(p)
    a = EmpreinteAdmin.objects.select_related("user").filter(empreinte_id=numero).exclude(user=sauf_user).first()
    if a:
        return a.user.get_full_name() or a.user.username
    return ""


def admin_par_empreinte(numero):
    a = EmpreinteAdmin.objects.select_related("user").filter(empreinte_id=numero, user__is_active=True,
                                                             user__is_staff=True).first()
    return a.user if a else None


def nom_admin(user):
    return user.get_full_name() or user.username
