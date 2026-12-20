"""{% load porte %}{% bouton_porte %}: البطاقة ديال «فتح الباب» (الأستاذ والإدارة)."""
from django import template

from ..porte import autorisation, en_ligne, etat, historique, nom

register = template.Library()


@register.inclusion_tag("_porte.html", takes_context=True)
def bouton_porte(context):
    user = context["request"].user
    ok, raison = autorisation(user)
    return {"autorise": ok, "raison": raison, "en_ligne": en_ligne(), "csrf_token": context.get("csrf_token"),
            "historique": [{"nom": nom(o), "quand": o.cree_le, "etat": etat(o), "source": o.get_source_display()}
                           for o in historique()] if user.is_staff else []}
