"""تطبيق الهاتف: فضاء الإدارة. نفس الصفحات ديال الموقع (لوحة التحكم، التلاميذ، الأقسام، الأساتذة، الوجوه،
الرموز، حسابات الدخول، استعمال الزمن، أولياء الأمور، سجل الدخول، الإحصائيات، التقارير، المبررات، غياب الأساتذة،
حضور الأساتذة والعطل) ولكن بـ JSON.
الفورمات والقواعد هي ديال الموقع: كنعيطو لنفس الكود باش يبقى كلشي متشابه."""
from datetime import date

from django.conf import settings
from django.contrib.auth.models import User
from django.core import signing
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import translation
from django.utils.dates import MONTHS
from django.utils.formats import date_format
from django.utils.translation import gettext
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import visages as moteur
from .absences_profs import decider_absence, seances_concernees
from .identifiants import GENRES, connu, definir, donner_manquants, lire_ids, personne, personnes
from .models import (AbsenceProf, AlerteProf, Classe, Eleve, Horaire, Justificatif, MesureAbsence, Parent, Pointage,
                     PointageProf, Professeur, Vacance, Visage, nouveau_pin)
from .outils import numeros_secondaires
from .parents import decider_justificatif, etat_aujourdhui
from .presence_profs import justification, presence_du_jour, verifier_absences_profs
from .procedure_absences import delai_justificatif, parcours
from .statistiques import absences_annee, absences_detail, absences_eleve, bloque, debut_annee, en_heures, statistiques
from .views_api import en_json
from .views_app import (api, donnees, entier, erreur, formulaire_invalide, infos_porte, jour_demande, lien,
                        lien_identifiants, repondre)
from .views_app_procedure import arrondi
from .views_classes import ClasseForm
from .views_eleves import EleveForm, ImportForm, importer
from .views_identifiants import selection
from .views_emploi import HoraireForm
from .views_parents import ParentForm, creer_parent, modifier_parent
from .views_presence_profs import VacanceForm
from .views_profs import ProfForm, creer_prof, modifier_prof
from .views_rapports import lignes_du_mois
from .views_statistiques import donnees as donnees_statistiques
from .views_tableau import donnees_tableau
from .views_visages import TAILLE_MAX, inscrire_photo, message_inscription, message_test, texte_probleme

SEL_CAMERA = "bioschool-camera"
DUREE_CAMERA = 15 * 60            # صفحة الكاميرا صالحة 15 دقيقة


def _jour(j):
    return date_format(j, "l j F") if j else ""


def _classes():
    return [{"id": c.pk, "nom": c.nom} for c in Classe.objects.all()]


def _entree(p):
    """سطر فسجل الدخول."""
    return {"heure": p.date_heure.strftime("%H:%M"), "eleve": str(p.eleve), "eleve_id": p.eleve_id, "classe": p.eleve.classe.nom, "retard": p.minutes_retard}


def _eleve(e, absences=0):
    return {"id": e.pk, "nom": str(e), "prenom": e.prenom, "nom_famille": e.nom, "cne": e.cne, "sexe": e.sexe,
            "classe": e.classe.nom, "classe_id": e.classe_id, "empreinte_id": e.empreinte_id,
            "empreinte2_id": e.empreinte2_id,
            "absences": absences, "bloque": bloque(absences)}


# ---------------------------------------------------------------- لوحة التحكم
@api("admin")
@require_GET
def tableau(request):
    t = donnees_tableau()
    return repondre({
        "date": date_format(t["aujourdhui"], "l j F Y"),
        "nb_eleves": t["nb_eleves"], "nb_classes": t["nb_classes"],
        "presents": t["presents"], "absents": t["pas_encore"], "retards": t["retards"], "nb_bloques": t["nb_bloques"],
        "attente": [en_json(d) for d in t["en_attente"]],
        "derniers": [_entree(p) for p in t["derniers"]],
        "bloques": [{"id": e.pk, "nom": str(e), "classe": e.classe.nom, "absences": n} for e, n in t["bloques"]],
        "graphe": [{"classe": c, "taux": x} for c, x in zip(t["graphe"]["classes"], t["graphe"]["taux"])],
        "porte": infos_porte(request.user),
    })


# ---------------------------------------------------------------- التلاميذ
@api("admin")
@require_http_methods(["GET", "POST"])
def eleves(request):
    """GET: اللائحة (?q= &classe= &bloques=1). POST: تلميذ جديد."""
    if request.method == "POST":
        form = EleveForm(donnees(request))
        if not form.is_valid():
            return formulaire_invalide(form)
        e = form.save()
        return repondre({"id": e.pk, "message": gettext("تم حفظ التلميذ.")}, 201)
    liste = Eleve.objects.select_related("classe")
    q = request.GET.get("q", "").strip()
    classe = entier(request.GET.get("classe", ""))
    if q:
        liste = liste.filter(Q(nom__icontains=q) | Q(prenom__icontains=q) | Q(cne__icontains=q))
    if classe:
        liste = liste.filter(classe_id=classe)
    compte = {}
    for c in Classe.objects.filter(pk__in=liste.values("classe")):
        compte.update({e.pk: n for e, n in absences_annee(c).items()})
    lignes = [_eleve(e, compte.get(e.pk, 0)) for e in liste]
    if request.GET.get("bloques"):
        lignes = [x for x in lignes if x["bloque"]]
    return repondre({"eleves": lignes, "classes": _classes(),
                     "sans_empreinte": liste.filter(empreinte_id=None).count()})


@api("admin")
@require_http_methods(["GET", "POST"])
def eleve(request, pk):
    """GET: كل المعلومات ديال تلميذ. POST: التعديل (نفس الخانات ديال الموقع)."""
    e = Eleve.objects.select_related("classe").filter(pk=pk).first()
    if e is None:
        return erreur("introuvable", gettext("هذا التلميذ غير موجود."), 404)
    if request.method == "POST":
        form = EleveForm(donnees(request), instance=e)
        if not form.is_valid():
            return formulaire_invalide(form)
        form.save()
        return repondre({"id": e.pk, "message": gettext("تم حفظ التلميذ.")})
    aujourdhui = date.today()
    nb = absences_eleve(e, aujourdhui)
    jours = absences_detail(e, debut_annee(aujourdhui), aujourdhui)
    return repondre({
        **_eleve(e, nb),
        "date_naissance": e.date_naissance.isoformat() if e.date_naissance else "",
        "naissance": e.date_naissance.strftime("%d/%m/%Y") if e.date_naissance else "",
        "pin": e.code_pin or "",
        "depuis": _jour(e.absences_depuis),
        "annee": en_heures(round(sum(h for _j, h in jours) * 60)),
        "aujourdhui": etat_aujourdhui(e, aujourdhui),
        "jours_absence": [{"jour": _jour(j), "heures": h} for j, h in reversed(jours)],
        "entrees": [{"date": p.date_heure.strftime("%d/%m/%Y"), **_entree(p)}
                    for p in Pointage.objects.filter(eleve=e).select_related("eleve__classe")[:10]],
        "parents": [{"nom": str(p), "telephone": p.telephone} for p in e.parents.select_related("user")],
        "visages": e.visages.count(),
        "sexe_nom": str(e.get_sexe_display() or ""),
        "procedure": _procedure_eleve(e, aujourdhui),
    })


def _procedure_eleve(e, aujourdhui):
    """مسطرة الغياب ديال التلميذ (العداد الحالي): أيام الغياب غير المبرر، آخر مرحلة، النقط، والإجراءات للإنجاز."""
    p = parcours(e, aujourdhui)
    mesures = MesureAbsence.objects.filter(eleve=e)
    return {"total": arrondi(p["total"]), "serie": p["serie"], "semaine": p["semaine"],
            "derniere": str(dict(MesureAbsence.ETAPES).get(p["etapes"][-1][0], "")) if p["etapes"] else "",
            "points": sum(mesures.values_list("points", flat=True)), "a_faire": mesures.filter(fait=False).count()}


@api("admin")
@require_POST
def eleve_supprimer(request, pk):
    e = Eleve.objects.filter(pk=pk).first()
    if e is None:
        return erreur("introuvable", gettext("هذا التلميذ غير موجود."), 404)
    e.delete()
    return repondre({"message": gettext("تم حذف التلميذ.")})


@api("admin")
@require_POST
def eleve_debloquer(request, pk):
    """الإدارة كتسمح لتلميذ ممنوع: الغياب كيتحسب من جديد من اليوم (بحال الموقع)."""
    e = Eleve.objects.filter(pk=pk).first()
    if e is None:
        return erreur("introuvable", gettext("هذا التلميذ غير موجود."), 404)
    e.absences_depuis = date.today()
    e.save(update_fields=["absences_depuis"])
    return repondre({"message": gettext("تم السماح لـ %(nom)s بالدخول.") % {"nom": e}})


@api("admin")
@require_POST
def eleves_importer(request):
    """لائحة Excel من مسار (نفس الكود ديال الموقع)."""
    form = ImportForm(request.POST, request.FILES)
    resultat = importer(form) if form.is_valid() else None
    if resultat is None:
        return formulaire_invalide(form)
    classe, crees, maj = resultat
    return repondre({"classe": classe.pk, "nom": classe.nom, "crees": crees, "maj": maj,
                     "message": gettext("%(classe)s: %(crees)s تلميذ جديد و %(maj)s تحديث.")
                     % {"classe": classe, "crees": crees, "maj": maj}}, 201)


# ---------------------------------------------------------------- الأقسام
@api("admin")
@require_http_methods(["GET", "POST"])
def classes(request):
    """GET: الأقسام حسب المستوى. POST: قسم جديد."""
    if request.method == "POST":
        form = ClasseForm(donnees(request))
        if not form.is_valid():
            return formulaire_invalide(form)
        c = form.save()
        return repondre({"id": c.pk, "message": gettext("تمت إضافة القسم %(nom)s.") % {"nom": c.nom}}, 201)
    comptes = {c["pk"]: c for c in Classe.objects.annotate(
        n=Count("eleve"), sans=Count("eleve", filter=Q(eleve__empreinte_id=None))).values("pk", "n", "sans")}
    niveaux = []
    for code, nom in Classe.NIVEAUX:
        niveaux.append({"niveau": nom, "classes": [
            {"id": c.pk, "nom": c.nom, "eleves": comptes[c.pk]["n"], "sans_empreinte": comptes[c.pk]["sans"]}
            for c in Classe.objects.filter(niveau=code)]})
    return repondre({"niveaux": niveaux, "choix": [code for code, _nom in Classe.NIVEAUX]})


@api("admin")
@require_GET
def classe(request, pk):
    """قسم واحد: الإحصائيات ديال اليوم و 30 يوم، والتلاميذ مع رقم البصمة."""
    c = Classe.objects.filter(pk=pk).first()
    if c is None:
        return erreur("introuvable", gettext("هذا القسم غير موجود."), 404)
    s = statistiques(c, avec_eleves=True)
    s["veille"]["texte"] = _jour(s["veille"]["date"])
    infos = {e.pk: e for e in c.eleve_set.all()}
    for x in s["liste"]:
        x["empreinte_id"] = infos[x["id"]].empreinte_id
        x["cne"] = infos[x["id"]].cne
    s["sans_empreinte"] = sum(1 for e in infos.values() if e.empreinte_id is None)
    return repondre(s)


@api("admin")
@require_POST
def classe_empreintes(request, pk):
    """«ترقيم تلقائي»: كل تلميذ بلا رقم بصمة كياخد أول رقم خاوي (بحال صفحة أرقام البصمات)."""
    c = Classe.objects.filter(pk=pk).first()
    if c is None:
        return erreur("introuvable", gettext("هذا القسم غير موجود."), 404)
    eleves_classe = list(c.eleve_set.order_by("nom", "prenom"))
    pris = set(Eleve.objects.exclude(classe=c).exclude(empreinte_id=None).values_list("empreinte_id", flat=True))
    pris |= set(Professeur.objects.exclude(empreinte_id=None).values_list("empreinte_id", flat=True))
    pris |= numeros_secondaires()                  # v10: الأرقام الثانية وأرقام الإدارة
    utilises = pris | {e.empreinte_id for e in eleves_classe if e.empreinte_id}
    n, nouveaux = 1, 0
    for e in eleves_classe:
        if e.empreinte_id is None:
            while n in utilises:
                n += 1
            e.empreinte_id = n
            utilises.add(n)
            e.save(update_fields=["empreinte_id"])
            nouveaux += 1
    return repondre({"nouveaux": nouveaux, "message": gettext("تم حفظ أرقام البصمات."),
                     "eleves": [{"nom": str(e), "empreinte_id": e.empreinte_id} for e in eleves_classe]})


# ---------------------------------------------------------------- الأساتذة
def _prof(p):
    u = p.user
    return {"id": p.pk, "nom": str(p).strip() or u.username, "prenom": u.first_name, "nom_famille": u.last_name,
            "ppr": p.ppr, "empreinte_id": p.empreinte_id, "empreinte2_id": p.empreinte2_id, "username": u.username, "pin": p.code_pin or "",
            "visages": p.visages.count(), "seances": p.horaire_set.count(), "identifiant": connu(u) is not None}


@api("admin")
@require_http_methods(["GET", "POST"])
def profs(request):
    """GET: الأساتذة. POST: أستاذ جديد (مع الحساب ديالو)."""
    if request.method == "POST":
        form = ProfForm(donnees(request))
        if not form.is_valid():
            return formulaire_invalide(form)
        p, mot_de_passe = creer_prof(form.cleaned_data)
        return repondre({"id": p.pk, "message": gettext("تمت إضافة الأستاذ."), **_compte(request, "prof", p, mot_de_passe)},
                        201)
    liste = Professeur.objects.select_related("user").order_by("user__last_name", "user__first_name")
    return repondre({"profs": [_prof(p) for p in liste]})


@api("admin")
@require_POST
def prof(request, pk):
    """التعديل (كلمة المرور: خاوية = ما تبدلاتش)."""
    p = Professeur.objects.select_related("user").filter(pk=pk).first()
    if p is None:
        return erreur("introuvable", gettext("هذا الأستاذ غير موجود."), 404)
    form = ProfForm(donnees(request), prof=p)
    if not form.is_valid():
        return formulaire_invalide(form)
    modifier_prof(p, form.cleaned_data)
    return repondre({"id": p.pk, "message": gettext("تم حفظ الأستاذ.")})


# ---------------------------------------------------------------- استعمال الزمن
@api("admin")
@require_http_methods(["GET", "POST"])
def emploi(request):
    """GET: الحصص ديال قسم (?classe=). POST: حصة جديدة."""
    if request.method == "POST":
        form = HoraireForm(donnees(request))
        if not form.is_valid():
            return formulaire_invalide(form)
        s = form.save()
        return repondre({"id": s.pk, "classe": s.classe_id, "message": gettext("تمت إضافة الحصة.")}, 201)
    toutes = list(Classe.objects.all())
    voir = entier(request.GET.get("classe", ""))
    c = next((x for x in toutes if x.pk == voir), toutes[0] if toutes else None)
    seances = Horaire.objects.filter(classe=c).select_related("prof__user") if c else []
    return repondre({
        "classes": _classes(), "classe": c.pk if c else None,
        "seances": [{"id": s.pk, "jour": s.jour, "jour_nom": str(s.get_jour_display()), "debut": s.debut.strftime("%H:%M"),
                     "fin": s.fin.strftime("%H:%M"), "matiere": s.matiere, "prof": str(s.prof) if s.prof else "",
                     "prof_id": s.prof_id, "salle": s.salle} for s in seances],
        "profs": [{"id": p.pk, "nom": str(p)} for p in Professeur.objects.select_related("user")
                  .order_by("user__last_name", "user__first_name")],
        "jours": [[n, str(nom)] for n, nom in Horaire.JOURS],
    })


# ---------------------------------------------------------------- سجل الدخول والتقارير
@api("admin")
@require_GET
def pointages(request):
    jour = jour_demande(request)
    if jour is None:
        return erreur("date", gettext("التاريخ غير صحيح."))
    liste = Pointage.objects.filter(date_heure__date=jour).select_related("eleve__classe")
    return repondre({"date": jour.isoformat(), "titre": date_format(jour, "l j F Y"),
                     "pointages": [_entree(p) for p in liste], "nb": liste.count(),
                     "nb_retards": liste.filter(minutes_retard__gt=0).count()})


@api("admin")
@require_GET
def rapports(request):
    mois = entier(request.GET.get("mois", ""))
    if mois is None or not 1 <= mois <= 12:
        mois = date.today().month
    lignes = lignes_du_mois(mois)
    return repondre({
        "mois": mois, "mois_liste": [[n, str(nom)] for n, nom in MONTHS.items()],
        "lignes": [{"classe": c, "retards": r, "minutes": m, "absences": a} for c, r, m, a in lignes],
        "total": sum(x[1] for x in lignes), "minutes": sum(x[2] for x in lignes), "absences": sum(x[3] for x in lignes),
        "excel": lien(request.user, "rapport", 0, mois=mois),
    })


# ---------------------------------------------------------------- أولياء الأمور
def _parent(p):
    u = p.user
    return {"id": p.pk, "nom": str(p), "prenom": u.first_name, "nom_famille": u.last_name, "telephone": p.telephone,
            "username": u.username, "identifiant": connu(u) is not None,
            "enfants": [{"id": e.pk, "nom": str(e), "classe": e.classe.nom} for e in p.enfants.all()]}


@api("admin")
@require_http_methods(["GET", "POST"])
def parents(request):
    """GET: أولياء الأمور. POST: حساب جديد (enfants: لائحة ديال id ديال التلاميذ)."""
    if request.method == "POST":
        form = ParentForm(donnees(request))
        if not form.is_valid():
            return formulaire_invalide(form)
        p, mot_de_passe = creer_parent(form.cleaned_data)
        return repondre({"id": p.pk, "message": gettext("تمت إضافة ولي الأمر."),
                         **_compte(request, "parent", p, mot_de_passe)}, 201)
    liste = (Parent.objects.select_related("user").prefetch_related("enfants__classe")
             .order_by("user__last_name", "user__first_name"))
    return repondre({"parents": [_parent(p) for p in liste]})


@api("admin")
@require_POST
def parent(request, pk):
    p = Parent.objects.select_related("user").filter(pk=pk).first()
    if p is None:
        return erreur("introuvable", gettext("ولي الأمر غير موجود."), 404)
    form = ParentForm(donnees(request), parent=p)
    if not form.is_valid():
        return formulaire_invalide(form)
    modifier_parent(p, form.cleaned_data)
    return repondre({"id": p.pk, "message": gettext("تم حفظ ولي الأمر.")})


# ---------------------------------------------------------------- المبررات وغياب الأساتذة
def _traite(objet):
    qui = objet.traite_par
    return (qui.get_full_name() or qui.username) if qui else ""


def _statut(request):
    """?statut= : بلا = في الانتظار (بحال الموقع)، خاوي = الكل."""
    statut = request.GET.get("statut", "en_attente")
    return statut if statut in ("en_attente", "accepte", "refuse") else ""


@api("admin")
@require_GET
def justificatifs(request):
    statut = _statut(request)
    tous = Justificatif.objects.select_related("eleve__classe", "parent__user", "traite_par")
    liste = tous.filter(statut=statut) if statut else tous
    return repondre({
        "nb": {s: tous.filter(statut=s).count() for s in ("en_attente", "accepte", "refuse")},
        "delai_max": settings.DELAI_JUSTIFICATION,
        "justificatifs": [{
            "id": j.pk, "eleve": str(j.eleve), "eleve_id": j.eleve_id, "classe": j.eleve.classe.nom,
            "parent": str(j.parent) if j.parent else "", "telephone": j.parent.telephone if j.parent else "",
            "motif": j.motif, "depuis": _jour(j.depuis), "nb_absences": j.nb_absences,
            "envoye_le": j.envoye_le.strftime("%d/%m/%Y %H:%M"), "statut": j.statut, "remarque": j.remarque,
            "traite_par": _traite(j), "fichier": lien(request.user, "justificatif", j.pk) if j.fichier else "",
            "delai": _delai(j),
        } for j in liste[:200]],
    })


def _delai(j):
    """واش تصيفط المبرر فالأجل (3 أيام من أول غياب)؟ {jours, ok}، ولا None إلا ما كانش غياب."""
    d = delai_justificatif(j)
    return {"jours": d[0], "ok": d[1]} if d else None


@api("admin")
@require_POST
def justificatif_decider(request, pk, decision):
    j = Justificatif.objects.select_related("eleve").filter(pk=pk).first()
    if j is None:
        return erreur("introuvable", gettext("هذا المبرر غير موجود."), 404)
    decider_justificatif(j, decision == "accepter", request.user, str(donnees(request).get("remarque", ""))[:200])
    if j.statut == "accepte":
        texte = gettext("تم قبول المبرر: أُعيد عداد غياب %(nom)s إلى الصفر.") % {"nom": j.eleve}
    else:
        texte = gettext("تم رفض مبرر %(nom)s.") % {"nom": j.eleve}
    return repondre({"statut": j.statut, "message": texte})


@api("admin")
@require_GET
def absences_profs(request):
    statut = _statut(request)
    tous = AbsenceProf.objects.select_related("prof__user", "traite_par")
    liste = list((tous.filter(statut=statut) if statut else tous)[:200])
    return repondre({
        "nb": {s: tous.filter(statut=s).count() for s in ("en_attente", "accepte", "refuse")},
        "absences": [{
            "id": a.pk, "prof": str(a.prof), "debut": a.date_debut.strftime("%d/%m/%Y"),
            "fin": a.date_fin.strftime("%d/%m/%Y"), "nb_jours": a.nb_jours, "motif": a.motif,
            "classes": sorted({s.classe.nom for s in seances_concernees(a)}),
            "envoye_le": a.envoye_le.strftime("%d/%m/%Y %H:%M"), "statut": a.statut, "remarque": a.remarque,
            "traite_par": _traite(a), "fichier": lien(request.user, "absence", a.pk) if a.fichier else "",
        } for a in liste],
    })


@api("admin")
@require_POST
def absence_prof_decider(request, pk, decision):
    a = AbsenceProf.objects.filter(pk=pk).first()
    if a is None:
        return erreur("introuvable", gettext("هذا الطلب غير موجود."), 404)
    a = decider_absence(a, decision == "accepter", request.user, str(donnees(request).get("remarque", ""))[:200])
    if a.statut == "accepte":
        texte = gettext("تم قبول غياب %(nom)s، وأُرسل إشعار إلى الأستاذ وأولياء الأمور.") % {"nom": a.prof}
    else:
        texte = gettext("تم رفض طلب غياب %(nom)s.") % {"nom": a.prof}
    return repondre({"statut": a.statut, "message": texte})


# ---------------------------------------------------------------- التعرف بالوجه
def _personne(d):
    """التلميذ ولا الأستاذ ديال eleve=… ولا prof=…"""
    if entier(d.get("eleve", "")):
        return Eleve.objects.select_related("classe").filter(pk=entier(d["eleve"])).first()
    if entier(d.get("prof", "")):
        return Professeur.objects.select_related("user").filter(pk=entier(d["prof"])).first()
    return None


def _lire_photo(request):
    """(الصورة bytes، None) ولا (None، رسالة الخطأ)."""
    f = request.FILES.get("photo")
    if f is None:
        return None, gettext("اختر صورة أولاً.")
    if f.size > TAILLE_MAX:
        return None, gettext("الصورة كبيرة جداً.")
    return f.read(), None


@api("admin")
@require_GET
def visages(request):
    """?voir=<رقم القسم> ولا ?voir=profs (بحال صفحة الموقع)."""
    toutes = list(Classe.objects.all())
    voir = request.GET.get("voir", "")
    if voir == "profs":
        gens = [("prof", p, p.ppr, "") for p in Professeur.objects.select_related("user").prefetch_related("visages")
                .order_by("user__last_name", "user__first_name")]
    else:
        c = next((x for x in toutes if str(x.pk) == voir), toutes[0] if toutes else None)
        voir = str(c.pk) if c else ""
        gens = [("eleve", e, e.cne, c.nom) for e in
                (c.eleve_set.prefetch_related("visages").order_by("nom", "prenom") if c else [])]
    probleme = moteur.probleme()
    personnes = [{"type": t, "id": p.pk, "nom": str(p), "code": code, "classe": nom_classe,
                  "photos": [{"id": v.pk, "url": lien(request.user, "visage", v.pk)} for v in p.visages.all()]}
                 for t, p, code, nom_classe in gens]
    return repondre({"classes": _classes(), "voir": voir, "personnes": personnes,
                     "avec_photo": sum(1 for p in personnes if p["photos"]), "total": len(personnes),
                     "probleme": texte_probleme(probleme) if probleme else "", "photos_max": moteur.PHOTOS_MAX})


def _ajouter_photo(personne, photo):
    """(niveau، الرسالة) بحال الموقع. الخطأ ديال المحرك كيرجع erreur."""
    try:
        r = inscrire_photo(personne, photo)
    except moteur.MoteurIndisponible as e:
        return "erreur", texte_probleme(str(e))
    return message_inscription(personne, r)


@api("admin")
@require_POST
def visage_ajouter(request):
    """صورة الوجه من التيليفون (eleve=… ولا prof=…، و photo)."""
    personne = _personne(request.POST)
    if personne is None:
        return erreur("introuvable", gettext("اختر التلميذ أو الأستاذ."), 404)
    photo, probleme = _lire_photo(request)
    if probleme:
        return erreur("photo", probleme)
    niveau, texte = _ajouter_photo(personne, photo)
    if niveau == "erreur":
        return erreur("photo", texte)
    return repondre({"niveau": niveau, "message": texte, "photos": personne.visages.count()}, 201)


@api("admin")
@require_POST
def visage_supprimer(request, pk):
    v = Visage.objects.select_related("eleve", "prof__user").filter(pk=pk).first()
    if v is None:
        return erreur("introuvable", gettext("هذه الصورة غير موجودة."), 404)
    nom = v.eleve or v.prof
    v.delete()
    return repondre({"message": gettext("تم حذف الصورة: %(nom)s.") % {"nom": nom}})


@api("admin")
@require_POST
def visage_tester(request):
    """«جرّب التعرف»: شكون هادا؟ بلا ما يتسجل الحضور."""
    photo, probleme = _lire_photo(request)
    if probleme:
        return erreur("photo", probleme)
    try:
        r = moteur.reconnaitre(photo)
    except moteur.MoteurIndisponible as e:
        return erreur("moteur", texte_probleme(str(e)), 503)
    niveau, texte = message_test(r)
    if niveau == "erreur":
        return erreur("photo", texte)
    return repondre({"niveau": niveau, "message": texte})


@api("admin")
@require_GET
def visage_camera(request):
    """رابط صفحة الكاميرا (فالمتصفح ديال التيليفون، 15 دقيقة) لتلميذ ولا أستاذ."""
    personne = _personne(request.GET)
    if personne is None:
        return erreur("introuvable", gettext("اختر التلميذ أو الأستاذ."), 404)
    cle = "e" if isinstance(personne, Eleve) else "p"
    jeton = signing.dumps({cle: personne.pk, "u": request.user.pk}, salt=SEL_CAMERA)
    return repondre({"url": f"/api/app/camera/{jeton}/", "nom": str(personne)})


@csrf_exempt                    # الصفحة مفتوحة بالرابط المؤقت (ماشي بالحساب ديال الموقع)
@require_http_methods(["GET", "POST"])
def camera(request, jeton):
    """صفحة صغيرة فالمتصفح: الكاميرا كتحل نيشان (capture)، والصورة كتمشي لنفس القواعد ديال الموقع."""
    with translation.override("ar"):
        try:
            d = signing.loads(jeton, salt=SEL_CAMERA, max_age=DUREE_CAMERA)
        except signing.BadSignature:
            d = {}
        user = User.objects.filter(pk=d.get("u"), is_active=True, is_staff=True).first()
        personne = _personne({"eleve": d.get("e", ""), "prof": d.get("p", "")}) if user else None
        if personne is None:
            if request.method == "POST":
                return JsonResponse({"niveau": "erreur", "message": gettext("انتهت صلاحية هذه الصفحة. ارجع إلى التطبيق.")},
                                    status=403, json_dumps_params={"ensure_ascii": False})
            return render(request, "camera_app.html", {"expire": True}, status=403)
        if request.method == "POST":
            photo, probleme = _lire_photo(request)
            niveau, texte = ("erreur", probleme) if probleme else _ajouter_photo(personne, photo)
            return JsonResponse({"niveau": niveau, "message": texte, "photos": personne.visages.count()},
                                json_dumps_params={"ensure_ascii": False})
        return render(request, "camera_app.html", {"personne": personne, "photos": personne.visages.count(),
                                                    "photos_max": moteur.PHOTOS_MAX,
                                                    "classe": getattr(personne, "classe", "")})


# ---------------------------------------------------------------- الرموز السرية
@api("admin")
@require_GET
def codes(request):
    """الرموز السرية ديال قسم (?voir=<رقم القسم>) ولا ديال الأساتذة (?voir=profs). اللي ما عندوش كياخد رمز دابا."""
    toutes = list(Classe.objects.all())
    voir = request.GET.get("voir", "")
    if voir == "profs":
        liste = list(Professeur.objects.select_related("user").order_by("user__last_name", "user__first_name"))
    else:
        c = next((x for x in toutes if str(x.pk) == voir), toutes[0] if toutes else None)
        voir = str(c.pk) if c else ""
        liste = list(c.eleve_set.order_by("nom", "prenom")) if c else []
    for p in liste:
        if not p.code_pin:
            p.save()
    return repondre({"classes": _classes(), "voir": voir, "profs": voir == "profs",
                     "eleves": [{"id": p.pk, "nom": str(p), "cne": p.ppr if voir == "profs" else p.cne, "pin": p.code_pin}
                                for p in liste]})


@api("admin")
@require_POST
def code_nouveau(request, pk):
    e = Eleve.objects.filter(pk=pk).first()
    if e is None:
        return erreur("introuvable", gettext("هذا التلميذ غير موجود."), 404)
    return _nouveau_code(e)


@api("admin")
@require_POST
def code_nouveau_prof(request, pk):
    p = Professeur.objects.select_related("user").filter(pk=pk).first()
    if p is None:
        return erreur("introuvable", gettext("هذا الأستاذ غير موجود."), 404)
    return _nouveau_code(p)


def _nouveau_code(e):
    e.code_pin = nouveau_pin()
    e.save(update_fields=["code_pin"])
    return repondre({"pin": e.code_pin,
                     "message": gettext("رمز سري جديد لـ %(nom)s: %(pin)s") % {"nom": e, "pin": e.code_pin}})


# ---------------------------------------------------------------- حسابات الدخول (اسم المستخدم وكلمة المرور)
def _compte(request, genre, p, mot_de_passe):
    """بعد ما تزاد حساب: اسم المستخدم، كلمة المرور، ورابط الطباعة ديال الورقة ديالو."""
    return {"username": p.user.username, "mot_de_passe": mot_de_passe,
            "impression": lien_identifiants(request.user, "profs" if genre == "prof" else "parents", ids=[p.pk])}


@api("admin")
@require_GET
def identifiants(request):
    """?voir=profs | ?voir=parents (&classe=): الحسابات وكلمات المرور (None = غير معروفة)."""
    voir, classe = selection(request.GET)
    liste = personnes(voir, classe)
    return repondre({"voir": voir, "classe": classe.pk if classe else None, "classes": _classes(), "personnes": liste,
                     "nb_connus": sum(1 for d in liste if d["mot_de_passe"]),
                     "nb_inconnus": sum(1 for d in liste if not d["mot_de_passe"] and not d["personnel"])})


@api("admin")
@require_POST
def identifiant_nouveau(request, genre, pk):
    """كلمة مرور جديدة لحساب واحد (القديمة ما بقاتش كتخدم)."""
    p = personne(genre, pk) if genre in GENRES else None
    if p is None:
        return erreur("introuvable", gettext("هذا الحساب غير موجود."), 404)
    mot_de_passe = definir(p.user)
    return repondre({"message": gettext("كلمة مرور جديدة لـ %(nom)s: %(m)s") % {"nom": p, "m": mot_de_passe},
                     **_compte(request, genre, p, mot_de_passe)})


@api("admin")
@require_POST
def identifiants_nouveaux(request):
    """كلمة مرور جديدة لكل حساب (فالاختيار voir/classe) اللي كلمة المرور ديالو ما معروفاش."""
    voir, classe = selection(donnees(request))
    n = donner_manquants(voir, classe)
    return repondre({"nb": n, "message": gettext("تم إنشاء %(n)s كلمة مرور جديدة. يمكنك طباعتها الآن.") % {"n": n}})


@api("admin")
@require_GET
def identifiants_imprimer(request):
    """رابط مؤقت لصفحة الطباعة (كتحل فالمتصفح ديال التيليفون وكتطبع). ?voir= &classe= &ids=3,7"""
    voir, classe = selection(request.GET)
    return repondre({"url": lien_identifiants(request.user, voir, classe, lire_ids(request.GET.get("ids")))})


# ---------------------------------------------------------------- الإحصائيات
@api("admin")
@require_GET
def statistiques_ecole(request):
    """نفس الأرقام ديال صفحة الإحصائيات فالموقع (المبيانات كتترسم فالتطبيق)."""
    return repondre(donnees_statistiques(date.today()))


# ---------------------------------------------------------------- حضور الأساتذة
ETATS_PROFS = ("present", "retard", "absent", "excuse")


@api("admin")
@require_GET
def presence_profs(request):
    """الحصص ديال النهار (?date=) والحالة ديال كل أستاذ، بحال الموقع. الإشعارات ديال النهار كيتحسبو تشافو."""
    jour = jour_demande(request)
    if jour is None:
        return erreur("date", gettext("التاريخ غير صحيح."))
    if jour == date.today():
        verifier_absences_profs()
    lignes = presence_du_jour(jour)
    for x in lignes:                         # واش برر الأستاذ (24 ساعة)؟ بحال الموقع
        x["justif"] = justification(x["alerte"]) if x["alerte"] and not x["alerte"].arrive_le else None
    AlerteProf.objects.filter(jour=jour, vu=False).update(vu=True)           # تشافو
    vacance = Vacance.du_jour(jour)
    return repondre({
        "date": jour.isoformat(), "titre": date_format(jour, "l j F Y"), "vacance": vacance.titre if vacance else "",
        "nb": {e: sum(1 for x in lignes if x["etat"] == e) for e in ETATS_PROFS},
        "seances": [{"prof": str(x["seance"].prof), "prof_id": x["seance"].prof_id, "classe": x["seance"].classe.nom,
                     "matiere": gettext(x["seance"].matiere), "salle": x["seance"].salle,
                     "debut": x["seance"].debut.strftime("%H:%M"), "fin": x["seance"].fin.strftime("%H:%M"),
                     "etat": x["etat"], "arrivee": x["arrivee"].strftime("%H:%M") if x["arrivee"] else "",
                     "alerte": x["alerte"] is not None, "justif": _justif(x["justif"])} for x in lignes],
        "entrees": [{"heure": p.date_heure.strftime("%H:%M"), "prof": str(p.prof)}
                    for p in PointageProf.objects.filter(date_heure__date=jour).select_related("prof__user")],
    })


def _justif(j):
    """الأستاذ اللي ما جاش: accepte، en_attente، a_justifier (مازال فالأجل)، hors_delai (فات 24 ساعة)."""
    if not j:
        return None
    return {"etat": j["etat"], "limite": j["limite"].strftime("%d/%m %H:%M"), "tardif": j["tardif"]}


# ---------------------------------------------------------------- العطل
def _vacance(v, aujourdhui):
    etat = "passee" if v.date_fin < aujourdhui else ("en_cours" if v.date_debut <= aujourdhui else "a_venir")
    return {"id": v.pk, "titre": v.titre, "debut": v.date_debut.isoformat(), "fin": v.date_fin.isoformat(),
            "texte": gettext("من %(d)s إلى %(f)s") % {"d": _jour(v.date_debut), "f": _jour(v.date_fin)},
            "nb_jours": v.nb_jours, "etat": etat}


@api("admin")
@require_http_methods(["GET", "POST"])
def vacances(request):
    """GET: العطل. POST: عطلة جديدة (titre، date_debut، date_fin)."""
    if request.method == "POST":
        form = VacanceForm(donnees(request))
        if not form.is_valid():
            return formulaire_invalide(form)
        v = form.save()
        return repondre({"id": v.pk, "message": gettext("تم حفظ العطلة.")}, 201)
    aujourdhui = date.today()
    return repondre({"vacances": [_vacance(v, aujourdhui) for v in Vacance.objects.all()]})


@api("admin")
@require_POST
def vacance(request, pk):
    v = Vacance.objects.filter(pk=pk).first()
    if v is None:
        return erreur("introuvable", gettext("هذه العطلة غير موجودة."), 404)
    form = VacanceForm(donnees(request), instance=v)
    if not form.is_valid():
        return formulaire_invalide(form)
    form.save()
    return repondre({"id": v.pk, "message": gettext("تم حفظ العطلة.")})


@api("admin")
@require_POST
def vacance_supprimer(request, pk):
    v = Vacance.objects.filter(pk=pk).first()
    if v is None:
        return erreur("introuvable", gettext("هذه العطلة غير موجودة."), 404)
    v.delete()
    return repondre({"message": gettext("تم حذف العطلة.")})
