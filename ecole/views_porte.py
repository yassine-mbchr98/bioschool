"""v7: «فتح الباب» فالموقع (الأستاذ والإدارة). الزر فالصفحة الرئيسية ({% bouton_porte %})."""
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext
from django.views.decorators.http import require_GET, require_POST

from .models import OuverturePorte
from .porte import autorisation, demander, en_ligne, etat

ARABE = {"ensure_ascii": False}


@login_required
@require_POST
def ouvrir(request):
    ok, raison = autorisation(request.user)
    if not ok:
        return JsonResponse({"ok": False, "message": raison}, status=403, json_dumps_params=ARABE)
    o = demander(request.user, "site")
    return JsonResponse({"ok": True, "id": o.pk, "en_ligne": en_ligne(),
                         "message": gettext("جاري فتح الباب...")}, json_dumps_params=ARABE)


@login_required
@require_GET
def etat_ouverture(request, pk):
    o = get_object_or_404(OuverturePorte, pk=pk, par=request.user)
    return JsonResponse({"etat": etat(o)})
