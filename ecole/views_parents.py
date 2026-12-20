"""فضاء الإدارة: الحسابات ديال أولياء الأمور، والمبررات اللي صيفطو."""
from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.models import User
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from .identifiants import definir
from .models import Eleve, Justificatif, Parent
from .procedure_absences import delai_justificatif
from .outils import BootstrapMixin, admin_requis
from .parents import decider_justificatif


class ParentForm(BootstrapMixin, forms.Form):
    prenom = forms.CharField(label=_("الاسم"))
    nom = forms.CharField(label=_("النسب"))
    telephone = forms.CharField(label=_("الهاتف"), required=False)
    enfants = forms.ModelMultipleChoiceField(
        label=_("الأبناء"), queryset=Eleve.objects.select_related("classe"),
        help_text=_("Ctrl + نقرة لاختيار أكثر من تلميذ."))
    username = forms.CharField(label=_("اسم المستخدم"))
    password = forms.CharField(label=_("كلمة المرور"), widget=forms.PasswordInput, required=False)

    def __init__(self, *args, parent=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.parent = parent
        self.fields["enfants"].widget.attrs["size"] = 8
        self.fields["enfants"].label_from_instance = lambda e: f"{e.classe} | {e.nom} {e.prenom} ({e.cne})"
        if parent is None:
            self.fields["password"].help_text = _("اتركها فارغة لإنشاء كلمة مرور تلقائياً.")
        else:
            self.fields["password"].help_text = _("اتركها فارغة إذا لم تتغير.")

    def clean_username(self):
        nom = self.cleaned_data["username"]
        if User.objects.filter(username=nom).exclude(pk=getattr(self.parent, "user_id", None)).exists():
            raise forms.ValidationError(_("اسم المستخدم مستعمل من قبل."))
        return nom


def creer_parent(d):
    """حساب جديد لولي الأمر (الموقع والتطبيق). كلمة المرور خاوية = كتتصاوب بوحدها. كترجع (ولي الأمر، كلمة المرور)."""
    user = User.objects.create_user(d["username"], first_name=d["prenom"], last_name=d["nom"])
    mot_de_passe = definir(user, d["password"])                  # كتتحفظ باش تطبعها الإدارة
    parent = Parent.objects.create(user=user, telephone=d["telephone"])
    parent.enfants.set(d["enfants"])
    return parent, mot_de_passe


def modifier_parent(parent, d):
    """التعديل (الموقع والتطبيق). كلمة المرور خاوية = ما تبدلاتش."""
    u = parent.user
    u.first_name, u.last_name, u.username = d["prenom"], d["nom"], d["username"]
    if d["password"]:
        definir(u, d["password"])                                # كيحفظ الحساب كامل
    else:
        u.save()
    parent.telephone = d["telephone"]
    parent.save()
    parent.enfants.set(d["enfants"])


@admin_requis
def parents(request):
    form = ParentForm(request.POST or None)
    if form.is_valid():
        parent, mot_de_passe = creer_parent(form.cleaned_data)
        messages.success(request, gettext("تمت إضافة ولي الأمر. اسم المستخدم: %(u)s، كلمة المرور: %(m)s")
                         % {"u": parent.user.username, "m": mot_de_passe})
        return redirect("parents")
    liste = (Parent.objects.select_related("user").prefetch_related("enfants__classe")
             .order_by("user__last_name", "user__first_name"))
    return render(request, "parents.html", {"form": form, "parents": liste})


@admin_requis
def parent_modifier(request, pk):
    parent = get_object_or_404(Parent.objects.select_related("user"), pk=pk)
    initial = {"prenom": parent.user.first_name, "nom": parent.user.last_name, "telephone": parent.telephone,
               "enfants": parent.enfants.all(), "username": parent.user.username}
    form = ParentForm(request.POST or None, initial=initial, parent=parent)
    if form.is_valid():
        modifier_parent(parent, form.cleaned_data)
        messages.success(request, gettext("تم حفظ ولي الأمر."))
        return redirect("parents")
    return render(request, "parent_form.html", {"form": form, "parent": parent})


@admin_requis
def justificatifs(request):
    statut = request.GET.get("statut", "en_attente")
    tous = Justificatif.objects.select_related("eleve__classe", "parent__user", "traite_par")
    liste = list((tous.filter(statut=statut) if statut else tous)[:200])
    for j in liste:
        j.delai = delai_justificatif(j)       # (أيام من أول غياب, داخل أجل 3 أيام؟)
    return render(request, "justificatifs.html", {
        "liste": liste, "delai_max": settings.DELAI_JUSTIFICATION, "statut": statut,
        "nb": {s: tous.filter(statut=s).count() for s in ("en_attente", "accepte", "refuse")},
    })


@admin_requis
@require_POST
def decider_justif(request, pk, decision):
    j = get_object_or_404(Justificatif.objects.select_related("eleve"), pk=pk)
    decider_justificatif(j, decision == "accepter", request.user, request.POST.get("remarque", "")[:200])
    if j.statut == "accepte":
        messages.success(request, gettext("تم قبول المبرر: أُعيد عداد غياب %(nom)s إلى الصفر.") % {"nom": j.eleve})
    else:
        messages.warning(request, gettext("تم رفض مبرر %(nom)s.") % {"nom": j.eleve})
    return redirect(request.POST.get("suivant") or "justificatifs")


def fichier_justificatif(request, pk):
    """الملف ما كيبانش للعموم: غير الإدارة، ولا ولي الأمر ديال التلميذ."""
    j = get_object_or_404(Justificatif, pk=pk)
    u = request.user
    autorise = u.is_authenticated and (u.is_staff or (hasattr(u, "parent") and u.parent.enfants.filter(pk=j.eleve_id).exists()))
    if not autorise or not j.fichier:
        raise Http404
    return FileResponse(j.fichier.open("rb"), filename=j.fichier.name.rsplit("/", 1)[-1])
