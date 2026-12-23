from django.db.models import QuerySet
from django_filters import rest_framework as filters
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.api import idempotency_key
from apps.finance.balances import visible_shares
from apps.settlements.models import SettlementShare, ShareStatus
from apps.settlements.serializers import ShareSerializer
from apps.transactions.serializers import PaymentSerializer, PayoutInput
from apps.transactions.service import PaymentService


class ShareFilter(filters.FilterSet):
    status = filters.MultipleChoiceFilter(choices=ShareStatus.choices)
    service = filters.NumberFilter(field_name="settlement__service")
    search = filters.CharFilter(field_name="recipient__full_name", lookup_expr="icontains")

    class Meta:
        model = SettlementShare
        fields = ["recipient_type", "recipient"]


class ShareViewSet(viewsets.ReadOnlyModelViewSet):
    """Kimga qancha to'lanishi kerak. San'atkor va produser faqat o'zinikini ko'radi."""

    serializer_class = ShareSerializer
    filterset_class = ShareFilter
    queryset = SettlementShare.objects.none()

    def get_queryset(self) -> QuerySet[SettlementShare]:
        return visible_shares(self.request.user)

    @action(detail=True, methods=["post"])
    def payouts(self, request: Request, pk: str | None = None) -> Response:
        data = PayoutInput(data=request.data)
        data.is_valid(raise_exception=True)
        payment = PaymentService.create_payout(
            request.user, self.get_object(), idempotency_key=idempotency_key(request), **data.validated_data
        )
        return Response(PaymentSerializer(payment).data, status=status.HTTP_201_CREATED)
