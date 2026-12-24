from django import forms
from django.contrib import messages
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from .identifiants import definir
from .models import Professeur
from .outils import BootstrapMixin, admin_requis, verifier_empreinte


class ProfForm(BootstrapMixin, forms.Form):
    prenom = forms.CharField(label=_("الاسم"))
    nom = forms.CharField(label=_("النسب"))
    ppr = forms.CharField(label=_("رقم التأجير (PPR)"))
    empreinte_id = forms.IntegerField(label=_("رقم البصمة (الباب)"), min_value=1, required=False)
    empreinte2_id = forms.IntegerField(label=_("رقم البصمة الثانية"), min_value=1, required=False,
                                       help_text=_("اختياري: إصبع ثانٍ لنفس الأستاذ، برقم آخر في الجهاز."))
    username = forms.CharField(label=_("اسم المستخدم"))
    password = forms.CharField(label=_("كلمة المرور"), widget=forms.PasswordInput, required=False)

    def __init__(self, *args, prof=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.prof = prof
        if prof is None:
            self.fields["password"].help_text = _("اتركها فارغة لإنشاء كلمة مرور تلقائياً.")
        else:
            self.fields["password"].help_text = _("اتركها فارغة إذا لم تتغير.")

    def clean_ppr(self):
        ppr = self.cleaned_data["ppr"]
        if Professeur.objects.filter(ppr=ppr).exclude(pk=getattr(self.prof, "pk", None)).exists():
            raise forms.ValidationError(_("رقم التأجير مستعمل من قبل."))
        return ppr

    def clean_username(self):
        nom = self.cleaned_data["username"]
        if User.objects.filter(username=nom).exclude(pk=getattr(self.prof, "user_id", None)).exists():
            raise forms.ValidationError(_("اسم المستخدم مستعمل من قبل."))
        return nom

    def clean_empreinte_id(self):
        numero = self.cleaned_data["empreinte_id"]
        verifier_empreinte(numero, prof=self.prof)
        return numero

    def clean_empreinte2_id(self):
        if "empreinte2_id" not in self.data:       # التطبيق ما كيصيفطش هاد الخانة: كيبقى الرقم القديم
            return self.prof.empreinte2_id if self.prof else None
        numero = self.cleaned_data["empreinte2_id"]
        verifier_empreinte(numero, prof=self.prof)
        return numero

    def clean(self):
        d = super().clean()
        if d.get("empreinte_id") and d.get("empreinte_id") == d.get("empreinte2_id"):
            self.add_error("empreinte2_id", _("الرقم الثاني يجب أن يختلف عن الأول."))
        return d


def creer_prof(d):
    """أستاذ جديد مع الحساب ديالو (الموقع والتطبيق). كلمة المرور خاوية = كتتصاوب بوحدها. كترجع (الأستاذ، كلمة المرور)."""
    user = User.objects.create_user(d["username"], first_name=d["prenom"], last_name=d["nom"])
    mot_de_passe = definir(user, d["password"])                  # كتتحفظ باش تطبعها الإدارة
    return Professeur.objects.create(user=user, ppr=d["ppr"], empreinte_id=d["empreinte_id"],
                                     empreinte2_id=d.get("empreinte2_id")), mot_de_passe


def modifier_prof(prof, d):
    """التعديل (الموقع والتطبيق). كلمة المرور خاوية = ما تبدلاتش."""
    u = prof.user
    u.first_name, u.last_name, u.username = d["prenom"], d["nom"], d["username"]
    if d["password"]:
        definir(u, d["password"])                                # كيحفظ الحساب كامل
    else:
        u.save()
    prof.ppr, prof.empreinte_id = d["ppr"], d["empreinte_id"]
    prof.empreinte2_id = d.get("empreinte2_id")
    prof.save()


@admin_requis
def professeurs(request):
    form = ProfForm(request.POST or None)
    if form.is_valid():
        prof, mot_de_passe = creer_prof(form.cleaned_data)
        messages.success(request, gettext("تمت إضافة الأستاذ. اسم المستخدم: %(u)s، كلمة المرور: %(m)s")
                         % {"u": prof.user.username, "m": mot_de_passe})
        return redirect("professeurs")
    profs = Professeur.objects.select_related("user").order_by("user__last_name")
    return render(request, "professeurs.html", {"form": form, "profs": profs})


@admin_requis
def professeur_modifier(request, pk):
    prof = get_object_or_404(Professeur.objects.select_related("user"), pk=pk)
    initial = {"prenom": prof.user.first_name, "nom": prof.user.last_name, "ppr": prof.ppr,
               "empreinte_id": prof.empreinte_id, "empreinte2_id": prof.empreinte2_id, "username": prof.user.username}
    form = ProfForm(request.POST or None, initial=initial, prof=prof)
    if form.is_valid():
        modifier_prof(prof, form.cleaned_data)
        messages.success(request, gettext("تم حفظ الأستاذ."))
        return redirect("professeurs")
    return render(request, "professeur_form.html", {"form": form, "prof": prof})
