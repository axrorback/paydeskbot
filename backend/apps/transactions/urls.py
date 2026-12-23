from django.urls import path
from rest_framework.routers import SimpleRouter

from apps.transactions.views import PaymentViewSet, TransactionListView

router = SimpleRouter()
router.register("payments", PaymentViewSet, basename="payment")
urlpatterns = [path("transactions/", TransactionListView.as_view()), *router.urls]
