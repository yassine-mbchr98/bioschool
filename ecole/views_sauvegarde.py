"""v9.2 — نسخة احتياطية ونقل المعطيات بين موقعين (مثلاً من الحاسوب إلى الموقع على الإنترنت). للمدير (superuser) فقط.

- التحميل: كل المعطيات فملف JSON واحد (نفس الملف اللي كيعطي manage.py dumpdata --natural-foreign --natural-primary).
- الاستبدال: كنمسحو المعطيات ديال هاد الموقع وكنحطو مكانهم المعطيات ديال الملف، كلشي فـ transaction وحدة:
  إلا ما تحمّلش الملف مزيان، كيرجع كلشي كيف كان (ما كيتمسح والو).
  جداول contenttypes و permissions ما كنمسحوهمش (الملف كيشير ليهم بالأسماء ماشي بالأرقام).
"""
import io
import json
import os
import tempfile
from functools import wraps

from django.apps import apps
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.models import Permission
from django.contrib.auth.views import redirect_to_login
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.core.management.color import no_style
from django.db import connection, transaction
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST


def superuser_requis(vue):
    """بلا دخول: صفحة الدخول. داخل بحساب ماشي superuser: رسالة واضحة (ماشي رجوع لصفحة الدخول بلا سبب)."""
    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path(), "login")
        if not request.user.is_superuser:
            messages.error(request, _("هذه الصفحة للمدير الرئيسي (superuser) فقط."))
            return redirect("tableau_de_bord" if request.user.is_staff else "login")
        return vue(request, *args, **kwargs)
    return enveloppe


TAILLE_MAX = 30 * 1024 * 1024          # 30 ميغا
EXCLUS = ["contenttypes", "auth.permission", "admin.logentry", "sessions"]


@superuser_requis
def sauvegarde(request):
    return render(request, "sauvegarde.html", {"taille_max": TAILLE_MAX // (1024 * 1024)})


@superuser_requis
def exporter(request):
    sortie = io.StringIO()
    call_command("dumpdata", natural_foreign=True, natural_primary=True, exclude=EXCLUS, indent=2, stdout=sortie)
    reponse = HttpResponse(sortie.getvalue().encode("utf-8"), content_type="application/json; charset=utf-8")
    maintenant = timezone.localtime() if settings.USE_TZ else timezone.now()
    nom = maintenant.strftime("bioschool_%Y-%m-%d_%H-%M.json")
    reponse["Content-Disposition"] = f'attachment; filename="{nom}"'
    return reponse


def verifier_contenu(donnees):
    """الشكل ديال الملف: لائحة، كل عنصر عندو model كاين فهاد الموقع، وفيه حساب مدير نشيط. كترجع رسالة الخطأ ولا None."""
    if not isinstance(donnees, list) or not donnees:
        return _("الملف فارغ أو ليس نسخة احتياطية من BioIDSchool.")
    inconnus = set()
    for objet in donnees:
        if not isinstance(objet, dict) or not isinstance(objet.get("model"), str) or not isinstance(objet.get("fields"), dict):
            return _("الملف ليس نسخة احتياطية من BioIDSchool.")
        try:
            apps.get_model(objet["model"])
        except (LookupError, ValueError):
            inconnus.add(objet["model"])
    if inconnus:
        return _("الملف فيه معطيات لا يعرفها هذا الموقع (%(m)s). حدّث الموقع أولاً.") % {"m": ", ".join(sorted(inconnus))}
    if not any(o["model"] == "auth.user" and o["fields"].get("is_superuser") and o["fields"].get("is_active", True)
               for o in donnees):
        return _("الملف لا يحتوي على حساب مدير (superuser)، فلن يستطيع أحد الدخول بعد الاستبدال.")
    return None


def vider_donnees():
    """كيمسح كل المعطيات ديال الموقع، من غير contenttypes و permissions. خاصها تكون وسط transaction."""
    garder = {ContentType._meta.db_table, Permission._meta.db_table}
    tables = [t for t in connection.introspection.django_table_names(only_existing=True, include_views=False)
              if t not in garder]
    with connection.cursor() as curseur:
        for sql in connection.ops.sql_flush(no_style(), tables, reset_sequences=False):
            curseur.execute(sql)


def remplacer_donnees(chemin):
    """كيمسح ويحمّل الملف فخطوة وحدة. إلا وقع خطأ، كيطلع Exception والمعطيات القديمة كتبقى."""
    with transaction.atomic():
        vider_donnees()
        call_command("loaddata", chemin, verbosity=0)
    ContentType.objects.clear_cache()


@require_POST
@superuser_requis
def importer(request):
    fichier = request.FILES.get("fichier")
    if request.POST.get("confirmer") != "oui":
        messages.error(request, _("يجب التأكيد أولاً: كل المعطيات الحالية في هذا الموقع ستُحذف."))
        return redirect("sauvegarde")
    if not fichier:
        messages.error(request, _("اختر ملف النسخة الاحتياطية (.json)."))
        return redirect("sauvegarde")
    if fichier.size > TAILLE_MAX:
        messages.error(request, _("الملف كبير جداً."))
        return redirect("sauvegarde")
    try:
        texte = fichier.read().decode("utf-8-sig")       # utf-8-sig: إلا تحفظ الملف فـ Notepad
        donnees = json.loads(texte)
    except (UnicodeDecodeError, ValueError):
        messages.error(request, _("الملف ليس نسخة احتياطية صحيحة (JSON)."))
        return redirect("sauvegarde")
    erreur = verifier_contenu(donnees)
    if erreur:
        messages.error(request, erreur)
        return redirect("sauvegarde")

    tmp = tempfile.NamedTemporaryFile(suffix=".json", delete=False)
    try:
        tmp.write(texte.encode("utf-8"))
        tmp.close()
        try:
            remplacer_donnees(tmp.name)
        except Exception as e:                           # ما تمسح والو: المعطيات القديمة باقية
            messages.error(request, _("لم يتم الاستبدال، والمعطيات الحالية لم تتغير. السبب: %(e)s") % {"e": str(e)[:300]})
            return redirect("sauvegarde")
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass
    logout(request)                                      # الحساب الحالي تمسح: الدخول بحساب من الملف
    messages.success(request, _("تم استبدال المعطيات بنجاح (%(n)s عنصراً). الدخول الآن بحسابات النسخة الاحتياطية.") % {"n": len(donnees)})
    return redirect("sauvegarde")
