"""v10 — صفحة «المسابقة»: وضع العرض، حسابات لجنة التحكيم، بصمة الإدارة، وإعادة العرض من البداية (الإدارة).
كتتزاد فـ config/urls.py بسطر واحد:  path("competition/", include("ecole.urls_competition")),
"""
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from . import demo
from .models import EmpreinteAdmin, Eleve, ModeDemo, Professeur, ScenarioDemo
from .outils import admin_requis

CHOIX = dict(ScenarioDemo.SCENARIOS)
MIN_MOT_DE_PASSE = 6


@admin_requis
def competition(request):
    d = ModeDemo.objects.select_related("prof__user", "parent__user").first() or ModeDemo()
    scenarios = {s.eleve_id: s for s in ScenarioDemo.objects.select_related("eleve")}
    lignes = []
    for e in Eleve.objects.select_related("classe").order_by("classe__nom", "nom", "prenom"):
        sc = scenarios.get(e.pk)
        lignes.append({"eleve": e, "scenario": sc.scenario if sc else "",
                       "encore_bloque": demo.etat_bloque(sc) if sc and sc.scenario == "bloque" else None})
    admins = []
    for u in User.objects.filter(is_staff=True, is_active=True).order_by("username"):
        ea = EmpreinteAdmin.objects.filter(user=u).first()
        admins.append({"user": u, "numero": ea.empreinte_id if ea else ""})
    contexte = {
        "d": d, "profs": Professeur.objects.select_related("user").order_by("user__last_name"),
        "lignes": lignes, "choix": ScenarioDemo.SCENARIOS, "admins": admins,
        "sans_empreinte": [l["eleve"] for l in lignes if l["scenario"] and l["eleve"].empreinte_id is None],
        "nb_scenarios": sum(1 for l in lignes if l["scenario"]),
        "jury_parent": d.parent if d.pk else None,
        "jury_admin": User.objects.filter(username="jury_admin", is_staff=True).first(),
    }
    return render(request, "competition.html", contexte)


@admin_requis
@require_POST
def scenarios(request):
    d = ModeDemo.objects.first() or ModeDemo()
    d.actif = request.POST.get("actif") == "oui"
    pk = request.POST.get("prof", "")
    d.prof = Professeur.objects.filter(pk=pk).first() if pk.isdigit() else None
    try:
        d.minutes_retard = min(120, max(1, int(request.POST.get("minutes_retard", "12"))))
    except ValueError:
        d.minutes_retard = 12
    d.save()
    valeurs = {}
    for cle, valeur in request.POST.items():
        if cle.startswith("sc_") and cle[3:].isdigit():
            valeurs[int(cle[3:])] = valeur if valeur in CHOIX else ""
    demo.enregistrer_scenarios(valeurs)
    if d.actif:
        messages.success(request, _("تم الحفظ. وضع العرض مفعّل: الباب يطبّق الحالات المختارة."))
    else:
        messages.success(request, _("تم الحفظ. وضع العرض غير مفعّل: الباب يعمل بالقواعد العادية."))
    return redirect("competition")


def _verifier_nom(nom):
    try:
        UnicodeUsernameValidator()(nom)
    except ValidationError:
        return False
    return 0 < len(nom) <= 150


@admin_requis
@require_POST
def comptes(request):
    for genre, defaut, fonction in (("parent", "jury", demo.compte_parent), ("admin", "jury_admin", demo.compte_admin)):
        nom = request.POST.get(f"{genre}_username", defaut).strip() or defaut
        mdp = request.POST.get(f"{genre}_password", "")
        if not mdp and not User.objects.filter(username=nom).exists():
            continue                               # حساب جديد بلا كلمة سر: ما كندير والو
        libelle = _("حساب ولي الأمر") if genre == "parent" else _("حساب الإدارة")
        if not _verifier_nom(nom):
            messages.error(request, _("%(c)s: اسم المستخدم غير صالح (حروف وأرقام بدون فراغات).") % {"c": libelle})
            continue
        if mdp and len(mdp) < MIN_MOT_DE_PASSE:
            messages.error(request, _("%(c)s: كلمة السر قصيرة (6 حروف على الأقل).") % {"c": libelle})
            continue
        try:
            fonction(nom, mdp)
        except demo.CompteInvalide:
            messages.error(request, _("%(c)s: الاسم %(n)s مستعمل لحساب من نوع آخر. اختر اسماً آخر.") % {"c": libelle, "n": nom})
            continue
        messages.success(request, _("%(c)s جاهز: %(n)s") % {"c": libelle, "n": nom})
    return redirect("competition")


@admin_requis
@require_POST
def empreintes(request):
    for u in User.objects.filter(is_staff=True, is_active=True):
        brut = request.POST.get(f"emp_{u.pk}")
        if brut is None:
            continue
        brut = brut.strip()
        if not brut:
            EmpreinteAdmin.objects.filter(user=u).delete()
            continue
        if not brut.isdigit() or not 1 <= int(brut) <= 1000:
            messages.error(request, _("رقم البصمة غير صالح: %(n)s") % {"n": brut})
            continue
        numero = int(brut)
        deja = demo.empreinte_prise(numero, sauf_user=u)
        if deja:
            messages.error(request, _("الرقم %(n)s مستعمل من قبل: %(q)s") % {"n": numero, "q": deja})
            continue
        EmpreinteAdmin.objects.update_or_create(user=u, defaults={"empreinte_id": numero})
    messages.success(request, _("تم حفظ بصمات الإدارة."))
    return redirect("competition")


@admin_requis
@require_POST
def reinitialiser(request):
    if request.POST.get("confirmer") != "oui":
        messages.error(request, _("ضع علامة على التأكيد أولاً."))
        return redirect("competition")
    demo.reinitialiser(prof_aussi=request.POST.get("prof_aussi") == "oui")
    messages.success(request, _("تمت إعادة العرض من البداية: دخول اليوم وطلبات الباب والإشعارات والمبررات حُذفت، والممنوعون ممنوعون من جديد."))
    return redirect("competition")
