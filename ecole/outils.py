from django import forms
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import user_passes_test
from django.utils.translation import gettext_lazy as _

# فضاء الإدارة: غير الحسابات ديال الإدارة (is_staff)
admin_requis = staff_member_required(login_url="login")

# فضاء الأستاذ: غير الحسابات اللي مربوطة بأستاذ
prof_requis = user_passes_test(lambda u: u.is_authenticated and hasattr(u, "professeur"), login_url="login")

# فضاء ولي الأمر: غير الحسابات اللي مربوطة بولي أمر
parent_requis = user_passes_test(lambda u: u.is_authenticated and hasattr(u, "parent"), login_url="login")


class BootstrapMixin:
    """كيزيد التصميم ديال Bootstrap لكل خانة فالفورم."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for champ in self.fields.values():
            if isinstance(champ.widget, forms.Select):
                champ.widget.attrs["class"] = "form-select"
            else:
                champ.widget.attrs["class"] = "form-control"


EXTENSIONS = (".pdf", ".jpg", ".jpeg", ".png")
TAILLE_MAX = 5 * 1024 * 1024          # 5 Mo


def verifier_fichier(f):
    """الوثيقة: PDF ولا صورة، 5 ميغا على الأكثر."""
    if not f.name.lower().endswith(EXTENSIONS):
        raise forms.ValidationError(_("نوع الملف غير مقبول: PDF أو JPG أو PNG فقط."))
    if f.size > TAILLE_MAX:
        raise forms.ValidationError(_("الملف كبير جداً (5 ميغا على الأكثر)."))
    return f


def verifier_empreinte(numero, eleve=None, prof=None):
    """رقم البصمة ما يتعاودش: لا عند تلميذ آخر، لا عند أستاذ (الرقم الأول ولا الثاني)، لا عند الإدارة."""
    from django.db.models import Q
    from .models import Eleve, EmpreinteAdmin, Professeur
    if numero is None:
        return
    meme = Q(empreinte_id=numero) | Q(empreinte2_id=numero)
    autres_eleves = Eleve.objects.filter(meme).exclude(pk=getattr(eleve, "pk", None))
    autres_profs = Professeur.objects.filter(meme).exclude(pk=getattr(prof, "pk", None))
    if autres_eleves.exists() or autres_profs.exists() or EmpreinteAdmin.objects.filter(empreinte_id=numero).exists():
        raise forms.ValidationError(_("رقم البصمة مستعمل من قبل."))


def numeros_secondaires():
    """v10: الأرقام الثانية ديال التلاميذ والأساتذة، وأرقام الإدارة (ما يتعطاوش لشي حد آخر فالترقيم التلقائي)."""
    from .models import Eleve, EmpreinteAdmin, Professeur
    pris = set(Eleve.objects.exclude(empreinte2_id=None).values_list("empreinte2_id", flat=True))
    pris |= set(Professeur.objects.exclude(empreinte2_id=None).values_list("empreinte2_id", flat=True))
    pris |= set(EmpreinteAdmin.objects.values_list("empreinte_id", flat=True))
    return pris


def prochain_numero():
    """أول رقم بصمة خاوي (للترقيم التلقائي)."""
    from .models import Eleve, Professeur
    pris = set(Eleve.objects.exclude(empreinte_id=None).values_list("empreinte_id", flat=True))
    pris |= set(Professeur.objects.exclude(empreinte_id=None).values_list("empreinte_id", flat=True))
    pris |= numeros_secondaires()
    n = 1
    while n in pris:
        n += 1
    return n
