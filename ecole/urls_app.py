"""الروابط ديال تطبيق الهاتف (كلهم كيبداو بـ /api/app/). الدخول والطلبات ديال الباب باقيين فـ config/urls.py."""
from django.urls import path

from . import views_app, views_app_admin as admin, views_app_espaces as espaces, views_app_procedure as procedure

urlpatterns = [
    # الأساس
    path("compteurs/", views_app.compteurs, name="app_compteurs"),
    path("fichier/<str:jeton>/", views_app.fichier, name="app_fichier"),
    path("mot-de-passe/", views_app.mot_de_passe, name="app_mot_de_passe"),       # كل حساب
    path("porte/ouvrir/", views_app.porte_ouvrir, name="app_porte_ouvrir"),         # v7: الأستاذ والإدارة
    path("porte/ouvrir/<int:pk>/", views_app.porte_etat, name="app_porte_etat"),

    # الإدارة
    path("tableau/", admin.tableau, name="app_tableau"),
    path("eleves/", admin.eleves, name="app_eleves"),
    path("eleves/importer/", admin.eleves_importer, name="app_eleves_importer"),
    path("eleves/<int:pk>/", admin.eleve, name="app_eleve"),
    path("eleves/<int:pk>/supprimer/", admin.eleve_supprimer, name="app_eleve_supprimer"),
    path("eleves/<int:pk>/debloquer/", admin.eleve_debloquer, name="app_eleve_debloquer"),
    path("classes/", admin.classes, name="app_classes"),
    path("classes/<int:pk>/", admin.classe, name="app_classe"),
    path("classes/<int:pk>/empreintes/", admin.classe_empreintes, name="app_classe_empreintes"),
    path("profs/", admin.profs, name="app_profs"),
    path("profs/<int:pk>/", admin.prof, name="app_prof"),
    path("emploi/", admin.emploi, name="app_emploi"),
    path("pointages/", admin.pointages, name="app_pointages"),
    path("rapports/", admin.rapports, name="app_rapports"),
    path("parents/", admin.parents, name="app_parents"),
    path("parents/<int:pk>/", admin.parent, name="app_parent"),
    path("justificatifs/", admin.justificatifs, name="app_justificatifs"),
    path("justificatifs/<int:pk>/accepter/", admin.justificatif_decider, {"decision": "accepter"}),
    path("justificatifs/<int:pk>/refuser/", admin.justificatif_decider, {"decision": "refuser"}),
    path("procedure/", procedure.procedure, name="app_procedure"),
    path("procedure/<int:pk>/fait/", procedure.mesure_fait, name="app_mesure_fait"),
    path("procedure/rapport/", procedure.rapport, name="app_procedure_rapport"),
    path("absences-profs/", admin.absences_profs, name="app_absences_profs"),
    path("absences-profs/<int:pk>/accepter/", admin.absence_prof_decider, {"decision": "accepter"}),
    path("absences-profs/<int:pk>/refuser/", admin.absence_prof_decider, {"decision": "refuser"}),
    path("visages/", admin.visages, name="app_visages"),
    path("visages/ajouter/", admin.visage_ajouter, name="app_visage_ajouter"),
    path("visages/tester/", admin.visage_tester, name="app_visage_tester"),
    path("visages/camera/", admin.visage_camera, name="app_visage_camera"),
    path("visages/<int:pk>/supprimer/", admin.visage_supprimer, name="app_visage_supprimer"),
    path("camera/<str:jeton>/", admin.camera, name="app_camera"),
    path("codes/", admin.codes, name="app_codes"),
    path("codes/<int:pk>/nouveau/", admin.code_nouveau, name="app_code_nouveau"),
    path("codes/prof/<int:pk>/nouveau/", admin.code_nouveau_prof, name="app_code_nouveau_prof"),
    path("identifiants/", admin.identifiants, name="app_identifiants"),
    path("identifiants/imprimer/", admin.identifiants_imprimer, name="app_identifiants_imprimer"),
    path("identifiants/nouveaux/", admin.identifiants_nouveaux, name="app_identifiants_nouveaux"),
    path("identifiants/<str:genre>/<int:pk>/nouveau/", admin.identifiant_nouveau, name="app_identifiant_nouveau"),
    path("statistiques/", admin.statistiques_ecole, name="app_statistiques"),
    path("presence-profs/", admin.presence_profs, name="app_presence_profs"),
    path("vacances/", admin.vacances, name="app_vacances"),
    path("vacances/<int:pk>/", admin.vacance, name="app_vacance"),
    path("vacances/<int:pk>/supprimer/", admin.vacance_supprimer, name="app_vacance_supprimer"),

    # الأستاذ
    path("prof/", espaces.prof_accueil, name="app_prof_accueil"),
    path("prof/absences/", espaces.prof_absences, name="app_prof_absences"),

    # ولي الأمر
    path("parent/", espaces.parent_accueil, name="app_parent_accueil"),
    path("parent/notifications/", espaces.parent_notifications, name="app_parent_notifications"),
    path("parent/enfants/<int:pk>/", espaces.parent_enfant, name="app_parent_enfant"),
    path("parent/enfants/<int:pk>/justificatif/", espaces.parent_justificatif, name="app_parent_justificatif"),
    path("parent/assistant/", espaces.parent_assistant, name="app_parent_assistant"),
]
