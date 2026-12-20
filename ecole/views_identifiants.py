"""الإدارة: حسابات الدخول ديال الأساتذة وأولياء الأمور، وطباعة ورقة لكل واحد فيها اسم المستخدم وكلمة المرور.
التطبيق كيحل نفس الورقة بالرابط المؤقت (views_app.py) ويطبعها من المتصفح ديال التيليفون."""
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext
from django.views.decorators.http import require_POST

from .identifiants import GENRES, definir, donner_manquants, lire_ids, personne, personnes
from .models import Classe
from .outils import admin_requis


def selection(params):
    """?voir=profs | ?voir=parents | ?voir=parents&classe=<id> (ولا ?voir=c<id> من اللائحة): (voir، القسم ولا None)."""
    voir = str(params.get("voir", ""))
    classe_id = str(params.get("classe", ""))
    if voir.startswith("c") and voir[1:].isdigit():
        voir, classe_id = "parents", voir[1:]
    if voir == "profs":
        return "profs", None
    classe = Classe.objects.filter(pk=int(classe_id)).first() if classe_id.isdigit() else None
    return "parents", classe


def _retour(request):
    suivant = request.POST.get("suivant", "")
    if url_has_allowed_host_and_scheme(suivant, allowed_hosts={request.get_host()}):
        return redirect(suivant)
    return redirect("identifiants")


@admin_requis
def identifiants(request):
    voir, classe = selection(request.GET)
    liste = personnes(voir, classe)
    return render(request, "identifiants.html", {
        "voir": voir, "classe": classe, "classes": Classe.objects.all(), "liste": liste,
        "choix": "profs" if voir == "profs" else (f"c{classe.pk}" if classe else "parents"),
        "params": f"voir={voir}" + (f"&classe={classe.pk}" if classe else ""),
        "nb_connus": sum(1 for d in liste if d["mot_de_passe"]),
        "nb_inconnus": sum(1 for d in liste if not d["mot_de_passe"] and not d["personnel"]),
    })


@admin_requis
@require_POST
def identifiant_nouveau(request, genre, pk):
    """كلمة مرور جديدة لحساب واحد (القديمة ما بقاتش كتخدم)."""
    p = personne(genre, pk) if genre in GENRES else None
    if p is None:
        raise Http404
    mot_de_passe = definir(p.user)
    messages.success(request, gettext("كلمة مرور جديدة لـ %(nom)s: %(m)s") % {"nom": p, "m": mot_de_passe})
    return _retour(request)


@admin_requis
@require_POST
def identifiants_nouveaux(request):
    """كلمة مرور جديدة لكل حساب (فالاختيار) اللي كلمة المرور ديالو ما معروفاش."""
    voir, classe = selection(request.POST)
    n = donner_manquants(voir, classe)
    messages.success(request, gettext("تم إنشاء %(n)s كلمة مرور جديدة. يمكنك طباعتها الآن.") % {"n": n})
    return _retour(request)


def page_fiches(request, voir, classe=None, ids=None):
    """صفحة الطباعة: ورقة لكل حساب كلمة المرور ديالو معروفة (الموقع، والتطبيق بالرابط المؤقت)."""
    liste = personnes(voir, classe, ids)
    return render(request, "identifiants_fiches.html", {
        "fiches": [d for d in liste if d["mot_de_passe"]],
        "sans": [d for d in liste if not d["mot_de_passe"] and not d["personnel"]],
        "voir": voir, "classe": classe,
        "adresse": request.build_absolute_uri(reverse("login")),
    })


@admin_requis
def identifiants_imprimer(request):
    voir, classe = selection(request.GET)
    return page_fiches(request, voir, classe, lire_ids(request.GET.get("ids")))
