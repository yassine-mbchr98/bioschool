"""v10 — صفحة «المسابقة» (الإدارة). كتتزاد فـ config/urls.py بسطر واحد:
    path("competition/", include("ecole.urls_competition")),
"""
from django.urls import path

from . import views_competition

urlpatterns = [
    path("", views_competition.competition, name="competition"),
    path("scenarios/", views_competition.scenarios, name="competition_scenarios"),
    path("comptes/", views_competition.comptes, name="competition_comptes"),
    path("empreintes/", views_competition.empreintes, name="competition_empreintes"),
    path("reinitialiser/", views_competition.reinitialiser, name="competition_reinitialiser"),
]
