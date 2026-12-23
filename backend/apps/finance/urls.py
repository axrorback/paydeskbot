from django.urls import path

from apps.finance.views import FinanceSettingsView

urlpatterns = [path("settings/finance/", FinanceSettingsView.as_view())]
