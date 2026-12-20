"""كل حساب فالموقع (الإدارة، الأستاذ، ولي الأمر) كيقدر يبدل كلمة المرور ديالو."""
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.translation import gettext

from .mot_de_passe import MotDePasseForm, changer, compter_echec, trop_d_essais


@login_required
def mot_de_passe(request):
    bloque = ""
    if request.method == "POST" and trop_d_essais(request.user):
        form = MotDePasseForm(request.user)                    # ما كنجربوش كلمة المرور (محاولات كثيرة)
        bloque = gettext("محاولات كثيرة بكلمة مرور خاطئة. حاول بعد 15 دقيقة.")
    else:
        form = MotDePasseForm(request.user, request.POST or None)
        if request.method == "POST":
            if form.is_valid():
                user = changer(form)
                update_session_auth_hash(request, user)       # هاد المتصفح كيبقى داخل، والأخرين كيخرجو
                messages.success(request, gettext("تم تغيير كلمة المرور."))
                return redirect("tableau_de_bord")
            compter_echec(form)
    return render(request, "mot_de_passe.html", {"form": form, "bloque": bloque})
