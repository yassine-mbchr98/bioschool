from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from ecole import (views_absences_profs, views_api,views_appareil, views_classes, views_compte, views_demandes, views_eleves, views_emploi,
                   views_espace_parent, views_espace_prof, views_identifiants, views_parents, views_pointages, views_profs,
                   views_pin, views_porte, views_presence_profs, views_rapports, views_procedure, views_statistiques, views_tableau, views_visages)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("i18n/", include("django.conf.urls.i18n")),       # زر العربية / Français
    path("login/", auth_views.LoginView.as_view(template_name="login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("mot-de-passe/", views_compte.mot_de_passe, name="mot_de_passe"),     # كل حساب كيبدل كلمة المرور ديالو
    path("sauvegarde/", include("ecole.urls_sauvegarde")),                        # v9.2: نسخة احتياطية ونقل المعطيات (المدير)
    path("competition/", include("ecole.urls_competition")),                      # v10: يوم المسابقة (وضع العرض، بصمة الإدارة)
    path("porte/ouvrir/", views_porte.ouvrir, name="porte_ouvrir"),               # v7: فتح الباب عن بعد
    path("porte/ouvrir/<int:pk>/", views_porte.etat_ouverture, name="porte_etat"),
    path("api/porte/commande/", views_appareil.commande_porte, name="commande_porte"),   # الجهاز كيسول كل 2 ثواني

    # فضاء الإدارة
    path("", views_tableau.accueil, name="tableau_de_bord"),
    path("eleves/", views_eleves.eleves, name="eleves"),
    path("eleves/ajouter/", views_eleves.eleve_form, name="eleve_ajouter"),
    path("eleves/importer/", views_eleves.importer_massar, name="importer_massar"),
    path("eleves/<int:pk>/modifier/", views_eleves.eleve_form, name="eleve_modifier"),
    path("eleves/<int:pk>/supprimer/", views_eleves.eleve_supprimer, name="eleve_supprimer"),
    path("eleves/<int:pk>/debloquer/", views_eleves.eleve_debloquer, name="eleve_debloquer"),
    path("classes/", views_classes.classes, name="classes"),
    path("classes/<int:pk>/empreintes/", views_eleves.empreintes, name="empreintes"),
    path("professeurs/", views_profs.professeurs, name="professeurs"),
    path("professeurs/<int:pk>/modifier/", views_profs.professeur_modifier, name="professeur_modifier"),
    path("emploi/", views_emploi.emploi, name="emploi"),
    path("pointages/", views_pointages.pointages, name="pointages"),
    path("demandes/", views_demandes.demandes, name="demandes"),
    path("demandes/<int:pk>/accepter/", views_demandes.decider_demande, {"decision": "accepter"}, name="accepter"),
    path("demandes/<int:pk>/refuser/", views_demandes.decider_demande, {"decision": "refuser"}, name="refuser"),
    path("notifications/", views_demandes.notifications, name="notifications"),
    path("statistiques/", views_statistiques.statistiques_page, name="statistiques"),
    path("procedure-absences/", views_procedure.procedure, name="procedure_absences"),
    path("procedure-absences/<int:pk>/fait/", views_procedure.mesure_fait, name="mesure_fait"),
    path("procedure-absences/<int:pk>/courrier/", views_procedure.courrier, name="courrier_absence"),
    path("procedure-absences/rapport/", views_procedure.rapport_mensuel, name="rapport_absences"),
    path("presence-profs/", views_presence_profs.presence_profs, name="presence_profs"),
    path("presence-profs/alertes/<int:pk>/vu/", views_presence_profs.alerte_vue, name="alerte_vue"),
    path("vacances/", views_presence_profs.vacances, name="vacances"),
    path("vacances/<int:pk>/", views_presence_profs.vacances, name="vacance_modifier"),
    path("vacances/<int:pk>/supprimer/", views_presence_profs.vacance_supprimer, name="vacance_supprimer"),
    path("rapports/", views_rapports.rapports, name="rapports"),
    path("rapports/excel/", views_rapports.export_excel, name="export_excel"),
    path("parents/", views_parents.parents, name="parents"),
    path("parents/<int:pk>/modifier/", views_parents.parent_modifier, name="parent_modifier"),
    path("justificatifs/", views_parents.justificatifs, name="justificatifs"),
    path("justificatifs/<int:pk>/accepter/", views_parents.decider_justif, {"decision": "accepter"}, name="justif_accepter"),
    path("justificatifs/<int:pk>/refuser/", views_parents.decider_justif, {"decision": "refuser"}, name="justif_refuser"),
    path("justificatifs/<int:pk>/fichier/", views_parents.fichier_justificatif, name="justif_fichier"),
    path("absences-profs/", views_absences_profs.absences_profs, name="absences_profs"),
    path("absences-profs/<int:pk>/accepter/", views_absences_profs.decider_absence_prof, {"decision": "accepter"},
         name="absence_prof_accepter"),
    path("absences-profs/<int:pk>/refuser/", views_absences_profs.decider_absence_prof, {"decision": "refuser"},
         name="absence_prof_refuser"),
    path("absences-profs/<int:pk>/fichier/", views_espace_prof.fichier_absence_prof, name="absence_prof_fichier"),
    path("visages/", views_visages.visages, name="visages"),
    path("visages/ajouter/", views_visages.visage_ajouter, name="visage_ajouter"),
    path("visages/tester/", views_visages.visage_tester, name="visage_tester"),
    path("visages/<int:pk>/photo/", views_visages.visage_photo, name="visage_photo"),
    path("visages/<int:pk>/supprimer/", views_visages.visage_supprimer, name="visage_supprimer"),
    path("codes/", views_pin.codes, name="codes"),
    path("codes/<int:pk>/nouveau/", views_pin.code_nouveau, name="code_nouveau"),
    path("codes/prof/<int:pk>/nouveau/", views_pin.code_nouveau_prof, name="code_nouveau_prof"),
    path("identifiants/", views_identifiants.identifiants, name="identifiants"),          # حسابات الدخول + الطباعة
    path("identifiants/imprimer/", views_identifiants.identifiants_imprimer, name="identifiants_imprimer"),
    path("identifiants/nouveaux/", views_identifiants.identifiants_nouveaux, name="identifiants_nouveaux"),
    path("identifiants/<str:genre>/<int:pk>/nouveau/", views_identifiants.identifiant_nouveau, name="identifiant_nouveau"),

    # فضاء الأستاذ
    path("prof/", views_espace_prof.prof_accueil, name="prof_accueil"),
    path("prof/classes/<int:pk>/", views_espace_prof.prof_classe, name="prof_classe"),
    path("prof/absences/", views_espace_prof.prof_absences, name="prof_absences"),

    # فضاء ولي الأمر
    path("parent/", views_espace_parent.parent_accueil, name="parent_accueil"),
    path("parent/enfants/<int:pk>/", views_espace_parent.parent_enfant, name="parent_enfant"),
    path("parent/assistant/", views_espace_parent.parent_assistant, name="parent_assistant"),

    # جهاز البصمة (ESP32)
    path("api/pointages/", views_appareil.pointage_appareil, name="pointage_appareil"),
    path("api/demandes/<int:pk>/etat/", views_appareil.etat_demande, name="etat_demande"),
    path("api/visage/", views_visages.visage_appareil, name="visage_appareil"),       # الدخول بالوجه (التيليفون فالباب)
    path("api/visage/inscrire/", views_visages.visage_inscrire_appareil, name="visage_inscrire_appareil"),  # v5
    path("api/visage/supprimer/", views_visages.visage_supprimer_appareil, name="visage_supprimer_appareil"),  # -v5
    path("api/pin/", views_pin.pin_appareil, name="pin_appareil"),       # الرمز السري (شاشة الباب)

    # تطبيق الهاتف
    path("api/connexion/", views_api.connexion, name="api_connexion"),
    path("api/demandes/", views_api.demandes, name="api_demandes"),
    path("api/demandes/<int:pk>/accepter/", views_api.decider, {"decision": "accepter"}, name="api_accepter"),
    path("api/demandes/<int:pk>/refuser/", views_api.decider, {"decision": "refuser"}, name="api_refuser"),
    path("api/classes/", views_api.mes_classes, name="api_classes"),
    path("api/classes/<int:pk>/", views_api.classe_detail, name="api_classe"),
    path("api/app/", include("ecole.urls_app")),           # كلشي اللي فالموقع، للتطبيق (ecole/urls_app.py)
]
