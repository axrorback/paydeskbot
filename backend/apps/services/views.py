from django.db.models import Q, QuerySet
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django_filters import rest_framework as filters
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.capabilities import Capability
from apps.core.api import idempotency_key
from apps.core.fields import ReasonSerializer, UploadSerializer
from apps.core.guards import ensure_can
from apps.core.uploads import file_response
from apps.services.models import Service, ServiceStatus, ServiceType
from apps.services.selectors import visible_services, with_totals
from apps.services.serializers import (
    ServiceCreateSerializer,
    ServiceDetailSerializer,
    ServiceSerializer,
    ServiceWriteSerializer,
    TransitionSerializer,
)
from apps.services.service import ServiceWorkflow
from apps.settlements.serializers import AdjustmentInput, ApproveInput, preview_payload, settlement_payload
from apps.settlements.service import SettlementService
from apps.transactions.serializers import ClientPaymentInput, PaymentSerializer
from apps.transactions.service import PaymentService


class ServiceFilter(filters.FilterSet):
    search = filters.CharFilter(method="filter_search")
    status = filters.MultipleChoiceFilter(choices=ServiceStatus.choices)
    service_type = filters.ChoiceFilter(choices=ServiceType.choices)
    date_from = filters.DateFilter(field_name="event_date", lookup_expr="gte")
    date_to = filters.DateFilter(field_name="event_date", lookup_expr="lte")

    class Meta:
        model = Service
        fields = ["artist", "producer"]

    def filter_search(self, queryset: QuerySet, name: str, value: str) -> QuerySet:
        return queryset.filter(
            Q(title__icontains=value)
            | Q(client_name__icontains=value)
            | Q(artist__user__full_name__icontains=value)
            | Q(location__icontains=value)
        )


class ServiceViewSet(viewsets.ReadOnlyModelViewSet):
    """get_object() har doim foydalanuvchi ko'ra oladigan to'plamdan qidiradi, begona xizmat 404 beradi."""

    filterset_class = ServiceFilter
    queryset = Service.objects.none()

    def get_queryset(self) -> QuerySet[Service]:
        return with_totals(visible_services(self.request.user))

    def get_serializer_class(self):
        return ServiceSerializer if self.action == "list" else ServiceDetailSerializer

    def create(self, request: Request) -> Response:
        ensure_can(request.user, Capability.SERVICES_MANAGE)
        data = ServiceCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        service = ServiceWorkflow.create(
            request.user, idempotency_key=idempotency_key(request), **data.validated_data
        )
        return self._detail(service.pk, status.HTTP_201_CREATED)

    def partial_update(self, request: Request, pk: str | None = None) -> Response:
        ensure_can(request.user, Capability.SERVICES_MANAGE)
        service = self.get_object()
        data = ServiceWriteSerializer(service, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        ServiceWorkflow.update(request.user, service, **data.validated_data)
        return self._detail(service.pk)

    @action(detail=True, methods=["post"])
    def transition(self, request: Request, pk: str | None = None) -> Response:
        data = TransitionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        service = self.get_object()
        ServiceWorkflow.transition(
            request.user, service, data.validated_data["action"], reason=data.validated_data["reason"]
        )
        return self._detail(service.pk)

    @action(detail=True, methods=["post"])
    def income(self, request: Request, pk: str | None = None) -> Response:
        return self._client_payment(request, PaymentService.record_income)

    @action(detail=True, methods=["post"])
    def refund(self, request: Request, pk: str | None = None) -> Response:
        return self._client_payment(request, PaymentService.record_refund)

    def _client_payment(self, request: Request, record) -> Response:
        data = ClientPaymentInput(data=request.data)
        data.is_valid(raise_exception=True)
        payment = record(
            request.user, self.get_object(), idempotency_key=idempotency_key(request), **data.validated_data
        )
        return Response(PaymentSerializer(payment).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"])
    def settlement(self, request: Request, pk: str | None = None) -> Response:
        """Joriy hisob-kitob holati. Administrator tasdiqlanmagan hisobni ham oldindan ko'radi."""
        service = self.get_object()
        settlement = service.settlements.filter(status="APPROVED").first()
        can_preview = request.user.is_admin and settlement is None and service.status != ServiceStatus.CANCELLED
        return Response(
            {
                "settlement": settlement_payload(settlement, request.user) if settlement else None,
                "preview": preview_payload(SettlementService.preview(service)) if can_preview else None,
                "history": [
                    settlement_payload(item, request.user)
                    for item in service.settlements.filter(status="REVERSED")
                ]
                if request.user.is_admin
                else [],
            }
        )

    @action(detail=True, methods=["post"], url_path="settlement/approve")
    def settlement_approve(self, request: Request, pk: str | None = None) -> Response:
        data = ApproveInput(data=request.data)
        data.is_valid(raise_exception=True)
        settlement = SettlementService.approve(request.user, self.get_object(), data.validated_data["fingerprint"])
        return Response(settlement_payload(settlement, request.user), status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="settlement/adjust")
    def settlement_adjust(self, request: Request, pk: str | None = None) -> Response:
        ensure_can(request.user, Capability.SETTLEMENTS_APPROVE)
        data = AdjustmentInput(data=request.data)
        data.is_valid(raise_exception=True)
        settlement = get_object_or_404(self.get_object().settlements, status="APPROVED")
        SettlementService.adjust(
            request.user, settlement, idempotency_key=idempotency_key(request), **data.validated_data
        )
        return Response(settlement_payload(settlement, request.user), status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="settlement/reverse")
    def settlement_reverse(self, request: Request, pk: str | None = None) -> Response:
        ensure_can(request.user, Capability.SETTLEMENTS_APPROVE)
        data = ReasonSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        settlement = get_object_or_404(self.get_object().settlements, status="APPROVED")
        settlement = SettlementService.reverse(request.user, settlement, data.validated_data["reason"])
        return Response(settlement_payload(settlement, request.user))

    @action(detail=True, methods=["post"])
    def attachments(self, request: Request, pk: str | None = None) -> Response:
        data = UploadSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        service = self.get_object()
        ServiceWorkflow.attach(request.user, service, data.validated_data["file"])
        return self._detail(service.pk, status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path=r"attachments/(?P<file_id>\d+)")
    def attachment(self, request: Request, pk: str | None = None, file_id: str = "") -> FileResponse:
        attachment = get_object_or_404(self.get_object().attachments, pk=file_id)
        return file_response(attachment.file, attachment.name)

    def _detail(self, pk: int, code: int = status.HTTP_200_OK) -> Response:
        service = self.get_queryset().get(pk=pk)
        return Response(ServiceDetailSerializer(service, context={"request": self.request}).data, status=code)
