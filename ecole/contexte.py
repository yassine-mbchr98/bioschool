"""الأرقام اللي كتبان فالقائمة ديال كل صفحة."""
from .models import AbsenceProf, Justificatif, Notification


def compteurs(request):
    u = getattr(request, "user", None)
    if u is None or not u.is_authenticated:
        return {}
    if u.is_staff:
        return {"nb_justificatifs": Justificatif.objects.filter(statut="en_attente").count(),
                "nb_absences_profs": AbsenceProf.objects.filter(statut="en_attente").count()}
    if hasattr(u, "parent"):
        return {"est_parent": True, "nb_notifications": Notification.objects.filter(parent=u.parent, lu=False).count(),
                "assistant_historique": request.session.get("assistant", [])}
    if hasattr(u, "professeur"):
        from .presence_profs import alertes_a_justifier
        return {"nb_decisions": AbsenceProf.objects.filter(prof=u.professeur, vu_par_prof=False).count()
                + len(alertes_a_justifier(u.professeur))}
    return {}
