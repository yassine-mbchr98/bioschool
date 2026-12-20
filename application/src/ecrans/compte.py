"""كل حساب (الإدارة، الأستاذ، ولي الأمر) كيبدل كلمة المرور ديالو، بحال الصفحة ديال الموقع.
التيليفونات الأخرى اللي داخلة بهاد الحساب كيخرجو، وهاد التيليفون كيبقى داخل (كياخد توكن جديد)."""
import asyncio

import flet as ft

import api
from ecrans import session
from ecrans.commun import GRIS, Formulaire, carte, info, titre


def changer_mot_de_passe(e):
    retour = e.recharger                      # الرجوع للشاشة اللي كانت محلولة
    f = Formulaire(e.page)
    f.mot_de_passe("old_password", "كلمة المرور الحالية")
    f.mot_de_passe("new_password1", "كلمة المرور الجديدة",
                   aide="8 أحرف على الأقل، ليست أرقاماً فقط، ولا تشبه اسمك.")
    f.mot_de_passe("new_password2", "تأكيد كلمة المرور الجديدة")

    def apres(r):
        e.token = e.compte["token"] = r["token"]          # التوكن القديم ما بقاش صالح
        session.sauver(e.page, e.compte)
        e.succes(r["message"])
        retour()

    async def envoyer(ev):
        bouton.disabled = True
        e.page.update()
        await asyncio.to_thread(f.envoyer, e, api.changer_mot_de_passe, apres)
        bouton.disabled = False
        e.page.update()

    bouton = ft.FilledButton(content="حفظ", icon=ft.Icons.CHECK, on_click=envoyer)
    lignes = [carte(titre("تغيير كلمة المرور", ft.Icons.LOCK_RESET),
                    ft.Text("اختر كلمة مرور لا يعرفها غيرك. بعد التغيير، يجب الدخول من جديد في الهواتف والحواسيب "
                            "الأخرى.", size=13, color=ft.Colors.GREY_700),
                    *f.controles(bouton))]
    if e.compte.get("role") != "admin":
        lignes.append(info(ft.Icons.INFO_OUTLINE, "إذا نسيت كلمة المرور، تواصل مع إدارة المؤسسة لتعطيك كلمة مرور جديدة.",
                           GRIS))
    e.afficher("كلمة المرور", lignes, retour=retour)
