from django.urls import path

from apps.finance.views import AgreementView, FinanceSettingsView

urlpatterns = [
    path("settings/finance/", FinanceSettingsView.as_view()),
    path("agreements/", AgreementView.as_view()),
]
