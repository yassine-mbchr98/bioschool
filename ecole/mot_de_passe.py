"""تبديل كلمة المرور من طرف مول الحساب (الإدارة، الأستاذ، ولي الأمر). الموقع (views_compte) والتطبيق (views_app)
كيستعملو نفس الفورم ونفس القواعد ديال Django (8 حروف على الأقل، ماشي أرقام فقط، ماشي كلمة مشهورة...).
كلمة المرور الجديدة ما كتتحفظش، والتيليفونات الأخرى اللي داخلة بهاد الحساب كيخرجو (التوكن فيه بصمة كلمة المرور)."""
from django.contrib.auth.forms import PasswordChangeForm
from django.core.cache import cache

from .identifiants import choisi_par_utilisateur
from .outils import BootstrapMixin

ESSAIS_MAX = 5                 # كلمة المرور الحالية غالطة 5 مرات: كنحبسو 15 دقيقة
DUREE_BLOCAGE = 15 * 60


class MotDePasseForm(BootstrapMixin, PasswordChangeForm):
    """old_password، new_password1، new_password2 (نفس السميات فالموقع والتطبيق)."""


def _cle(user):
    return f"mdp-essais:{user.pk}"


def trop_d_essais(user):
    return cache.get(_cle(user), 0) >= ESSAIS_MAX


def compter_echec(form):
    """الفورم غالط: إلا كانت كلمة المرور الحالية هي الغالطة، كنحسبو المحاولة."""
    if "old_password" in form.errors:
        cle = _cle(form.user)
        if not cache.add(cle, 1, DUREE_BLOCAGE):
            try:
                cache.incr(cle)
            except ValueError:                    # فات الوقت بين add و incr
                cache.set(cle, 1, DUREE_BLOCAGE)


def changer(form):
    """الفورم صحيح: كلمة المرور الجديدة كتتسجل، والإدارة كتعرف بلي مول الحساب هو اللي اختارها."""
    user = form.save()
    cache.delete(_cle(user))
    choisi_par_utilisateur(user)
    return user
