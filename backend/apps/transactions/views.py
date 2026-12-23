from django.db.models import Q, QuerySet
from django_filters import rest_framework as filters
from rest_framework import generics, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.fields import ReasonSerializer
from apps.transactions.models import Payment, Transaction, TransactionType
from apps.transactions.selectors import visible_payments, visible_transactions
from apps.transactions.serializers import PaymentSerializer, TransactionSerializer
from apps.transactions.service import PaymentService


class TransactionFilter(filters.FilterSet):
    type = filters.MultipleChoiceFilter(choices=TransactionType.choices)
    date_from = filters.DateFilter(field_name="occurred_on", lookup_expr="gte")
    date_to = filters.DateFilter(field_name="occurred_on", lookup_expr="lte")
    artist = filters.NumberFilter(field_name="service__artist")
    search = filters.CharFilter(method="filter_search")

    class Meta:
        model = Transaction
        fields = ["service"]

    def filter_search(self, queryset: QuerySet, name: str, value: str) -> QuerySet:
        return queryset.filter(
            Q(service__title__icontains=value)
            | Q(service__artist__user__full_name__icontains=value)
            | Q(note__icontains=value)
        )


class TransactionListView(generics.ListAPIView):
    serializer_class = TransactionSerializer
    filterset_class = TransactionFilter
    queryset = Transaction.objects.none()

    def get_queryset(self) -> QuerySet[Transaction]:
        return visible_transactions(self.request.user)


class PaymentFilter(filters.FilterSet):
    date_from = filters.DateFilter(field_name="paid_on", lookup_expr="gte")
    date_to = filters.DateFilter(field_name="paid_on", lookup_expr="lte")

    class Meta:
        model = Payment
        fields = ["kind", "status", "service", "share"]


class PaymentViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PaymentSerializer
    filterset_class = PaymentFilter
    queryset = Payment.objects.none()

    def get_queryset(self) -> QuerySet[Payment]:
        return visible_payments(self.request.user)

    @action(detail=True, methods=["post"])
    def confirm(self, request: Request, pk: str | None = None) -> Response:
        payment = PaymentService.confirm_payout(request.user, self.get_object())
        return Response(PaymentSerializer(payment).data)

    @action(detail=True, methods=["post"])
    def fail(self, request: Request, pk: str | None = None) -> Response:
        payment = PaymentService.fail_payout(request.user, self.get_object(), self._reason(request))
        return Response(PaymentSerializer(payment).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request: Request, pk: str | None = None) -> Response:
        payment = PaymentService.cancel(request.user, self.get_object(), self._reason(request))
        return Response(PaymentSerializer(payment).data)

    @staticmethod
    def _reason(request: Request) -> str:
        data = ReasonSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return data.validated_data["reason"]
