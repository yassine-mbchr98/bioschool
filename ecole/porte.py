"""فتح الباب عن بعد (v7): الأستاذ ولا الإدارة كيضغطو «فتح الباب» فالموقع ولا التطبيق، والجهاز (ESP32) كيسول
الموقع كل 2 ثواني (/api/porte/commande/) وكيحل القفل 5 ثواني. الأمر اللي ما خداهش الجهاز فـ 20 ثانية كيسالا.
الأستاذ: خاصو يكون دخل من الباب اليوم (البصمة، الرمز ولا الوجه)، باش ما يتحلش الباب من الدار."""
import os
import tempfile
import time
from datetime import date, timedelta

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from django.utils.translation import gettext

from .models import OuverturePorte, PointageProf

VALIDITE = 20          # ثانية
EN_LIGNE = 15          # الجهاز كيسول كل 2 ثواني: 15 ثانية بلا سؤال = ماشي متصل
CLE_CONTACT = "porte:dernier_contact"
# v10: فـ Railway كاينين بزاف ديال العمّال (gunicorn)، وكل واحد عندو الذاكرة (cache) ديالو: الجهاز كيسول واحد
# والتطبيق كيسول آخر، فكان كيبان «الباب غير متصل». الوقت ديال آخر سؤال كيتكتب حتى فملف مشترك بيناتهم.
FICHIER_CONTACT = os.path.join(tempfile.gettempdir(), "bioschool_porte_contact")


def autorisation(user):
    """(واش يقدر يحل الباب، علاش لا)."""
    if not user.is_authenticated or not user.is_active:
        return False, gettext("غير مسموح.")
    if user.is_staff:
        return True, ""
    prof = getattr(user, "professeur", None)
    if prof is None:
        return False, gettext("فتح الباب للأساتذة والإدارة فقط.")
    if getattr(settings, "PORTE_PROF_SANS_ENTREE", False):
        return True, ""
    if PointageProf.objects.filter(prof=prof, date_heure__date=date.today()).exists():
        return True, ""
    return False, gettext("سجّل دخولك عند الباب اليوم أولاً (البصمة، الرمز السري أو الوجه)، ثم يمكنك فتحه من هنا.")


def demander(user, source):
    return OuverturePorte.objects.create(par=user, source=source)


def noter_contact():
    maintenant = time.time()
    cache.set(CLE_CONTACT, maintenant, 3600)
    try:
        with open(FICHIER_CONTACT, "a"):
            pass
        os.utime(FICHIER_CONTACT, (maintenant, maintenant))
    except OSError:
        pass


def dernier_contact():
    """آخر مرة سول فيها الجهاز (أي عامل)، ولا 0."""
    t = cache.get(CLE_CONTACT) or 0
    try:
        t = max(t, os.path.getmtime(FICHIER_CONTACT))
    except OSError:
        pass
    return t


def en_ligne():
    t = dernier_contact()
    return bool(t) and time.time() - t < EN_LIGNE


def prendre_commande():
    """للجهاز: الأمر اللي كيتسنى (ولا None). جوج طلبات فنفس الوقت = فتحة وحدة."""
    noter_contact()
    maintenant = timezone.now()
    attente = OuverturePorte.objects.filter(executee_le=None, cree_le__gte=maintenant - timedelta(seconds=VALIDITE))
    o = attente.select_related("par").order_by("-cree_le").first()
    if o is None:
        return None
    if not attente.filter(pk=o.pk).update(executee_le=maintenant):       # شي طلب آخر خداه قبلنا
        return None
    attente.update(executee_le=maintenant)
    return o


def etat(o):
    """ouverte (الجهاز حل الباب)، attente (كيتسنى الجهاز)، expiree (الجهاز ما خداهش فـ 20 ثانية)."""
    if o.executee_le:
        return "ouverte"
    if o.cree_le < timezone.now() - timedelta(seconds=VALIDITE):
        return "expiree"
    return "attente"


def nom(o):
    """شكون طلب: سمية الأستاذ، ولا «الإدارة»."""
    u = o.par
    if u is None or u.is_staff:
        return gettext("الإدارة")
    prof = getattr(u, "professeur", None)
    return str(prof) if prof else (u.get_full_name() or u.username)


def historique(n=5):
    return list(OuverturePorte.objects.select_related("par__professeur__user")[:n])
